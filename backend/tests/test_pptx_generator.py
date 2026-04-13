import io
from app.models.report import ComparisonReport
from app.models.comparison import ComparisonContext
from app.models.vendor import VendorProfile
from app.models.scoring import ScoringResult, ScoringCriterion, VendorScore
from app.services.pptx_generator import generate_comparison_pptx


def _make_report() -> ComparisonReport:
    context = ComparisonContext(
        comparison_title="Test Comparison",
        category="Laptops",
        use_case="Field service",
        priorities=["durability", "cost"],
    )
    vendors = [
        VendorProfile(
            id="a", name="Vendor A", vendor="A Corp", category="Laptop",
            price=1500, specs={"CPU": "i7", "RAM": "16GB"},
            pros=["Durable", "Good battery"], cons=["Heavy"],
        ),
        VendorProfile(
            id="b", name="Vendor B", vendor="B Corp", category="Laptop",
            price=1200, specs={"CPU": "i5", "RAM": "8GB"},
            pros=["Lightweight", "Cheap"], cons=["Fragile"],
        ),
    ]
    scoring = ScoringResult(
        criteria=[
            ScoringCriterion(name="Cost", weight=0.5, description="Price"),
            ScoringCriterion(name="Quality", weight=0.5, description="Build"),
        ],
        vendor_scores=[
            VendorScore(
                vendor_id="a", vendor_name="Vendor A",
                criterion_scores={"Cost": 7.0, "Quality": 9.0},
                weighted_total=8.0, rank=1,
                strengths=["Quality"], weaknesses=[],
            ),
            VendorScore(
                vendor_id="b", vendor_name="Vendor B",
                criterion_scores={"Cost": 9.0, "Quality": 5.0},
                weighted_total=7.0, rank=2,
                strengths=["Cost"], weaknesses=["Quality"],
            ),
        ],
        winner_id="a",
        winner_name="Vendor A",
        summary="Vendor A wins with score 8.0/10",
        assumptions=["Scores estimated by AI"],
    )
    return ComparisonReport(
        id="test-123",
        context=context,
        vendors=vendors,
        scoring_result=scoring,
        status="approved",
    )


class TestPptxGenerator:
    def test_generates_valid_buffer(self):
        report = _make_report()
        buf = generate_comparison_pptx(report)

        assert isinstance(buf, io.BytesIO)
        assert buf.tell() == 0
        content = buf.read()
        assert len(content) > 0

    def test_has_correct_slide_count(self):
        from pptx import Presentation

        report = _make_report()
        buf = generate_comparison_pptx(report)

        prs = Presentation(buf)
        # Title + Exec Summary + Criteria + 2 Vendor profiles + Scoring Matrix + Recommendation + Appendix = 8
        assert len(prs.slides) == 8

    def test_minimal_report(self):
        report = ComparisonReport(id="min", status="draft")
        buf = generate_comparison_pptx(report)

        assert isinstance(buf, io.BytesIO)
        content = buf.read()
        assert len(content) > 0

    def test_single_vendor(self):
        from pptx import Presentation

        report = _make_report()
        report.vendors = report.vendors[:1]
        buf = generate_comparison_pptx(report)

        prs = Presentation(buf)
        # Title + Exec Summary + Criteria + 1 Vendor + Scoring Matrix + Recommendation + Appendix = 7
        assert len(prs.slides) == 7
