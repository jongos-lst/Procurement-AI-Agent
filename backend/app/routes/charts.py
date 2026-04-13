from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.agent.graph import graph
from app.services.chart_generator import (
    overall_comparison_bar,
    criteria_radar,
    criteria_breakdown_bar,
    price_comparison_bar,
)

router = APIRouter(prefix="/api", tags=["charts"])

CHART_GENERATORS = {
    "overall": lambda sr, vendors: overall_comparison_bar(sr),
    "radar": lambda sr, vendors: criteria_radar(sr),
    "breakdown": lambda sr, vendors: criteria_breakdown_bar(sr),
    "price": lambda sr, vendors: price_comparison_bar(vendors),
}


@router.get("/charts/{session_id}/{chart_name}")
async def get_chart(session_id: str, chart_name: str):
    if chart_name not in CHART_GENERATORS:
        raise HTTPException(status_code=400, detail=f"Unknown chart: {chart_name}. Available: {list(CHART_GENERATORS.keys())}")

    config = {"configurable": {"thread_id": session_id}}

    try:
        state = graph.get_state(config)
        if not state or not state.values:
            raise HTTPException(status_code=404, detail="Session not found")

        scoring_result = state.values.get("scoring_result")
        vendors = state.values.get("vendors") or []

        if not scoring_result:
            raise HTTPException(status_code=400, detail="No scoring results available")

        generator = CHART_GENERATORS[chart_name]
        buf = generator(scoring_result, vendors)

        return StreamingResponse(buf, media_type="image/png")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
