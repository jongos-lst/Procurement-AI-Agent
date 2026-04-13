import json
import logging
from langchain_core.messages import SystemMessage
from app.agent.state import AgentState
from app.agent.prompts import SCORING_SYSTEM_PROMPT
from app.models.scoring import ScoringCriterion
from app.services.llm import get_llm
from app.services.scoring_engine import calculate_scores

logger = logging.getLogger(__name__)


SCORING_EXTRACTION_PROMPT = """You are a procurement scoring assistant. Based on the vendor intelligence gathered, estimate scores for each vendor on each criterion.

Vendors:
{vendors_json}

Criteria:
{criteria_json}

For each vendor, score each criterion from 1-10 (10 = best). Base scores on the gathered intelligence — specs, pros, cons, pricing.

Return a JSON object: {{"vendor_id": {{"criterion_name": score, ...}}, ...}}

Return ONLY valid JSON. No markdown, no explanation."""


CRITERIA_EXTRACTION_PROMPT = """Based on the comparison context, generate appropriate scoring criteria.

Category: {category}
Priorities: {priorities}
Use Case: {use_case}

Return a JSON array of criteria objects:
[{{"name": "criterion_name", "weight": 0.0-1.0, "description": "what this measures"}}]

- Include 4-7 criteria
- Weights should reflect the user's stated priorities
- Weights should sum to approximately 1.0
- Include at least: cost/value criterion, and criteria matching stated priorities

Return ONLY valid JSON. No markdown, no explanation."""


async def scoring_node(state: AgentState) -> dict:
    """Phase 03: Run scoring engine with AI-estimated scores."""
    llm = get_llm()
    context = state.get("comparison_context")
    vendors = state.get("vendors") or []
    existing_criteria = state.get("criteria")
    existing_result = state.get("scoring_result")

    extraction_llm = get_llm(streaming=False, temperature=0).with_config(tags=["extraction"])

    # Generate criteria if not already set
    criteria = existing_criteria
    if not criteria:
        try:
            prompt = CRITERIA_EXTRACTION_PROMPT.format(
                category=context.category if context else "General",
                priorities=", ".join(context.priorities) if context and context.priorities else "value, quality",
                use_case=context.use_case if context else "",
            )
            result = await extraction_llm.ainvoke([SystemMessage(content=prompt)])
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

    # Generate scores matrix via LLM
    scoring_result = existing_result
    if not scoring_result and vendors and criteria:
        try:
            vendors_json = json.dumps([
                {"id": v.id, "name": v.name, "price": v.price,
                 "specs": v.specs, "pros": v.pros, "cons": v.cons}
                for v in vendors
            ])
            criteria_json = json.dumps([
                {"name": c.name, "weight": c.weight, "description": c.description}
                for c in criteria
            ])
            prompt = SCORING_EXTRACTION_PROMPT.format(
                vendors_json=vendors_json,
                criteria_json=criteria_json,
            )
            result = await extraction_llm.ainvoke([SystemMessage(content=prompt)])
            content = result.content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            scores_matrix = json.loads(content.strip())

            scoring_result = calculate_scores(vendors, criteria, scores_matrix)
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
                scores_text += f"\n    {cname}: {score:.1f}"
        winner_text = f"{scoring_result.winner_name} ({scoring_result.vendor_scores[0].weighted_total:.2f}/10)"

    system = SCORING_SYSTEM_PROMPT.format(
        context_summary=context_summary,
        criteria_table=criteria_table or "No criteria defined",
        scores_matrix=scores_text or "No scores computed",
        winner=winner_text,
    )

    messages = state["messages"]
    response = await llm.ainvoke([SystemMessage(content=system)] + list(messages))

    return {
        "messages": [response],
        "scoring_result": scoring_result,
        "criteria": criteria,
        "current_phase": "scoring",
    }
