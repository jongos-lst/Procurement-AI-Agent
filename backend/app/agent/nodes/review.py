import json
import logging
from langchain_core.messages import SystemMessage, AIMessage
from app.agent.state import AgentState
from app.agent.prompts import REVIEW_SYSTEM_PROMPT
from app.services.llm import get_llm

logger = logging.getLogger(__name__)


APPROVAL_CHECK_PROMPT = """Classify the user's latest message into exactly one of these categories:

"approved" — The user explicitly approved the comparison. Examples: "approve", "looks good", "yes generate it", "go ahead", "generate the report", "approved", "ship it"
"changes" — The user wants to modify something. Examples: "change the weight", "adjust scoring", "add another vendor", "remove X"
"reviewing" — The user is asking questions, reviewing, or hasn't decided. Examples: "tell me more about...", "what if we...", "can you explain...", "hmm"

Return ONLY: {{"status": "approved"}} or {{"status": "changes"}} or {{"status": "reviewing"}}
No other text."""


async def review_node(state: AgentState) -> dict:
    """Phase 04: Review comparison with approval detection."""
    llm = get_llm()
    context = state.get("comparison_context")
    vendors = state.get("vendors") or []
    scoring_result = state.get("scoring_result")
    messages = state["messages"]
    approved = state.get("comparison_approved", False)

    # Check if user approved
    if len(messages) > 1 and not approved:
        try:
            extraction_llm = get_llm(streaming=False, temperature=0).with_config(tags=["extraction"])
            check_messages = list(messages[-3:]) + [SystemMessage(content=APPROVAL_CHECK_PROMPT)]
            result = await extraction_llm.ainvoke(check_messages)
            content = result.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            parsed = json.loads(content.strip())
            if parsed.get("status") == "approved":
                approved = True
        except (json.JSONDecodeError, IndexError):
            pass
        except Exception as e:
            logger.warning("Approval extraction failed: %s", e)
            last_msg = str(messages[-1].content).lower()
            approval_keywords = ["approve", "approved", "looks good", "go ahead", "generate", "ship it"]
            if any(kw in last_msg for kw in approval_keywords):
                approved = True

    # Build comparison summary
    sections = []
    if context:
        cd = context.model_dump()
        context_lines = []
        for k, v in cd.items():
            if v is not None and v != []:
                context_lines.append(f"  {k.replace('_', ' ').title()}: {v}")
        sections.append("COMPARISON CONTEXT:\n" + "\n".join(context_lines))

    for vendor in vendors:
        price_str = f"${vendor.price:,.0f}" if vendor.price else "Unknown"
        sections.append(
            f"VENDOR: {vendor.name} ({vendor.vendor})\n"
            f"  Price: {price_str}\n"
            f"  Strengths: {', '.join(vendor.pros[:3]) if vendor.pros else 'N/A'}\n"
            f"  Weaknesses: {', '.join(vendor.cons[:3]) if vendor.cons else 'N/A'}"
        )

    if scoring_result:
        rankings = "\n".join(
            f"  #{vs.rank} {vs.vendor_name}: {vs.weighted_total:.2f}/10"
            for vs in scoring_result.vendor_scores
        )
        sections.append(f"SCORING RESULTS:\n{rankings}\n  Winner: {scoring_result.winner_name}")

    comparison_summary = "\n\n".join(sections)

    system = REVIEW_SYSTEM_PROMPT.format(comparison_summary=comparison_summary)

    try:
        response = await llm.ainvoke([SystemMessage(content=system)] + list(messages)[-6:])
    except Exception as e:
        logger.error("Review LLM call failed: %s", e, exc_info=True)
        response = AIMessage(content=(
            "I encountered a temporary error. Your comparison data is safe. "
            "Please try again — say **'approve'** to generate the report, "
            "or ask me to modify any section."
        ))

    return {
        "messages": [response],
        "comparison_approved": approved,
        "current_phase": "review",
    }
