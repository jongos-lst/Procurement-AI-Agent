from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from app.agent.graph import graph
from app.models.comparison import ComparisonContext

router = APIRouter(prefix="/api", tags=["intake"])


class IntakeRequest(BaseModel):
    session_id: str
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


@router.post("/intake")
async def submit_intake(request: IntakeRequest):
    config = {"configurable": {"thread_id": request.session_id}}

    context = ComparisonContext(
        comparison_title=request.comparison_title,
        category=request.category,
        use_case=request.use_case,
        budget_range=request.budget_range,
        priorities=request.priorities,
        team_size=request.team_size,
        timeline=request.timeline,
        environment=request.environment,
        current_solution=request.current_solution,
        decision_criteria=request.decision_criteria,
        vendor_names=request.vendor_names,
    )

    try:
        graph.update_state(config, {
            "comparison_context": context,
            "current_phase": "intelligence" if context.is_complete() else "define",
            "comparison_approved": False,
        })
        return {"success": True, "phase": "intelligence" if context.is_complete() else "define"}
    except Exception as e:
        return {"success": False, "error": str(e)}
