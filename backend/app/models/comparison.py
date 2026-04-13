from pydantic import BaseModel
from typing import Optional


class ComparisonContext(BaseModel):
    comparison_title: Optional[str] = None
    category: Optional[str] = None
    use_case: Optional[str] = None
    budget_range: Optional[str] = None
    priorities: Optional[list[str]] = None
    team_size: Optional[int] = None
    timeline: Optional[str] = None
    environment: Optional[str] = None
    current_solution: Optional[str] = None
    decision_criteria: Optional[str] = None
    vendor_names: Optional[list[str]] = None

    def get_missing_required_fields(self) -> list[str]:
        required = {
            "category": self.category,
            "use_case": self.use_case,
            "priorities": self.priorities,
        }
        return [field for field, value in required.items() if not value]

    def is_complete(self) -> bool:
        return len(self.get_missing_required_fields()) == 0
