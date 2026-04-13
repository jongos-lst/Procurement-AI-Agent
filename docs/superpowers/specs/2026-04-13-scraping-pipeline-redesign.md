# Scraping Pipeline Redesign: LLM-First Extraction

**Date:** 2026-04-13
**Status:** Approved
**Approach:** A — LLM-First Extraction

## Problem

The current scraping pipeline uses DuckDuckGo search + Crawl4AI + BeautifulSoup heuristic extraction. Results contain:
- Gartner reviewer metadata as "strengths" (job titles, company sizes)
- HTML artifacts in weaknesses (`relPostID`, markup fragments)
- Cross-vendor contamination (Azure content under AWS profiles)
- Unreliable spec/pricing/warranty extraction from arbitrary page structures

The LLM extraction step faithfully structures this garbage into vendor profiles.

## Design Principle

> "At least come up with one accurate website scraped — one scraped is better than nothing useful."

Quality over quantity. Fewer pages, better selection, LLM-only extraction.

---

## Section 1: Pipeline Architecture

Five-step pipeline replacing the current BS4 heuristic approach:

1. **DDG Search** — 2 targeted queries per vendor (e.g., `"{vendor}" "{category}" official site`, `"{vendor}" "{category}" pricing features`)
2. **LLM URL Selection** — LLM picks 1-2 best URLs from search results. Avoids Gartner/G2 aggregator pages, forums, job boards.
3. **Crawl4AI Fetch** — Fetches only the selected pages. Uses markdown output mode (not raw HTML).
4. **LLM Structured Extraction** — LLM extracts all structured data from page markdown. No BS4 heuristics.
5. **Confidence Assignment** — LLM assigns confidence score (0.0-1.0) based on source relevance/authority.

**Fallback:** If no useful URL is found or crawling fails, return a low-confidence result with empty fields rather than fabricating data from garbage.

---

## Section 2: LLM Prompts

### URL Selection Prompt

Given DDG search results (title + snippet + URL), selects 1-2 most relevant URLs.

**Selection criteria:**
- Prefer official vendor pages, product docs, pricing pages
- Avoid generic listicles, forums, job boards, login pages
- Avoid Gartner/G2 review aggregator pages (root cause of garbage metadata)
- Returns JSON array of URLs with a one-line reason for each pick

### Structured Extraction Prompt

Given page markdown + vendor name + category, extracts:
- `description`: 2-3 sentence product summary
- `strengths`: list of genuine product strengths
- `weaknesses`: list of genuine product weaknesses
- `pricing_info`: any pricing details found (or null)
- `use_cases`: target use cases / industries
- `source_url`: the URL extracted from
- `confidence`: 0.0-1.0 relevance score

**Negative instruction:** "Do NOT include reviewer demographics, company sizes, job titles, HTML artifacts, or content about other vendors."

### Prompt Location

Both prompts live inside `web_scraper.py` as module-level constants — they are scraper-internal, not part of the agent's conversational prompts in `prompts.py`.

### Intelligence Node Integration

The existing `VENDOR_EXTRACTION_PROMPT` in `prompts.py` is unchanged. It continues to merge scraped data + RAG context into the final conversational vendor profile summary.

---

## Section 3: Data Model & Confidence Scoring

### ScrapedVendorData (revised Pydantic model)

```python
class ScrapedVendorData(BaseModel):
    vendor_name: str
    source_url: str
    description: str | None
    strengths: list[str]       # replaces pros
    weaknesses: list[str]      # replaces cons
    pricing_info: str | None   # replaces pricing_raw
    use_cases: list[str]       # new field
    raw_markdown: str          # kept for RAG indexing
    confidence: float          # 0.0-1.0, LLM-assigned
```

**Removed fields:** `specs`, `warranty`, `review_scores`, `review_count` — unreliably extracted by BS4.

### Confidence Scoring

Entirely LLM-assigned during extraction. Guidelines in prompt:
- **0.8-1.0:** Official vendor page with product details
- **0.5-0.7:** Third-party review/comparison with substantive content
- **0.2-0.4:** Tangentially relevant page
- **0.0-0.1:** Irrelevant or wrong vendor content

### Fallback Behavior

If Crawl4AI fails or no useful URL is found: return `ScrapedVendorData` with empty strengths/weaknesses, `confidence=0.0`, description = "No reliable web source found."

---

## Section 4: Code Changes

### Removed from `web_scraper.py`

All BS4 heuristic functions:
- `_extract_pros_cons()`
- `_extract_spec_tables()`
- `_extract_pricing()`
- `_extract_review_data()`
- `_extract_warranty()`
- `_is_genuine_procon()`
- `_GARBAGE_PATTERNS` regex list
- `_is_cross_vendor()`
- `_extract_from_crawl_result()` (BS4 orchestrator)

### Kept from `web_scraper.py`

- `_search_ddg()` — minor tweak to return structured results (title, snippet, URL)
- `_crawl_url()` — Crawl4AI browser crawling, unchanged
- `scrape_vendor_deep()` — rewritten as new pipeline orchestrator

### New functions in `web_scraper.py`

- `_select_best_urls(search_results, vendor_name, category)` — LLM picks 1-2 URLs
- `_extract_with_llm(markdown, vendor_name, category, source_url)` — LLM extracts structured data

### LLM Usage

- Uses existing `get_llm()` with `temperature=0`
- Two additional LLM calls per vendor (URL selection + extraction)
- Fewer pages crawled (1-2 vs up to 5), so net latency is similar

### No Changes Required

- `intelligence_node` — calls `scrape_vendor_deep(vendor_name, category)`, same interface
- `prompts.py` — `VENDOR_EXTRACTION_PROMPT` unchanged, still merges scraper + RAG data
- `rag.py` — indexes `raw_markdown` as before
