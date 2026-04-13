from pydantic import BaseModel
from typing import Optional
from app.models.comparison import ComparisonContext
from app.models.vendor import VendorProfile
from app.models.scoring import ScoringResult


class ComparisonReport(BaseModel):
    id: str
    context: Optional[ComparisonContext] = None
    vendors: list[VendorProfile] = []
    scoring_result: Optional[ScoringResult] = None
    summary: Optional[str] = None
    status: str = "draft"  # "draft" | "approved"
