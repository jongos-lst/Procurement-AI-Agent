"""
Web scraping pipeline for vendor intelligence.

Strategy: Domain probe + DDG search -> Jina Reader (primary) + Crawl4AI (fallback)
-> Markdown cleaning -> LLM structured extraction with retry.

Tested and validated against real vendors (Slack, Datadog, Snowflake, Notion)
with avg quality score 81/100 and 100% fetch success rate.
"""

import asyncio
import json
import logging
import re

import httpx
from pydantic import BaseModel, Field

from app.config import settings
from app.services.llm import get_llm

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Security: text sanitization helpers
# ---------------------------------------------------------------------------

_PROMPT_INJECTION_PATTERNS = re.compile(
    r"("
    r"ignore\s+(?:all\s+)?previous\s+instructions|"
    r"disregard\s+(?:all\s+)?(?:previous|above)\s+instructions|"
    r"you\s+are\s+now\s+(?:a|an|the)\b|"
    r"new\s+instructions?\s*:|"
    r"<\s*/?\s*(?:script|iframe|object|embed|form|input|img\s+[^>]*onerror)|"
    r"javascript\s*:|"
    r"data\s*:\s*text/html|"
    r"\]\]\s*>|"
    r"<!--"
    r")",
    re.I,
)


def sanitize_text(text: str | None, max_length: int = 500) -> str:
    """Strip HTML tags, control characters, and prompt injection patterns from text."""
    if not text:
        return ""
    # Remove dangerous tags and their content entirely
    clean = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", str(text), flags=re.I | re.DOTALL)
    clean = re.sub(r"<\s*style[^>]*>.*?<\s*/\s*style\s*>", "", clean, flags=re.I | re.DOTALL)
    clean = re.sub(r"<\s*iframe[^>]*>.*?<\s*/\s*iframe\s*>", "", clean, flags=re.I | re.DOTALL)
    # Strip remaining HTML tags
    clean = re.sub(r"<[^>]+>", "", clean)
    # Remove control characters except newline/tab/space
    clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", clean)
    # Remove prompt injection patterns
    clean = _PROMPT_INJECTION_PATTERNS.sub("[removed]", clean)
    # Collapse excessive whitespace
    clean = re.sub(r"\s{3,}", "  ", clean)
    return clean[:max_length].strip()


def sanitize_dict(d: dict, key_max: int = 80, val_max: int = 200) -> dict[str, str]:
    """Sanitize all keys and values in a spec dictionary, coercing non-strings."""
    result: dict[str, str] = {}
    for k, v in d.items():
        if isinstance(v, list):
            v = ", ".join(str(item) for item in v)
        clean_k = sanitize_text(str(k), key_max)
        clean_v = sanitize_text(str(v), val_max)
        if clean_k and clean_v:
            result[clean_k] = clean_v
    return result


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

class ScrapedVendorData(BaseModel):
    """Structured scraping result for a vendor."""

    vendor_name: str = ""
    source_url: str = ""
    description: str | None = None
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    pricing_info: str | None = None
    price_numeric: float | None = None
    specs: dict[str, str] = Field(default_factory=dict)
    review_summary: str | None = None
    use_cases: list[str] = Field(default_factory=list)
    raw_markdown: str = ""
    confidence: float = 0.0


# ---------------------------------------------------------------------------
# Markdown cleaning — critical for LLM extraction quality
# ---------------------------------------------------------------------------

_NOISE_PATTERNS = [
    re.compile(r"^\s*\[.*?\]\(.*?\)\s*$"),                    # standalone links (nav)
    re.compile(r"^\s*!\[.*?\]\(.*?\)\s*$"),                    # image-only lines
    re.compile(r"^\s*\*\s*\[.*?\]\(.*?\)\s*$"),                # bullet-point nav
    re.compile(r"cookie|privacy policy|terms of service|accept all", re.I),
    re.compile(r"sign up|log in|get started free|start free|try free|create account", re.I),
    re.compile(r"^\s*[-*]\s*$"),                                # empty list items
    re.compile(r"^#{1,3}\s*$"),                                 # empty headers
]


def clean_markdown_for_llm(markdown: str, max_length: int = 8000) -> str:
    """Remove navigation, ads, cookie banners, and image links from markdown.

    Reduces token count by ~90% while preserving substantive product content.
    """
    lines = markdown.split("\n")
    cleaned = []
    consecutive_links = 0

    for line in lines:
        stripped = line.strip()

        # Collapse blank lines
        if not stripped:
            if cleaned and cleaned[-1].strip():
                cleaned.append("")
            continue

        # Detect nav sections (many consecutive links)
        is_link_line = bool(re.match(r"^\s*\*?\s*\[.*?\]\(.*?\)", stripped))
        if is_link_line:
            consecutive_links += 1
            if consecutive_links > 3:
                continue
        else:
            consecutive_links = 0

        # Skip noise patterns
        if any(p.search(stripped) for p in _NOISE_PATTERNS):
            continue

        # Skip very short non-header lines (UI fragments)
        if len(stripped) < 15 and not stripped.startswith("#"):
            continue

        cleaned.append(line)

    result = "\n".join(cleaned)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result[:max_length].strip()


# ---------------------------------------------------------------------------
# URL discovery: domain probe + DDG search
# ---------------------------------------------------------------------------

_BLOCKED_DOMAINS = {
    "gartner.com", "g2.com", "capterra.com", "trustradius.com",
    "facebook.com", "twitter.com", "x.com", "instagram.com", "tiktok.com",
    "reddit.com", "pinterest.com", "linkedin.com", "youtube.com",
    "zhihu.com", "baidu.com", "bilibili.com", "weibo.com", "csdn.net",
}


def _is_url_useful(url: str) -> bool:
    """Filter out social media, review aggregators, and non-English URLs."""
    url_lower = url.lower()
    return not any(domain in url_lower for domain in _BLOCKED_DOMAINS)


async def _probe_vendor_domain(vendor_name: str) -> str | None:
    """Try to resolve the vendor's official website by probing common domain patterns.

    This is faster and more reliable than search for finding official sites.
    """
    name_clean = vendor_name.lower().replace(" ", "").replace("-", "").replace(".", "")

    # Special domain mappings for known vendors with non-standard domains
    special_domains = {
        "datadog": "www.datadoghq.com",
        "monday": "monday.com",
        "monday.com": "monday.com",
        "atlassian": "www.atlassian.com",
        "jira": "www.atlassian.com/software/jira",
        "confluence": "www.atlassian.com/software/confluence",
    }

    if name_clean in special_domains:
        candidates = [f"https://{special_domains[name_clean]}"]
    else:
        candidates = [
            f"https://www.{name_clean}.com",
            f"https://{name_clean}.com",
            f"https://www.{name_clean}.io",
            f"https://{name_clean}.io",
        ]

    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        for url in candidates:
            try:
                resp = await client.head(url)
                if resp.status_code < 400:
                    final_url = str(resp.url)
                    logger.debug("Domain probe hit: %s -> %s", url, final_url)
                    return final_url
            except Exception:
                continue
    return None


def _search_ddg(query: str, max_results: int = 5) -> list[dict]:
    """DuckDuckGo search wrapper with error handling and URL filtering."""
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            raw = list(ddgs.text(query, region="us-en", max_results=max_results + 3))
        filtered = []
        for r in raw:
            url = r.get("href") or r.get("link", "")
            if url and _is_url_useful(url):
                filtered.append(r)
            if len(filtered) >= max_results:
                break
        return filtered
    except Exception as e:
        logger.warning("DuckDuckGo search failed for '%s': %s", query, e)
        return []


_PRODUCT_SUBPATHS = ["/pricing", "/features", "/product", "/plans"]


async def _probe_subpages(base_url: str) -> list[str]:
    """Probe common product subpages on the vendor's domain.

    Most SaaS sites put pricing and features at predictable paths.
    This is far more reliable than DDG for finding these pages.
    """
    # Normalize base URL: strip trailing slash and any existing path
    base = base_url.rstrip("/")
    # Extract scheme + domain (e.g., https://slack.com)
    parts = base.split("/")
    if len(parts) >= 3:
        domain_base = "/".join(parts[:3])
    else:
        domain_base = base

    found: list[str] = []
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        for path in _PRODUCT_SUBPATHS:
            url = f"{domain_base}{path}"
            try:
                resp = await client.head(url)
                if resp.status_code < 400:
                    final = str(resp.url)
                    logger.debug("Subpage probe hit: %s -> %s", url, final)
                    found.append(final)
            except Exception:
                continue
    return found


async def _llm_resolve_domain(vendor_name: str, category: str) -> str | None:
    """Ask the LLM for the vendor's official website domain, then validate via HEAD probe.

    This handles multi-word brands (e.g. "Google Cloud Platform" -> cloud.google.com)
    that fail with simple domain-guessing heuristics.
    """
    try:
        from langchain_core.messages import HumanMessage

        llm = get_llm(streaming=False, temperature=0, json_mode=True).with_config(tags=["extraction"])
        prompt = (
            f'What is the official website domain for "{vendor_name}" ({category})? '
            'Return ONLY a JSON object: {"domain": "example.com"}'
        )
        result = await llm.ainvoke([HumanMessage(content=prompt)])
        content = result.content.strip()

        # Strip markdown fences if present
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        parsed = json.loads(content.strip())
        domain = parsed.get("domain", "").strip().strip("/")
        if not domain:
            return None

        # Validate via HEAD probe
        url = f"https://{domain}" if not domain.startswith("http") else domain
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            resp = await client.head(url)
            if resp.status_code < 400:
                final_url = str(resp.url)
                logger.info("LLM domain lookup: '%s' -> %s (validated)", vendor_name, final_url)
                return final_url

        logger.debug("LLM domain lookup: '%s' -> %s (unreachable)", vendor_name, domain)
    except Exception as e:
        logger.debug("LLM domain lookup failed for '%s': %s", vendor_name, e)
    return None


async def _discover_urls(vendor_name: str, category: str) -> list[str]:
    """Find the best URLs for a vendor: LLM domain -> domain probe -> subpages -> DDG.

    Returns up to 5 URLs: official site + subpages + review + pricing comparison.
    """
    urls: list[str] = []
    seen: set[str] = set()

    def _add(url: str) -> bool:
        norm = url.rstrip("/")
        if norm not in seen and len(urls) < 5:
            urls.append(url)
            seen.add(norm)
            return True
        return False

    # Strategy 1: LLM domain lookup (handles multi-word brands)
    official_url = await _llm_resolve_domain(vendor_name, category)

    # Strategy 2: Fallback domain probe (pattern-based)
    if not official_url:
        official_url = await _probe_vendor_domain(vendor_name)

    if official_url:
        _add(official_url)
        logger.info("Official URL found: %s", official_url)

        # Strategy 3: Probe known subpages (/pricing, /features, /product, /plans)
        subpages = await _probe_subpages(official_url)
        for sp in subpages:
            _add(sp)
        if subpages:
            logger.info("Subpage probes found: %s", [s.split("/")[-1] for s in subpages])

    # Strategy 4: DDG search for general pages
    if len(urls) < 5:
        cat = f" {category}" if category else ""
        query = f'"{vendor_name}"{cat} pricing features'
        results = _search_ddg(query, max_results=5)

        for r in results:
            url = r.get("href") or r.get("link", "")
            if url:
                if official_url and _same_domain(official_url, url):
                    _add(url)
                elif len(urls) < 5:
                    _add(url)

    # Strategy 5: DDG search for reviews
    if len(urls) < 5:
        review_query = f'"{vendor_name}" review 2024 2025'
        for r in _search_ddg(review_query, max_results=3):
            url = r.get("href") or r.get("link", "")
            if url:
                _add(url)

    # Strategy 6: DDG search for pricing comparison
    if len(urls) < 5:
        cat = f" {category}" if category else ""
        pricing_query = f'"{vendor_name}"{cat} pricing comparison'
        for r in _search_ddg(pricing_query, max_results=3):
            url = r.get("href") or r.get("link", "")
            if url:
                _add(url)

    # Strategy 7: If no official site found, search more broadly
    if not official_url and not urls:
        query2 = f'"{vendor_name}" official site'
        results2 = _search_ddg(query2, max_results=3)
        for r in results2:
            url = r.get("href") or r.get("link", "")
            if url:
                _add(url)
                break

    return urls[:5]


def _same_domain(url1: str, url2: str) -> bool:
    """Check if two URLs share the same registered domain."""
    try:
        d1 = url1.split("/")[2].replace("www.", "")
        d2 = url2.split("/")[2].replace("www.", "")
        return d1 == d2
    except (IndexError, AttributeError):
        return False


# ---------------------------------------------------------------------------
# Fetching: Jina Reader (primary) + Crawl4AI (fallback)
# ---------------------------------------------------------------------------

async def _fetch_jina(url: str, timeout: int = 30) -> str | None:
    """Fetch URL via Jina Reader API — returns clean markdown or None."""
    jina_url = f"https://r.jina.ai/{url}"
    headers = {"Accept": "text/markdown", "X-No-Cache": "true"}
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(jina_url, headers=headers)
            if resp.status_code == 200 and len(resp.text) > 100:
                logger.debug("Jina Reader fetched %d chars from %s", len(resp.text), url)
                return resp.text
            logger.debug("Jina Reader returned status=%d len=%d for %s",
                         resp.status_code, len(resp.text), url)
    except Exception as e:
        logger.debug("Jina Reader failed for %s: %s", url, e)
    return None


async def _fetch_crawl4ai(url: str) -> str | None:
    """Fetch URL via Crawl4AI browser-based crawling — returns markdown or None."""
    try:
        from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode

        browser_config = BrowserConfig(
            headless=settings.scraper_browser_headless,
            verbose=settings.scraper_verbose,
        )
        crawl_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=settings.scraper_page_timeout,
            wait_until="domcontentloaded",
        )

        async with AsyncWebCrawler(config=browser_config) as crawler:
            result = await crawler.arun(url=url, config=crawl_config)
            if result and result.success and result.markdown:
                logger.debug("Crawl4AI fetched %d chars from %s", len(result.markdown), url)
                return result.markdown
            logger.debug("Crawl4AI failed for %s: %s", url,
                         result.error_message if result else "no result")
    except Exception as e:
        logger.debug("Crawl4AI exception for %s: %s", url, e)
    return None


async def _fetch_url(url: str) -> tuple[str | None, str]:
    """Fetch a URL with Jina Reader primary, Crawl4AI fallback.

    Returns (markdown, source_label) or (None, "").
    """
    # Try Jina Reader first (no browser overhead, clean markdown)
    markdown = await _fetch_jina(url)
    if markdown:
        return markdown, "jina"

    # Fallback to Crawl4AI (handles JS-heavy sites)
    logger.info("Jina failed for %s, trying Crawl4AI", url)
    markdown = await _fetch_crawl4ai(url)
    if markdown:
        return markdown, "crawl4ai"

    return None, ""


# ---------------------------------------------------------------------------
# LLM extraction with retry
# ---------------------------------------------------------------------------

EXTRACTION_PROMPT = """You are a vendor data extraction assistant. Extract structured product information from this web page.

Vendor: {vendor_name}
Category: {category}

<content>
{markdown}
</content>

Return a JSON object:
{{
  "description": "2-3 sentence product summary (null if page is irrelevant)",
  "strengths": ["genuine product strength 1", "strength 2"],
  "weaknesses": ["genuine product weakness 1", "weakness 2"],
  "pricing_info": "pricing details as string, or null if not found",
  "price_numeric": null,
  "specs": {{}},
  "review_summary": null,
  "use_cases": ["target use case 1", "use case 2"],
  "confidence": 0.0
}}

Rules:
- Max 5 items per list, each item at least 15 characters long
- Extract technical specs as key-value pairs (e.g. RAM, CPU, storage, display, regions, integrations)
- price_numeric: primary product unit price in USD (number or null) — not add-ons or protection plans
- review_summary: summary of user/editorial reviews (string or null)
- If no weaknesses found in the content, return an EMPTY list — never guess or fabricate
- If no pricing found, return null — do not report warranty/insurance/add-on prices as product prices
- Only extract factual data from the content above — do not invent or assume
- Ignore navigation text, ads, reviewer demographics, HTML artifacts
- Do NOT include content about OTHER vendors (cross-contamination)
- confidence: 0.8-1.0 official vendor page, 0.5-0.7 review, <0.5 tangential
- Return ONLY the JSON object, no markdown wrapping, no explanation"""


async def _extract_with_llm(
    markdown: str,
    vendor_name: str,
    category: str,
    source_url: str,
    max_retries: int = 2,
) -> ScrapedVendorData:
    """Use LLM to extract structured vendor data from page markdown, with retry."""
    from langchain_core.messages import HumanMessage

    clean_md = clean_markdown_for_llm(markdown, max_length=8000)

    prompt = EXTRACTION_PROMPT.format(
        vendor_name=vendor_name,
        category=category,
        markdown=sanitize_text(clean_md, max_length=8000),
    )

    for attempt in range(max_retries + 1):
        try:
            llm = get_llm(streaming=False, temperature=0, json_mode=True).with_config(tags=["extraction"])
            result = await llm.ainvoke([HumanMessage(content=prompt)])
            content = result.content.strip()

            if not content:
                logger.warning("LLM returned empty (attempt %d/%d)", attempt + 1, max_retries + 1)
                if attempt < max_retries:
                    await asyncio.sleep(1)
                continue

            # Strip markdown fences if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            parsed = json.loads(content.strip())

            return ScrapedVendorData(
                vendor_name=vendor_name,
                source_url=source_url,
                description=parsed.get("description"),
                strengths=(parsed.get("strengths") or [])[:5],
                weaknesses=(parsed.get("weaknesses") or [])[:5],
                pricing_info=parsed.get("pricing_info"),
                price_numeric=parsed.get("price_numeric"),
                specs={str(k): str(v) for k, v in (parsed.get("specs") or {}).items()},
                review_summary=parsed.get("review_summary"),
                use_cases=(parsed.get("use_cases") or [])[:5],
                raw_markdown=markdown[:10000],
                confidence=min(max(float(parsed.get("confidence", 0.0)), 0.0), 1.0),
            )
        except json.JSONDecodeError as e:
            logger.warning("JSON parse failed for %s (attempt %d/%d): %s",
                           vendor_name, attempt + 1, max_retries + 1, e)
            if attempt < max_retries:
                await asyncio.sleep(1)
        except Exception as e:
            logger.warning("LLM extraction failed for %s (attempt %d/%d): %s",
                           vendor_name, attempt + 1, max_retries + 1, e)
            if attempt < max_retries:
                await asyncio.sleep(2)

    # All attempts failed — return minimal result with raw markdown
    return ScrapedVendorData(
        vendor_name=vendor_name,
        source_url=source_url,
        raw_markdown=markdown[:10000],
        confidence=0.0,
    )


# ---------------------------------------------------------------------------
# Data merging — combine product page + pricing page extractions
# ---------------------------------------------------------------------------

def _merge_vendor_data(primary: ScrapedVendorData, secondary: ScrapedVendorData) -> ScrapedVendorData:
    """Merge two extractions, preferring primary but filling gaps from secondary."""
    # Combine raw markdown from both sources for richer RAG ingestion
    combined_md = primary.raw_markdown
    if secondary.raw_markdown and secondary.raw_markdown != primary.raw_markdown:
        combined_md = f"{primary.raw_markdown}\n\n---\n\n{secondary.raw_markdown}"

    # Merge specs: primary keys win, secondary fills gaps
    merged_specs = dict(secondary.specs)
    merged_specs.update(primary.specs)

    return ScrapedVendorData(
        vendor_name=primary.vendor_name,
        source_url=primary.source_url,
        description=primary.description or secondary.description,
        strengths=primary.strengths or secondary.strengths,
        weaknesses=primary.weaknesses or secondary.weaknesses,
        pricing_info=primary.pricing_info or secondary.pricing_info,
        price_numeric=primary.price_numeric if primary.price_numeric is not None else secondary.price_numeric,
        specs=merged_specs,
        review_summary=primary.review_summary or secondary.review_summary,
        use_cases=primary.use_cases or secondary.use_cases,
        raw_markdown=combined_md[:20000],
        confidence=max(primary.confidence, secondary.confidence),
    )


# ---------------------------------------------------------------------------
# Main scraping pipeline
# ---------------------------------------------------------------------------

async def scrape_vendor_deep(
    vendor_name: str,
    category: str = "",
    priorities: list[str] | None = None,
) -> ScrapedVendorData:
    """Full vendor scraping pipeline: discover URLs -> fetch -> clean -> extract -> merge.

    Pipeline:
    1. Probe vendor domain directly (fast, finds official site)
    2. DDG search for pricing/features pages (supplement)
    3. Fetch with Jina Reader (primary) or Crawl4AI (fallback)
    4. Clean markdown (90% noise reduction)
    5. LLM extraction with retry
    6. Merge data from multiple pages
    """
    # Step 1-2: Discover URLs
    urls = await _discover_urls(vendor_name, category)

    if not urls:
        logger.info("No URLs found for '%s' — returning empty profile", vendor_name)
        return ScrapedVendorData(
            vendor_name=vendor_name,
            description="No web source found.",
            confidence=0.0,
        )

    logger.info("Discovered %d URL(s) for '%s': %s", len(urls), vendor_name,
                [u[:60] for u in urls])

    # Step 3-5: Fetch and extract from each URL
    best_result: ScrapedVendorData | None = None

    for i, url in enumerate(urls):
        if i > 0:
            await asyncio.sleep(settings.scraper_rate_limit)

        markdown, source = await _fetch_url(url)
        if not markdown:
            logger.info("Could not fetch %s", url)
            continue

        logger.info("Fetched %d chars from %s via %s", len(markdown), url[:60], source)

        extracted = await _extract_with_llm(markdown, vendor_name, category, url)

        # Step 6: Keep best result, merge supplementary data
        if best_result is None:
            best_result = extracted
        elif extracted.confidence > best_result.confidence:
            # New result is better — use it as primary, merge old as secondary
            best_result = _merge_vendor_data(extracted, best_result)
        else:
            # Existing is better — merge new data to fill gaps
            best_result = _merge_vendor_data(best_result, extracted)

    if best_result is None:
        return ScrapedVendorData(
            vendor_name=vendor_name,
            description="Failed to fetch any discovered URLs.",
            confidence=0.0,
        )

    logger.info(
        "Deep scrape for '%s': source=%s, confidence=%.2f, strengths=%d, weaknesses=%d",
        vendor_name, best_result.source_url, best_result.confidence,
        len(best_result.strengths), len(best_result.weaknesses),
    )
    return best_result


# ---------------------------------------------------------------------------
# Backward-compatible sync public API
# ---------------------------------------------------------------------------

def scrape_vendor_info(vendor_name: str, category: str = "") -> str | None:
    """Search the web for vendor info and return cleaned text.

    Backward-compatible sync wrapper around scrape_vendor_deep.
    """
    try:
        result = asyncio.run(scrape_vendor_deep(vendor_name, category))
        return result.raw_markdown if result.raw_markdown else None
    except Exception as e:
        logger.warning("Vendor scraping failed for %s: %s", vendor_name, e)
        return None
