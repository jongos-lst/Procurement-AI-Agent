import asyncio
import json
import logging
from langchain_core.callbacks import dispatch_custom_event
from langchain_core.messages import HumanMessage, SystemMessage
from app.agent.state import AgentState
from app.agent.prompts import SCORING_SYSTEM_PROMPT
from app.agent.nodes.intelligence import _extract_with_retry
from app.models.scoring import ScoringCriterion
from app.services.llm import get_llm
from app.services.scoring_engine import calculate_scores

logger = logging.getLogger(__name__)


SCORING_EXTRACTION_PROMPT = """You are a procurement scoring analyst. Score each vendor on each criterion using the intelligence gathered.

## Use Case
{use_case}

## Vendors
{vendors_json}

## Criteria
{criteria_json}

## Instructions

For EACH vendor and EACH criterion:
1. Consider the specific evidence: specs, price, pros, cons, reviews, warranty
2. Assign a score from 1-10 (1=worst, 5=average, 10=best)
3. Provide a one-sentence justification referencing specific data points

Scoring guidelines:
- **Cost/Value**: Lower price relative to features = higher score. If price is unknown, score 5.
- **Performance/specs**: Compare actual specs head-to-head. Better specs = higher score.
- **Reviews**: Higher ratings with more reviews = higher score. No reviews = score 5.
- Scores should differentiate meaningfully — avoid giving every vendor 7-8 on everything.
- A 3-point gap between vendors on a criterion is reasonable if the evidence supports it.

Return a JSON object with this structure:
{{
  "vendor_id": {{
    "criterion_name": {{
      "score": <number 1-10>,
      "reason": "<one sentence justification citing specific data>"
    }}
  }}
}}

Return ONLY valid JSON. No markdown, no explanation."""


CRITERIA_EXTRACTION_PROMPT = """Generate scoring criteria for a procurement comparison.

Category: {category}
Use Case: {use_case}
User Priorities: {priorities}

Return a JSON array of criteria objects:
[{{"name": "criterion_name", "weight": 0.0-1.0, "description": "what this measures and how to score it"}}]

Rules:
- Include 5-7 criteria
- Weights MUST sum to exactly 1.0
- The user's stated priorities should get the highest weights
- Always include a cost/value criterion
- Descriptions should be specific enough to score objectively (e.g., "Battery life in hours — longer is better" not just "Battery performance")
- Use concrete, measurable criterion names (e.g., "Battery Life" not "Portability")

Return ONLY valid JSON. No markdown, no explanation."""


MODIFICATION_DETECTION_PROMPT = """Analyze the user's latest message and determine if they are requesting a change to scoring criteria or weights.

Current criteria:
{current_criteria}

Classify the intent as ONE of:
- "modify_weights" — User wants to change criterion weights (e.g., "increase cost weight to 40%", "make durability more important", "set performance to 30%")
- "modify_criteria" — User wants to add/remove criteria (e.g., "add a security criterion", "remove support")
- "no_change" — User is asking questions, requesting explanations, or anything else that is NOT a modification request

IMPORTANT: Only classify as "modify_weights" or "modify_criteria" if the user is making a DIRECT REQUEST to change something. Questions like "what if cost was 40%?" or "can you explain the weights?" are "no_change".

If "modify_weights", extract the changes:
Return: {{"action": "modify_weights", "changes": [{{"criterion": "<name>", "new_weight": <0.0-1.0>}}]}}

If "modify_criteria", extract what to add/remove:
Return: {{"action": "modify_criteria", "add": [<criterion objects>], "remove": [<names>]}}

If "no_change":
Return: {{"action": "no_change"}}

Return ONLY valid JSON. No markdown, no explanation."""


async def _detect_scoring_modification(extraction_llm, messages, criteria):
    """Detect if the user wants to modify scoring criteria/weights."""
    if not criteria or len(messages) < 2:
        return None
    criteria_desc = "\n".join(
        f"  {c.name} (weight: {c.weight:.0%}): {c.description}" for c in criteria
    )
    prompt = MODIFICATION_DETECTION_PROMPT.format(current_criteria=criteria_desc)
    try:
        result = await _extract_with_retry(
            extraction_llm, list(messages[-3:]) + [SystemMessage(content=prompt)]
        )
        content = result.content.strip()
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        parsed = json.loads(content.strip())
        if parsed.get("action") in ("modify_weights", "modify_criteria"):
            return parsed
    except Exception as e:
        logger.warning("Scoring modification detection failed: %s", e)
    return None


def _apply_weight_changes(criteria, changes):
    """Apply weight changes and re-normalize to sum to 1.0."""
    criteria_by_name = {c.name.lower(): c for c in criteria}
    for change in changes:
        name = change.get("criterion", "").lower()
        new_weight = change.get("new_weight")
        if new_weight is None or not isinstance(new_weight, (int, float)):
            continue
        new_weight = max(0.01, min(1.0, float(new_weight)))
        # Match by substring for fuzzy matching
        matched = criteria_by_name.get(name)
        if not matched:
            for key, c in criteria_by_name.items():
                if name in key or key in name:
                    matched = c
                    break
        if matched:
            matched.weight = new_weight

    # Re-normalize weights to sum to 1.0
    total = sum(c.weight for c in criteria)
    if total > 0:
        for c in criteria:
            c.weight = round(c.weight / total, 4)
    return criteria


async def scoring_node(state: AgentState) -> dict:
    """Phase 03: Run scoring engine with AI-estimated scores."""
    llm = get_llm()
    context = state.get("comparison_context")
    vendors = state.get("vendors") or []
    existing_criteria = state.get("criteria")
    existing_result = state.get("scoring_result")

    logger.info("scoring_node called: vendors=%d, has_criteria=%s, has_result=%s, phase=%s",
                len(vendors), bool(existing_criteria), bool(existing_result), state.get("current_phase"))

    extraction_llm = get_llm(streaming=False, temperature=0, json_mode=True).with_config(tags=["extraction"])

    # Detect if the user is requesting a modification to criteria/weights
    messages = state["messages"]
    modification = await _detect_scoring_modification(
        extraction_llm, messages, existing_criteria
    )
    print(f"[SCORING-DEBUG] modification_result={modification}", flush=True)
    force_rescore = False
    if modification and modification.get("action") == "modify_weights":
        changes = modification.get("changes", [])
        if changes and existing_criteria:
            existing_criteria = _apply_weight_changes(list(existing_criteria), changes)
            existing_result = None  # Force re-scoring with new weights
            force_rescore = True
            logger.info("Applied weight changes: %s", changes)

    # Generate criteria if not already set
    criteria = existing_criteria
    if not criteria:
        try:
            prompt = CRITERIA_EXTRACTION_PROMPT.format(
                category=context.category if context else "General",
                priorities=", ".join(context.priorities) if context and context.priorities else "value, quality",
                use_case=context.use_case if context else "",
            )
            result = await _extract_with_retry(extraction_llm, [HumanMessage(content=prompt)])
            content = result.content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            parsed = json.loads(content.strip())
            criteria = [ScoringCriterion(**c) for c in parsed]
        except Exception as e:
            logger.warning("Criteria generation failed: %s", e)
            criteria = [
                ScoringCriterion(name="Cost/Value", weight=0.3, description="Price relative to features"),
                ScoringCriterion(name="Quality", weight=0.25, description="Build quality and reliability"),
                ScoringCriterion(name="Features", weight=0.2, description="Feature set completeness"),
                ScoringCriterion(name="Support", weight=0.15, description="Customer support and warranty"),
                ScoringCriterion(name="Reputation", weight=0.1, description="Brand reputation and reviews"),
            ]

    # Generate scores matrix via LLM (re-run if weights changed or no existing result)
    scoring_result = existing_result
    if (not scoring_result or force_rescore) and vendors and criteria:
        dispatch_custom_event("scoring_progress", {
            "status": "computing",
            "message": f"Scoring {len(vendors)} vendor(s) across {len(criteria)} criteria...",
        })
        try:
            vendors_json = json.dumps([
                {
                    "id": v.id,
                    "name": v.name,
                    "price": v.price,
                    "specs": v.specs,
                    "pros": v.pros,
                    "cons": v.cons,
                    "review_summary": v.review_summary,
                    "confidence_score": v.confidence_score,
                }
                for v in vendors
            ], indent=2)
            criteria_json = json.dumps([
                {"name": c.name, "weight": c.weight, "description": c.description}
                for c in criteria
            ], indent=2)
            use_case = context.use_case if context else ""
            prompt = SCORING_EXTRACTION_PROMPT.format(
                vendors_json=vendors_json,
                criteria_json=criteria_json,
                use_case=use_case,
            )
            result = await _extract_with_retry(extraction_llm, [HumanMessage(content=prompt)])
            content = result.content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            raw_scores = json.loads(content.strip())

            # Parse structured scores with justifications
            scores_matrix: dict[str, dict[str, float]] = {}
            justifications: dict[str, dict[str, str]] = {}
            for vendor_id, criteria_scores in raw_scores.items():
                scores_matrix[vendor_id] = {}
                justifications[vendor_id] = {}
                for crit_name, val in criteria_scores.items():
                    if isinstance(val, dict):
                        scores_matrix[vendor_id][crit_name] = float(val.get("score", 5))
                        justifications[vendor_id][crit_name] = val.get("reason", "")
                    else:
                        # Backward compat: plain number
                        scores_matrix[vendor_id][crit_name] = float(val)

            scoring_result = calculate_scores(vendors, criteria, scores_matrix, justifications)

            dispatch_custom_event("scoring_progress", {
                "status": "done",
                "message": f"Winner: {scoring_result.winner_name} ({scoring_result.vendor_scores[0].weighted_total:.1f}/10)" if scoring_result else "Scoring complete",
            })

            # Emit progressive scoring update so frontend can show scores in real-time
            dispatch_custom_event(
                "scoring_update",
                {
                    "scoring_result": scoring_result.model_dump() if scoring_result else None,
                    "criteria": [c.model_dump() for c in criteria] if criteria else None,
                },
            )
        except Exception as e:
            logger.error("Scoring failed: %s", e, exc_info=True)

    # Build response
    context_summary = "Not available"
    if context:
        cd = context.model_dump()
        context_summary = "\n".join(
            f"  {k.replace('_', ' ').title()}: {v}" for k, v in cd.items() if v is not None and v != []
        )

    criteria_table = ""
    if criteria:
        criteria_table = "\n".join(
            f"  {c.name} (weight: {c.weight:.0%}): {c.description}" for c in criteria
        )

    scores_text = ""
    winner_text = "N/A"
    if scoring_result:
        for vs in scoring_result.vendor_scores:
            scores_text += f"\n#{vs.rank} {vs.vendor_name}: {vs.weighted_total:.2f}/10"
            for cname, score in vs.criterion_scores.items():
                justification = vs.criterion_justifications.get(cname, "")
                reason_str = f" — {justification}" if justification else ""
                scores_text += f"\n    {cname}: {score:.1f}{reason_str}"
        winner_text = f"{scoring_result.winner_name} ({scoring_result.vendor_scores[0].weighted_total:.2f}/10)"

    system = SCORING_SYSTEM_PROMPT.format(
        context_summary=context_summary,
        criteria_table=criteria_table or "No criteria defined",
        scores_matrix=scores_text or "No scores computed",
        winner=winner_text,
    )

    try:
        response = await llm.ainvoke([SystemMessage(content=system)] + list(messages))
    except Exception as e:
        logger.error("Scoring conversational LLM failed: %s", e)
        from langchain_core.messages import AIMessage
        error_detail = "scoring data was generated" if scoring_result else "scoring could not be completed"
        response = AIMessage(
            content=f"I encountered an error generating the analysis ({error_detail}). "
            f"Please try sending another message or check that your LLM provider is running correctly."
        )

    return {
        "messages": [response],
        "scoring_result": scoring_result,
        "criteria": criteria,
        "current_phase": "scoring",
    }
