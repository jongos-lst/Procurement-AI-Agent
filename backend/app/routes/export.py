import os
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.agent.graph import graph

router = APIRouter(prefix="/api", tags=["export"])


@router.get("/comparisons/{session_id}/export/pptx")
async def export_pptx(session_id: str):
    config = {"configurable": {"thread_id": session_id}}

    try:
        state = graph.get_state(config)
        if not state or not state.values:
            raise HTTPException(status_code=404, detail="Session not found")

        pptx_path = state.values.get("pptx_path")
        if not pptx_path or not os.path.exists(pptx_path):
            raise HTTPException(status_code=404, detail="Report not generated yet")

        filename = os.path.basename(pptx_path)
        return FileResponse(
            pptx_path,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            filename=filename,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
