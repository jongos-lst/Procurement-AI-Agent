from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from app.agent.state import AgentState
from app.agent.nodes.define import define_node
from app.agent.nodes.intelligence import intelligence_node
from app.agent.nodes.scoring import scoring_node
from app.agent.nodes.review import review_node
from app.agent.nodes.generation import generation_node


def router(state: AgentState) -> str:
    """Entry router: dispatch to the correct phase node."""
    phase = state.get("current_phase", "define")
    if phase in ("define", "intelligence", "scoring", "review", "generation"):
        return phase
    return END


def route_after_define(state: AgentState) -> str:
    if state.get("current_phase") == "intelligence":
        return "intelligence"
    return END


def route_after_intelligence(state: AgentState) -> str:
    return END


def route_after_scoring(state: AgentState) -> str:
    return END


def route_after_review(state: AgentState) -> str:
    return END


def route_after_generation(state: AgentState) -> str:
    return END


def build_graph() -> StateGraph:
    """Build the Procurement Agent LangGraph workflow."""
    workflow = StateGraph(AgentState)

    workflow.add_node("define", define_node)
    workflow.add_node("intelligence", intelligence_node)
    workflow.add_node("scoring", scoring_node)
    workflow.add_node("review", review_node)
    workflow.add_node("generation", generation_node)

    workflow.set_conditional_entry_point(router)

    workflow.add_conditional_edges("define", route_after_define)
    workflow.add_conditional_edges("intelligence", route_after_intelligence)
    workflow.add_conditional_edges("scoring", route_after_scoring)
    workflow.add_conditional_edges("review", route_after_review)
    workflow.add_conditional_edges("generation", route_after_generation)

    return workflow


def compile_graph():
    workflow = build_graph()
    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)


graph = compile_graph()
