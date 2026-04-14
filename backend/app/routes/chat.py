import json
import logging
import traceback
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator
from langchain_core.messages import HumanMessage

from app.models.chat import ChatRequest
from app.agent.graph import graph

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])


class OverridePhaseRequest(BaseModel):
    session_id: str
    target_phase: str
    comparison_approved: bool | None = None

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, v: str) -> str:
        if not v or len(v) > 128 or ".." in v or "/" in v:
            raise ValueError("Invalid session_id")
        return v

    @field_validator("target_phase")
    @classmethod
    def validate_target_phase(cls, v: str) -> str:
        valid_phases = {"define", "intelligence", "scoring", "review", "generation"}
        if v not in valid_phases:
            raise ValueError(f"Invalid phase. Must be one of: {valid_phases}")
        return v


def _serialize_vendors(vendors):
    if not vendors:
        return []
    return [v.model_dump() if hasattr(v, "model_dump") else v for v in vendors]


def _serialize_scoring(scoring_result):
    if not scoring_result:
        return None
    return scoring_result.model_dump() if hasattr(scoring_result, "model_dump") else scoring_result


def _serialize_criteria(criteria):
    if not criteria:
        return None
    return [c.model_dump() if hasattr(c, "model_dump") else c for c in criteria]


@router.post("/chat/override-phase")
async def override_phase(request: OverridePhaseRequest):
    config = {"configurable": {"thread_id": request.session_id}}
    try:
        update_data: dict = {"current_phase": request.target_phase}
        if request.comparison_approved is not None:
            update_data["comparison_approved"] = request.comparison_approved
        # Clear downstream scoring data when navigating back to intelligence
        if request.target_phase == "intelligence":
            update_data["scoring_result"] = None
            update_data["criteria"] = None
        graph.update_state(config, update_data)

        state = graph.get_state(config)
        values = state.values if state else {}

        result: dict = {"status": "success", "phase": request.target_phase}
        if values.get("comparison_context"):
            ctx = values["comparison_context"]
            result["comparison_context"] = ctx.model_dump() if hasattr(ctx, "model_dump") else ctx
        if values.get("vendors"):
            result["vendors"] = _serialize_vendors(values["vendors"])
        if values.get("scoring_result"):
            result["scoring_result"] = _serialize_scoring(values["scoring_result"])
        if values.get("criteria"):
            result["criteria"] = _serialize_criteria(values["criteria"])
        result["comparison_approved"] = values.get("comparison_approved", False)

        return result
    except Exception as e:
        return {"status": "error", "message": str(e)}


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    config = {"configurable": {"thread_id": request.session_id}}

    current_state = None
    try:
        current_state = graph.get_state(config)
    except Exception:
        pass

    input_data = {"messages": [HumanMessage(content=request.message)]}

    if not current_state or not current_state.values:
        input_data["session_id"] = request.session_id
        input_data["current_phase"] = "define"
        input_data["comparison_approved"] = False
        logger.info("chat_stream: NEW session %s — no prior state", request.session_id)
    else:
        vals = current_state.values
        logger.info("chat_stream: EXISTING session %s — phase=%s vendors=%d scoring=%s",
                     request.session_id,
                     vals.get("current_phase"),
                     len(vals.get("vendors") or []),
                     bool(vals.get("scoring_result")))

    phase_node_names = {"define", "intelligence", "scoring", "review", "generation"}

    def _build_state_update(output: dict) -> dict:
        phase = output.get("current_phase", "define")
        state_update: dict = {"phase": phase}
        if output.get("comparison_context"):
            ctx = output["comparison_context"]
            state_update["comparison_context"] = ctx.model_dump() if hasattr(ctx, "model_dump") else ctx
        if output.get("vendors"):
            state_update["vendors"] = _serialize_vendors(output["vendors"])
        if output.get("scoring_result"):
            state_update["scoring_result"] = _serialize_scoring(output["scoring_result"])
        if output.get("criteria"):
            state_update["criteria"] = _serialize_criteria(output["criteria"])
        if output.get("pptx_path"):
            state_update["pptx_path"] = output["pptx_path"]
        if "comparison_approved" in output:
            state_update["comparison_approved"] = output["comparison_approved"]
        return state_update

    async def event_generator():
        last_emitted_phase = None
        try:
            async for event in graph.astream_events(
                input_data, config=config, version="v2"
            ):
                kind = event["event"]

                # Debug: log all non-stream events to trace SSE pipeline
                if kind not in ("on_chat_model_stream", "on_chain_start", "on_chain_stream"):
                    logger.debug("SSE event: kind=%s name=%s", kind, event.get("name", ""))

                if kind not in ("on_chat_model_stream", "on_chain_start", "on_chain_stream", "on_chain_end"):
                    print(f"[SSE-DEBUG] event kind={kind} name={event.get('name', '')}", flush=True)

                if kind == "on_chat_model_stream":
                    tags = event.get("tags", [])
                    if "extraction" in tags:
                        continue
                    chunk = event["data"]["chunk"]
                    if hasattr(chunk, "content") and chunk.content:
                        yield f"data: {json.dumps({'type': 'token', 'content': chunk.content})}\n\n"

                elif kind == "on_custom_event":
                    event_name = event.get("name", "")
                    print(f"[SSE-DEBUG] custom_event: {event_name} data_keys={list(event.get('data', {}).keys()) if isinstance(event.get('data'), dict) else type(event.get('data'))}", flush=True)
                    if event_name == "scraping_progress":
                        progress_data = event.get("data", {})
                        yield f"data: {json.dumps({'type': 'progress', 'category': 'scraping', **progress_data})}\n\n"
                    elif event_name == "scoring_progress":
                        progress_data = event.get("data", {})
                        yield f"data: {json.dumps({'type': 'progress', 'category': 'scoring', **progress_data})}\n\n"
                    elif event_name == "vendor_update":
                        vendor_data = event.get("data", {})
                        vendor_count = len(vendor_data.get("vendors", []))
                        print(f"[SSE-DEBUG] vendor_update: {vendor_count} vendors", flush=True)
                        if vendor_data.get("vendors"):
                            yield f"data: {json.dumps({'type': 'state_update', 'phase': 'intelligence', 'vendors': vendor_data['vendors']})}\n\n"
                    elif event_name == "scoring_update":
                        scoring_data = event.get("data", {})
                        update_payload: dict = {"type": "state_update", "phase": "scoring"}
                        if scoring_data.get("scoring_result"):
                            update_payload["scoring_result"] = scoring_data["scoring_result"]
                        if scoring_data.get("criteria"):
                            update_payload["criteria"] = scoring_data["criteria"]
                        yield f"data: {json.dumps(update_payload)}\n\n"

                elif kind == "on_chain_end":
                    name = event.get("name", "")
                    output = event["data"].get("output", {})
                    is_phase = name in phase_node_names or any(name.endswith(f":{n}") or name.endswith(f"_{n}") for n in phase_node_names)
                    print(f"[SSE-DEBUG] on_chain_end name={name} is_phase={is_phase} output_type={type(output).__name__} has_phase={'current_phase' in output if isinstance(output, dict) else 'N/A'}", flush=True)
                    if is_phase:
                        if isinstance(output, dict) and "current_phase" in output:
                            vendor_count = len(output.get("vendors", []))
                            print(f"[SSE-DEBUG] phase node output: phase={output.get('current_phase')} vendors={vendor_count} scoring={bool(output.get('scoring_result'))}", flush=True)
                            state_update = _build_state_update(output)
                            last_emitted_phase = state_update["phase"]
                            yield f"data: {json.dumps({'type': 'state_update', **state_update})}\n\n"

        except Exception as e:
            logger.error("SSE stream error: %s\n%s", e, traceback.format_exc())
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

        # Always emit final state — guarantees frontend gets latest vendors/scores
        # even if the on_chain_end event was missed or had incomplete output
        try:
            final_state = graph.get_state(config)
            if final_state and final_state.values:
                vals = final_state.values
                state_update = _build_state_update(vals)
                print(f"[SSE-DEBUG] FINAL STATE SYNC: phase={state_update.get('phase')} vendors={len(state_update.get('vendors', []))} scoring={bool(state_update.get('scoring_result'))} criteria={len(state_update.get('criteria', [])) if state_update.get('criteria') else 0} pptx_path={bool(state_update.get('pptx_path'))}", flush=True)
                yield f"data: {json.dumps({'type': 'state_update', **state_update})}\n\n"
        except Exception as e:
            logger.error("Final state sync error: %s\n%s", e, traceback.format_exc())

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
