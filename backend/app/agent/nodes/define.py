import json
from langchain_core.messages import SystemMessage
from app.agent.state import AgentState
from app.agent.prompts import DEFINE_SYSTEM_PROMPT
from app.models.comparison import ComparisonContext
from app.services.llm import get_llm


EXTRACTION_PROMPT = """You are a data extraction assistant. Analyze the full conversation and extract every piece of comparison context mentioned so far.

Return a JSON object. Use null for any field NOT explicitly mentioned or clearly implied. Do not guess or infer values that weren't stated.

Fields:
- comparison_title: string or null (e.g., "Laptop fleet evaluation")
- category: string or null (e.g., "Laptops", "Cloud Providers", "CRM Tools")
- use_case: string or null (e.g., "Field service fleet of 200 units")
- budget_range: string or null (e.g., "$500-$2000 per unit")
- priorities: list of strings or null (e.g., ["durability", "battery life", "cost"])
- team_size: number or null
- timeline: string or null (e.g., "Q3 2026")
- environment: string or null (e.g., "Outdoor, extreme temps, rain")
- current_solution: string or null (e.g., "Currently using Dell Latitude 5430")
- decision_criteria: string or null (e.g., "TCO over 3 years, support quality")
- vendor_names: list of strings or null (e.g., ["Dell", "Lenovo", "HP"])

Return ONLY valid JSON. No markdown, no explanation."""


async def define_node(state: AgentState) -> dict:
    """Phase 01: Collect comparison context through conversation."""
    llm = get_llm()
    context = state.get("comparison_context") or ComparisonContext()

    # Extract context fields from conversation
    messages = state["messages"]
    if len(messages) > 1:
        extraction_llm = get_llm(streaming=False, temperature=0).with_config(tags=["extraction"])
        extraction_messages = list(messages) + [
            SystemMessage(content=EXTRACTION_PROMPT)
        ]
        extraction_result = await extraction_llm.ainvoke(extraction_messages)
        try:
            content = extraction_result.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            extracted = json.loads(content.strip())
            for field, value in extracted.items():
                if value is not None and hasattr(context, field):
                    setattr(context, field, value)
        except (json.JSONDecodeError, IndexError):
            pass

    # Build the conversational response
    missing = context.get_missing_required_fields()
    collected = {
        k: v for k, v in context.model_dump().items()
        if v is not None and v != []
    }

    field_labels = {
        "category": "Category",
        "use_case": "Use Case",
        "priorities": "Priorities",
        "budget_range": "Budget Range",
        "vendor_names": "Vendors to Compare",
    }

    collected_str = "\n".join(
        f"  {k.replace('_', ' ').title()}: {v}" for k, v in collected.items()
    ) if collected else "None yet"
    missing_str = ", ".join(field_labels.get(f, f) for f in missing) if missing else "All required fields collected!"

    system = DEFINE_SYSTEM_PROMPT.format(
        collected_fields=collected_str,
        missing_fields=missing_str,
    )

    response = await llm.ainvoke([SystemMessage(content=system)] + list(messages))

    new_phase = "define" if missing else "intelligence"

    return {
        "messages": [response],
        "comparison_context": context,
        "current_phase": new_phase,
    }
