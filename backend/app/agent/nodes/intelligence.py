import asyncio
import json
import logging
from langchain_core.callbacks import dispatch_custom_event
from langchain_core.messages import SystemMessage
from app.agent.state import AgentState
from app.agent.prompts import INTELLIGENCE_SYSTEM_PROMPT
from app.models.vendor import VendorProfile
from app.services.llm import get_llm
from app.services.rag import search_or_scrape, ingest_vendor_data, has_fresh_vendor_data, search_vendor_knowledge
from app.services.web_scraper import scrape_vendor_deep, sanitize_text, _extract_with_llm

logger = logging.getLogger(__name__)


async def _extract_with_retry(llm, messages, max_retries: int = 2):
    """Call extraction LLM with retry on transient errors."""
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            return await llm.ainvoke(messages)
        except Exception as e:
            last_error = e
            if attempt < max_retries:
                logger.warning("Extraction attempt %d failed: %s — retrying", attempt + 1, e)
                await asyncio.sleep(1)
    raise last_error


RESCRAPE_DETECTION_PROMPT = """Analyze the user's latest message. Is the user requesting to rescrape, refresh, or re-gather data for specific vendors?

Look for phrases like: "rescrape", "refresh", "re-gather", "update data for", "get fresh data", "scrape again", "re-fetch"

If YES, return: {{"rescrape": true, "vendors": ["vendor name 1", "vendor name 2"]}}
Use "all" if the user wants ALL vendors refreshed: {{"rescrape": true, "vendors": ["all"]}}

If NO (the user is asking questions, chatting, etc.):
Return: {{"rescrape": false}}

Return ONLY valid JSON. No markdown, no explanation."""


async def _detect_rescrape_request(extraction_llm, messages):
    """Detect if the user is requesting a vendor rescrape/refresh."""
    if len(messages) < 2:
        return None
    try:
        result = await _extract_with_retry(
            extraction_llm,
            list(messages[-3:]) + [SystemMessage(content=RESCRAPE_DETECTION_PROMPT)],
        )
        content = result.content.strip()
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        parsed = json.loads(content.strip())
        if parsed.get("rescrape"):
            return parsed.get("vendors", [])
    except Exception as e:
        logger.warning("Rescrape detection failed: %s", e)
    return None


async def intelligence_node(state: AgentState) -> dict:
    """Phase 02: Gather vendor intelligence via RAG + web scraping."""
    llm = get_llm()
    context = state.get("comparison_context")
    existing_vendors = list(state.get("vendors") or [])
    messages = state["messages"]

    logger.info("intelligence_node called: existing_vendors=%d, messages=%d, phase=%s",
                len(existing_vendors), len(messages), state.get("current_phase"))

    category = context.category if context else ""
    use_case = context.use_case if context else ""
    vendor_names = (context.vendor_names or []) if context else []

    # If no vendor names provided, try to extract from conversation
    if not vendor_names and not existing_vendors:
        extraction_llm = get_llm(streaming=False, temperature=0, json_mode=True).with_config(tags=["extraction"])
        extract_msg = [SystemMessage(content=(
            "Extract all vendor or product names mentioned in the conversation. "
            "Return a JSON array of strings. If none mentioned, return []. "
            "Return ONLY valid JSON."
        ))] + list(messages)[-5:]
        try:
            result = await _extract_with_retry(extraction_llm, extract_msg)
            content = result.content.strip()
            if "```" in content:
                content = content.split("```json")[-1].split("```")[0] if "```json" in content else content.split("```")[1].split("```")[0]
            vendor_names = json.loads(content.strip())
        except Exception:
            pass

    # Build vendor profiles from RAG + scraping
    extraction_llm = get_llm(streaming=False, temperature=0, json_mode=True).with_config(tags=["extraction"])

    priorities = (context.priorities or []) if context else []

    # Sync vendor profiles: remove vendors no longer in the desired list
    if vendor_names:
        desired_set = {n.lower() for n in vendor_names}
        to_remove = [v for v in existing_vendors if v.name.lower() not in desired_set]
        if to_remove:
            logger.info("Removing %d vendor(s) no longer in list: %s",
                        len(to_remove), [v.name for v in to_remove])
            existing_vendors = [v for v in existing_vendors if v.name.lower() in desired_set]

    # Auto-rescrape vendors with low confidence (< 50%)
    LOW_CONFIDENCE_THRESHOLD = 0.5
    low_confidence = [v for v in existing_vendors if v.confidence_score < LOW_CONFIDENCE_THRESHOLD]
    if low_confidence:
        logger.info("Rescraping %d low-confidence vendor(s): %s",
                     len(low_confidence),
                     [(v.name, f"{v.confidence_score:.0%}") for v in low_confidence])
        existing_vendors = [v for v in existing_vendors if v.confidence_score >= LOW_CONFIDENCE_THRESHOLD]

    # Detect explicit rescrape requests from the user
    rescrape_targets = await _detect_rescrape_request(extraction_llm, messages)
    print(f"[INTEL-DEBUG] rescrape_targets={rescrape_targets} existing_vendors={[v.name for v in existing_vendors]} vendor_names={vendor_names}", flush=True)
    if rescrape_targets:
        if "all" in [t.lower() for t in rescrape_targets]:
            logger.info("Force-rescraping ALL vendors per user request")
            existing_vendors = []
        else:
            to_rescrape = []
            for v in existing_vendors:
                for target in rescrape_targets:
                    if target.lower() in v.name.lower() or v.name.lower() in target.lower():
                        to_rescrape.append(v)
                        break
            if to_rescrape:
                logger.info("Force-rescraping %d vendor(s) per user request: %s",
                            len(to_rescrape), [v.name for v in to_rescrape])
                rescrape_ids = {v.id for v in to_rescrape}
                existing_vendors = [v for v in existing_vendors if v.id not in rescrape_ids]

    for name in vendor_names:
        # Skip if we already have this vendor with sufficient confidence
        if any(v.name.lower() == name.lower() for v in existing_vendors):
            continue

        # Check RAG cache first — skip scrape if fresh data exists
        # (rescrape targets were already removed from existing_vendors above,
        # so they'll reach this code path and scrape fresh)
        force_scrape = rescrape_targets is not None
        if not force_scrape and has_fresh_vendor_data(name):
            logger.info("Fresh RAG data exists for '%s' — skipping scrape", name)
            dispatch_custom_event("scraping_progress", {
                "vendor": name, "status": "cached",
                "message": f"Using cached data for {name}",
            })
            rag_text = search_vendor_knowledge(f"{name} {category}", vendor_name=name, k=6)
            if rag_text and rag_text != "No relevant information found in knowledge base.":
                # Extract structured data from cached RAG text
                scraped = await _extract_with_llm(rag_text, name, category, "")
                scraped.source_url = ""
                raw_intel = rag_text
            else:
                scraped = None
                raw_intel = ""
        else:
            # Emit progress: starting scrape
            dispatch_custom_event("scraping_progress", {
                "vendor": name, "status": "scraping",
                "message": f"Searching for {name}...",
            })

            # Deep scrape for structured data (async with Crawl4AI browser)
            scraped = await scrape_vendor_deep(name, category, priorities)

            # Emit progress: scrape complete with summary
            if scraped and scraped.confidence > 0:
                parts = []
                if scraped.price_numeric:
                    parts.append(f"${scraped.price_numeric:,.0f}")
                if scraped.specs:
                    parts.append(f"{len(scraped.specs)} specs")
                if scraped.strengths:
                    parts.append(f"{len(scraped.strengths)} strengths")
                summary = " | ".join(parts) if parts else "basic data"
                dispatch_custom_event("scraping_progress", {
                    "vendor": name, "status": "done",
                    "message": f"Found: {summary} ({scraped.confidence:.0%} confidence)",
                })
            else:
                dispatch_custom_event("scraping_progress", {
                    "vendor": name, "status": "error",
                    "message": f"Limited data found for {name}",
                })

            # Ingest into RAG with rich metadata
            if scraped.raw_markdown:
                ingest_vendor_data(
                    text=scraped.raw_markdown,
                    vendor_name=name,
                    category=category,
                    source_url=scraped.source_url,
                    confidence=scraped.confidence,
                )
            raw_intel = scraped.raw_markdown

        # Map scraper-extracted data directly to profile fields (single-extraction pipeline)
        if scraped:
            pros = list(scraped.strengths)
            cons = list(scraped.weaknesses)
            specs = dict(scraped.specs) if scraped.specs else {}
            price = scraped.price_numeric
            review_summary = scraped.review_summary
        else:
            # No data at all (empty RAG + no scrape)
            pros = []
            cons = []
            specs = {}
            price = None
            review_summary = None

        vendor_id = name.lower().replace(" ", "_").replace("-", "_")
        confidence = scraped.confidence if scraped else 0.1
        source_url = scraped.source_url if scraped else None
        data_source = "scraped" if source_url else "rag" if scraped else "none"
        print(f"[INTEL-DEBUG] Building profile for '{name}': price={price} pros={len(pros) if pros else 0} cons={len(cons) if cons else 0} review={review_summary} confidence={confidence:.2f} source={source_url}", flush=True)
        profile = VendorProfile(
            id=vendor_id,
            name=name,
            vendor=name.split()[0] if name else name,
            category=category,
            price=price,
            specs=specs if isinstance(specs, dict) else {},
            pros=pros if isinstance(pros, list) else [],
            cons=cons if isinstance(cons, list) else [],
            source=data_source,
            source_url=source_url,
            raw_intel=sanitize_text(raw_intel, max_length=2000) if raw_intel else None,
            review_summary=review_summary,
            confidence_score=confidence,
            sources_count=1 if source_url else 0,
        )
        existing_vendors.append(profile)

        # Emit progressive vendor update so frontend can show profiles in real-time
        print(f"[INTEL-DEBUG] dispatching vendor_update: {len(existing_vendors)} vendors: {[v.name for v in existing_vendors]}", flush=True)
        dispatch_custom_event(
            "vendor_update",
            {"vendors": [v.model_dump() for v in existing_vendors]},
        )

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
            f"  Reviews: {v.review_summary or 'No reviews gathered'}\n"
            f"  Data Confidence: {v.confidence_score:.0%} ({v.sources_count} sources)\n"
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

    try:
        response = await llm.ainvoke([SystemMessage(content=system)] + list(messages))
    except Exception as e:
        logger.error("Intelligence conversational LLM failed: %s", e)
        from langchain_core.messages import AIMessage
        vendor_summary = ", ".join(v.name for v in existing_vendors) if existing_vendors else "none gathered"
        response = AIMessage(
            content=f"I gathered data on {len(existing_vendors)} vendor(s) ({vendor_summary}), "
            f"but encountered an LLM error generating the full analysis. "
            f"You can proceed to scoring or try sending another message."
        )

    print(f"[INTEL-DEBUG] RETURNING: {len(existing_vendors)} vendors: {[v.name for v in existing_vendors]}", flush=True)
    return {
        "messages": [response],
        "vendors": existing_vendors,
        "current_phase": "intelligence",
    }
