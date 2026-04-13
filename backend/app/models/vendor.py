from pydantic import BaseModel
from typing import Optional


class VendorProfile(BaseModel):
    id: str
    name: str
    vendor: str
    category: str
    price: Optional[float] = None
    specs: dict[str, str] = {}
    pros: list[str] = []
    cons: list[str] = []
    source: str = "user"  # "user" | "scraped" | "rag"
    source_url: Optional[str] = None
    raw_intel: Optional[str] = None
    review_summary: Optional[str] = None       # e.g. "4.2/5 across 847 reviews"
    confidence_score: float = 0.0               # 0.0-1.0, data reliability
    sources_count: int = 0                      # number of distinct sources used
