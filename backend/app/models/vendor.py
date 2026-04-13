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
