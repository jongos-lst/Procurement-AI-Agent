import logging
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def scrape_vendor_info(vendor_name: str, category: str = "") -> str | None:
    """Search the web for vendor info and return cleaned text."""
    try:
        from duckduckgo_search import DDGS

        query = f"{vendor_name} {category} specs reviews pricing".strip()
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))

        if not results:
            return None

        texts = []
        for r in results:
            url = r.get("href") or r.get("link", "")
            body = r.get("body", "")
            texts.append(f"Source: {url}\n{body}")

            # Try to scrape the full page
            try:
                resp = requests.get(url, timeout=10, headers={
                    "User-Agent": "Mozilla/5.0 (compatible; ProcurementAgent/1.0)"
                })
                if resp.ok:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for tag in soup(["script", "style", "nav", "footer", "header"]):
                        tag.decompose()
                    page_text = soup.get_text(separator="\n", strip=True)
                    texts.append(page_text[:3000])
            except Exception:
                pass

        combined = f"\n\n---\n\n".join(texts)
        return combined[:8000] if combined else None

    except Exception as e:
        logger.warning("Vendor scraping failed for %s: %s", vendor_name, e)
        return None


def scrape_comparison(vendor_a: str, vendor_b: str, category: str = "") -> str | None:
    """Search for head-to-head comparison articles."""
    try:
        from duckduckgo_search import DDGS

        query = f"{vendor_a} vs {vendor_b} {category} comparison review".strip()
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))

        if not results:
            return None

        texts = []
        for r in results:
            body = r.get("body", "")
            texts.append(body)

        return "\n\n".join(texts)[:5000] if texts else None

    except Exception as e:
        logger.warning("Comparison scraping failed for %s vs %s: %s", vendor_a, vendor_b, e)
        return None
