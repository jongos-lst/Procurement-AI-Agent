from app.models.vendor import VendorProfile
from app.models.scoring import ScoringCriterion
from app.services.scoring_engine import calculate_scores


def _make_vendor(id: str, name: str, price: float | None = None) -> VendorProfile:
    return VendorProfile(id=id, name=name, vendor=name.split()[0], category="Test", price=price)


def _make_criteria() -> list[ScoringCriterion]:
    return [
        ScoringCriterion(name="Cost", weight=0.4, description="Price and value"),
        ScoringCriterion(name="Quality", weight=0.3, description="Build quality"),
        ScoringCriterion(name="Support", weight=0.3, description="Customer support"),
    ]


class TestScoringEngine:
    def test_basic_two_vendors(self):
        vendors = [_make_vendor("a", "Vendor A"), _make_vendor("b", "Vendor B")]
        criteria = _make_criteria()
        scores = {
            "a": {"Cost": 8.0, "Quality": 7.0, "Support": 6.0},
            "b": {"Cost": 6.0, "Quality": 9.0, "Support": 8.0},
        }
        result = calculate_scores(vendors, criteria, scores)

        assert result.winner_id == "b"
        assert len(result.vendor_scores) == 2
        assert result.vendor_scores[0].rank == 1
        assert result.vendor_scores[1].rank == 2
        # Vendor B: 6*0.4 + 9*0.3 + 8*0.3 = 2.4 + 2.7 + 2.4 = 7.5
        assert abs(result.vendor_scores[0].weighted_total - 7.5) < 0.01

    def test_single_vendor(self):
        vendors = [_make_vendor("a", "Vendor A")]
        criteria = _make_criteria()
        scores = {"a": {"Cost": 7.0, "Quality": 8.0, "Support": 6.0}}
        result = calculate_scores(vendors, criteria, scores)

        assert result.winner_id == "a"
        assert len(result.vendor_scores) == 1
        assert result.vendor_scores[0].rank == 1

    def test_equal_scores(self):
        vendors = [_make_vendor("a", "Vendor A"), _make_vendor("b", "Vendor B")]
        criteria = _make_criteria()
        scores = {
            "a": {"Cost": 7.0, "Quality": 7.0, "Support": 7.0},
            "b": {"Cost": 7.0, "Quality": 7.0, "Support": 7.0},
        }
        result = calculate_scores(vendors, criteria, scores)

        assert len(result.vendor_scores) == 2
        assert result.vendor_scores[0].weighted_total == result.vendor_scores[1].weighted_total

    def test_weight_normalization(self):
        vendors = [_make_vendor("a", "Vendor A")]
        # Weights sum to 2.0, should be normalized
        criteria = [
            ScoringCriterion(name="Cost", weight=0.8, description="Price"),
            ScoringCriterion(name="Quality", weight=0.6, description="Quality"),
            ScoringCriterion(name="Support", weight=0.6, description="Support"),
        ]
        scores = {"a": {"Cost": 10.0, "Quality": 10.0, "Support": 10.0}}
        result = calculate_scores(vendors, criteria, scores)

        # After normalization, perfect 10s should give 10.0
        assert abs(result.vendor_scores[0].weighted_total - 10.0) < 0.01

    def test_strengths_weaknesses(self):
        vendors = [_make_vendor("a", "Vendor A")]
        criteria = _make_criteria()
        scores = {"a": {"Cost": 9.0, "Quality": 3.0, "Support": 8.0}}
        result = calculate_scores(vendors, criteria, scores)

        vs = result.vendor_scores[0]
        assert "Cost" in vs.strengths or "Support" in vs.strengths
        assert "Quality" in vs.weaknesses

    def test_missing_scores_default_to_five(self):
        vendors = [_make_vendor("a", "Vendor A")]
        criteria = _make_criteria()
        scores = {"a": {"Cost": 8.0}}  # Missing Quality and Support
        result = calculate_scores(vendors, criteria, scores)

        # Cost: 8*0.4 + 5*0.3 + 5*0.3 = 3.2 + 1.5 + 1.5 = 6.2
        assert abs(result.vendor_scores[0].weighted_total - 6.2) < 0.01

    def test_price_note_in_summary(self):
        vendors = [
            _make_vendor("a", "Vendor A", price=1000),
            _make_vendor("b", "Vendor B", price=2000),
        ]
        criteria = _make_criteria()
        scores = {
            "a": {"Cost": 8.0, "Quality": 7.0, "Support": 7.0},
            "b": {"Cost": 6.0, "Quality": 8.0, "Support": 8.0},
        }
        result = calculate_scores(vendors, criteria, scores)

        assert "$1,000" in result.summary or "$2,000" in result.summary

    def test_assumptions_present(self):
        vendors = [_make_vendor("a", "Vendor A")]
        criteria = _make_criteria()
        scores = {"a": {"Cost": 7.0, "Quality": 7.0, "Support": 7.0}}
        result = calculate_scores(vendors, criteria, scores)

        assert len(result.assumptions) > 0

    def test_three_vendors_ranking(self):
        vendors = [
            _make_vendor("a", "Alpha"),
            _make_vendor("b", "Beta"),
            _make_vendor("c", "Gamma"),
        ]
        criteria = _make_criteria()
        scores = {
            "a": {"Cost": 5.0, "Quality": 5.0, "Support": 5.0},
            "b": {"Cost": 9.0, "Quality": 9.0, "Support": 9.0},
            "c": {"Cost": 7.0, "Quality": 7.0, "Support": 7.0},
        }
        result = calculate_scores(vendors, criteria, scores)

        assert result.vendor_scores[0].vendor_name == "Beta"
        assert result.vendor_scores[1].vendor_name == "Gamma"
        assert result.vendor_scores[2].vendor_name == "Alpha"
