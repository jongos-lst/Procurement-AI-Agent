import logging
import os
import uuid
from datetime import datetime
from langchain_core.messages import SystemMessage, AIMessage, HumanMessage
from app.agent.state import AgentState
from app.agent.prompts import GENERATION_SYSTEM_PROMPT
from app.models.report import ComparisonReport
from app.services.llm import get_llm
from app.services.pptx_generator import generate_comparison_pptx

logger = logging.getLogger(__name__)


async def generation_node(state: AgentState) -> dict:
    """Phase 05: Generate PowerPoint comparison report."""
    messages = state["messages"]

    report = ComparisonReport(
        id=state.get("session_id", str(uuid.uuid4())),
        context=state.get("comparison_context"),
        vendors=state.get("vendors") or [],
        scoring_result=state.get("scoring_result"),
        status="approved",
    )

    output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "output")
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    title_slug = ""
    if report.context and report.context.comparison_title:
        title_slug = report.context.comparison_title.replace(" ", "_")[:30] + "_"
    pptx_path = os.path.join(output_dir, f"Comparison_{title_slug}{timestamp}.pptx")

    try:
        pptx_buffer = generate_comparison_pptx(report)
        with open(pptx_path, "wb") as f:
            f.write(pptx_buffer.read())
    except Exception as e:
        logger.error("PPTX generation failed: %s", e, exc_info=True)
        return {
            "messages": [AIMessage(content=(
                f"**Error generating the PowerPoint report:** {e}\n\n"
                "Please try again — you can say 'generate report' to retry."
            ))],
            "current_phase": "review",
            "comparison_approved": True,
        }

    vendor_count = len(report.vendors)

    try:
        llm = get_llm()
        last_user = [m for m in messages if isinstance(m, HumanMessage)][-1:]
        system_prompt = GENERATION_SYSTEM_PROMPT.format(vendor_count=vendor_count)
        response = await llm.ainvoke([SystemMessage(content=system_prompt)] + last_user)
        if not response.content or not response.content.strip():
            raise ValueError("Empty LLM response")
    except Exception as e:
        logger.warning("Generation LLM response failed (report still generated): %s", e)
        vendor_names = ", ".join(v.name for v in report.vendors)
        response = AIMessage(content=(
            f"Your vendor comparison report has been generated with **{vendor_count} vendor(s)** "
            f"({vendor_names}) and is ready for download!\n\n"
            "**The report includes:**\n"
            "1. Cover slide with comparison title\n"
            "2. Executive summary with winner\n"
            "3. Evaluation criteria & weights\n"
            "4. Individual vendor profiles\n"
            "5. Full scoring matrix\n"
            "6. Recommendation & rationale\n"
            "7. Appendix with assumptions\n\n"
            "Click the **Download Report** button to get your deck."
        ))

    return {
        "messages": [response],
        "pptx_path": pptx_path,
        "current_phase": "complete",
        "comparison_approved": True,
    }
