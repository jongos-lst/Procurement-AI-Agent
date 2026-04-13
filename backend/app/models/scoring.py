from pydantic import BaseModel


class ScoringCriterion(BaseModel):
    name: str
    weight: float  # 0.0-1.0, should sum to 1.0
    description: str


class VendorScore(BaseModel):
    vendor_id: str
    vendor_name: str
    criterion_scores: dict[str, float]  # criterion_name -> 1-10 score
    weighted_total: float
    rank: int
    strengths: list[str]
    weaknesses: list[str]


class ScoringResult(BaseModel):
    criteria: list[ScoringCriterion]
    vendor_scores: list[VendorScore]
    winner_id: str
    winner_name: str
    summary: str
    assumptions: list[str]
