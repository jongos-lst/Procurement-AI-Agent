import io
from app.models.scoring import ScoringResult, ScoringCriterion, VendorScore
from app.models.vendor import VendorProfile
from app.services.chart_generator import (
    overall_comparison_bar,
    criteria_radar,
    criteria_breakdown_bar,
    price_comparison_bar,
)


def _make_scoring_result() -> ScoringResult:
    return ScoringResult(
        criteria=[
            ScoringCriterion(name="Cost", weight=0.3, description="Price"),
            ScoringCriterion(name="Quality", weight=0.3, description="Build"),
            ScoringCriterion(name="Support", weight=0.2, description="Help"),
            ScoringCriterion(name="Features", weight=0.2, description="Specs"),
        ],
        vendor_scores=[
            VendorScore(
                vendor_id="a", vendor_name="Vendor A",
                criterion_scores={"Cost": 8.0, "Quality": 7.0, "Support": 6.0, "Features": 9.0},
                weighted_total=7.6, rank=1, strengths=["Features"], weaknesses=[],
            ),
            VendorScore(
                vendor_id="b", vendor_name="Vendor B",
                criterion_scores={"Cost": 6.0, "Quality": 9.0, "Support": 8.0, "Features": 5.0},
                weighted_total=7.1, rank=2, strengths=["Quality"], weaknesses=["Features"],
            ),
        ],
        winner_id="a", winner_name="Vendor A",
        summary="Vendor A wins", assumptions=[],
    )


def _make_vendors() -> list[VendorProfile]:
    return [
        VendorProfile(id="a", name="Vendor A", vendor="A", category="Test", price=1500),
        VendorProfile(id="b", name="Vendor B", vendor="B", category="Test", price=1200),
    ]


class TestChartGenerator:
    def test_overall_bar(self):
        buf = overall_comparison_bar(_make_scoring_result())
        assert isinstance(buf, io.BytesIO)
        content = buf.read()
        assert len(content) > 0
        assert content[:4] == b'\x89PNG'

    def test_criteria_radar(self):
        buf = criteria_radar(_make_scoring_result())
        assert isinstance(buf, io.BytesIO)
        content = buf.read()
        assert len(content) > 0
        assert content[:4] == b'\x89PNG'

    def test_criteria_breakdown(self):
        buf = criteria_breakdown_bar(_make_scoring_result())
        assert isinstance(buf, io.BytesIO)
        content = buf.read()
        assert len(content) > 0
        assert content[:4] == b'\x89PNG'

    def test_price_comparison(self):
        buf = price_comparison_bar(_make_vendors())
        assert isinstance(buf, io.BytesIO)
        content = buf.read()
        assert len(content) > 0
        assert content[:4] == b'\x89PNG'

    def test_price_no_data(self):
        vendors = [VendorProfile(id="a", name="A", vendor="A", category="Test")]
        buf = price_comparison_bar(vendors)
        assert isinstance(buf, io.BytesIO)
        content = buf.read()
        assert len(content) > 0
