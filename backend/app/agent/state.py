from typing import Annotated, Optional, Literal
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage

from app.models.comparison import ComparisonContext
from app.models.vendor import VendorProfile
from app.models.scoring import ScoringResult, ScoringCriterion


class AgentState(TypedDict):
    """Central state flowing through the LangGraph workflow."""
    # Conversation
    messages: Annotated[list[BaseMessage], add_messages]
    session_id: str
    current_phase: Literal[
        "define", "intelligence", "scoring", "review", "generation", "complete"
    ]

    # Phase 01 — Define Comparison
    comparison_context: Optional[ComparisonContext]

    # Phase 02 — Gather Intelligence
    vendors: Optional[list[VendorProfile]]

    # Phase 03 — Score & Compare
    scoring_result: Optional[ScoringResult]
    criteria: Optional[list[ScoringCriterion]]

    # Phase 04 — Review
    comparison_approved: bool

    # Phase 05 — Export
    pptx_path: Optional[str]
