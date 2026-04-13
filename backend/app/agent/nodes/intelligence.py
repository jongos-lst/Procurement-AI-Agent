import json
import logging
from langchain_core.messages import SystemMessage
from app.agent.state import AgentState
from app.agent.prompts import INTELLIGENCE_SYSTEM_PROMPT
from app.models.vendor import VendorProfile
from app.services.llm import get_llm
from app.services.rag import search_or_scrape

logger = logging.getLogger(__name__)


VENDOR_EXTRACTION_PROMPT = """You are a data extraction assistant. Based on the following raw intelligence about a vendor/product, extract structured information.

Vendor/Product Name: {vendor_name}
Category: {category}

Raw Intelligence:
{raw_text}

Return a JSON object:
- price: number or null (unit price in USD)
- specs: object of key-value pairs (e.g., {{"Processor": "Intel i7", "RAM": "16GB"}})
- pros: list of strings (strengths, max 5)
- cons: list of strings (weaknesses, max 5)

Return ONLY valid JSON. No markdown, no explanation."""


async def intelligence_node(state: AgentState) -> dict:
    """Phase 02: Gather vendor intelligence via RAG + web scraping."""
    llm = get_llm()
    context = state.get("comparison_context")
    existing_vendors = list(state.get("vendors") or [])
    messages = state["messages"]

    category = context.category if context else ""
    use_case = context.use_case if context else ""
    vendor_names = (context.vendor_names or []) if context else []

    # If no vendor names provided, try to extract from conversation
    if not vendor_names and not existing_vendors:
        extraction_llm = get_llm(streaming=False, temperature=0).with_config(tags=["extraction"])
        extract_msg = [SystemMessage(content=(
            "Extract all vendor or product names mentioned in the conversation. "
            "Return a JSON array of strings. If none mentioned, return []. "
            "Return ONLY valid JSON."
        ))] + list(messages)[-5:]
        try:
            result = await extraction_llm.ainvoke(extract_msg)
            content = result.content.strip()
            if "```" in content:
                content = content.split("```json")[-1].split("```")[0] if "```json" in content else content.split("```")[1].split("```")[0]
            vendor_names = json.loads(content.strip())
        except Exception:
            pass

    # Build vendor profiles from RAG + scraping
    extraction_llm = get_llm(streaming=False, temperature=0).with_config(tags=["extraction"])

    for name in vendor_names:
        # Skip if we already have this vendor
        if any(v.name.lower() == name.lower() for v in existing_vendors):
            continue

        query = f"{name} {category} {use_case} specs features pricing reviews"
        raw_intel = search_or_scrape(query, vendor_name=name, k=4)

        # Extract structured data from raw intelligence
        specs = {}
        pros = []
        cons = []
        price = None

        if raw_intel and raw_intel != "No relevant information found in knowledge base.":
            try:
                extract_prompt = VENDOR_EXTRACTION_PROMPT.format(
                    vendor_name=name, category=category, raw_text=raw_intel[:3000]
                )
                result = await extraction_llm.ainvoke([SystemMessage(content=extract_prompt)])
                content = result.content.strip()
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0]
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0]
                parsed = json.loads(content.strip())
                price = parsed.get("price")
                specs = parsed.get("specs", {})
                pros = parsed.get("pros", [])
                cons = parsed.get("cons", [])
            except Exception as e:
                logger.warning("Vendor extraction failed for %s: %s", name, e)

        vendor_id = name.lower().replace(" ", "_").replace("-", "_")
        profile = VendorProfile(
            id=vendor_id,
            name=name,
            vendor=name.split()[0] if name else name,
            category=category,
            price=price,
            specs=specs if isinstance(specs, dict) else {},
            pros=pros if isinstance(pros, list) else [],
            cons=cons if isinstance(cons, list) else [],
            source="scraped" if raw_intel else "user",
            raw_intel=raw_intel[:2000] if raw_intel else None,
        )
        existing_vendors.append(profile)

    # Build response
    vendor_profiles_text = ""
    for v in existing_vendors:
        specs_str = ", ".join(f"{k}: {val}" for k, val in v.specs.items()) if v.specs else "No specs gathered"
        vendor_profiles_text += (
            f"\n**{v.name}** ({v.vendor})\n"
            f"  Price: {'$' + f'{v.price:,.0f}' if v.price else 'Unknown'}\n"
            f"  Specs: {specs_str}\n"
            f"  Pros: {', '.join(v.pros[:3]) if v.pros else 'None gathered'}\n"
            f"  Cons: {', '.join(v.cons[:3]) if v.cons else 'None gathered'}\n"
        )

    rag_context = ""
    if context and context.priorities:
        rag_query = f"{category} comparison {' '.join(context.priorities[:3])}"
        rag_context = search_or_scrape(rag_query, k=3)

    context_summary = "Not available"
    if context:
        cd = context.model_dump()
        context_summary = "\n".join(
            f"  {k.replace('_', ' ').title()}: {v}" for k, v in cd.items() if v is not None and v != []
        )

    system = INTELLIGENCE_SYSTEM_PROMPT.format(
        context_summary=context_summary,
        vendor_profiles=vendor_profiles_text or "No vendors gathered yet.",
        rag_context=rag_context or "No additional intelligence available.",
    )

    response = await llm.ainvoke([SystemMessage(content=system)] + list(messages))

    return {
        "messages": [response],
        "vendors": existing_vendors,
        "current_phase": "intelligence",
    }
