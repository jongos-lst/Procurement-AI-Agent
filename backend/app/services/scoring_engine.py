from app.models.vendor import VendorProfile
from app.models.scoring import ScoringCriterion, VendorScore, ScoringResult


def calculate_scores(
    vendors: list[VendorProfile],
    criteria: list[ScoringCriterion],
    scores_matrix: dict[str, dict[str, float]],  # vendor_id -> {criterion_name -> score}
) -> ScoringResult:
    """Compute weighted scores, rank vendors, identify strengths/weaknesses."""
    # Normalize weights to sum to 1.0
    total_weight = sum(c.weight for c in criteria)
    if total_weight > 0 and abs(total_weight - 1.0) > 0.01:
        for c in criteria:
            c.weight = c.weight / total_weight

    vendor_scores: list[VendorScore] = []

    for vendor in vendors:
        v_scores = scores_matrix.get(vendor.id, {})
        weighted_total = 0.0

        for criterion in criteria:
            score = v_scores.get(criterion.name, 5.0)  # default 5/10
            weighted_total += score * criterion.weight

        # Identify strengths (top scores) and weaknesses (bottom scores)
        sorted_scores = sorted(v_scores.items(), key=lambda x: x[1], reverse=True)
        strengths = [name for name, s in sorted_scores[:3] if s >= 7.0]
        weaknesses = [name for name, s in sorted_scores[-3:] if s <= 4.0]

        vendor_scores.append(VendorScore(
            vendor_id=vendor.id,
            vendor_name=vendor.name,
            criterion_scores=v_scores,
            weighted_total=round(weighted_total, 2),
            rank=0,  # filled below
            strengths=strengths,
            weaknesses=weaknesses,
        ))

    # Rank by weighted_total descending
    vendor_scores.sort(key=lambda x: x.weighted_total, reverse=True)
    for i, vs in enumerate(vendor_scores):
        vs.rank = i + 1

    winner = vendor_scores[0] if vendor_scores else None

    # Price comparison note
    price_note = ""
    priced = [v for v in vendors if v.price is not None]
    if len(priced) >= 2:
        cheapest = min(priced, key=lambda v: v.price)  # type: ignore[arg-type]
        most_expensive = max(priced, key=lambda v: v.price)  # type: ignore[arg-type]
        price_note = (
            f" Price range: ${cheapest.price:,.0f} ({cheapest.name}) "
            f"to ${most_expensive.price:,.0f} ({most_expensive.name})."
        )

    summary = ""
    if winner:
        summary = (
            f"{winner.vendor_name} ranks #1 with a weighted score of "
            f"{winner.weighted_total:.2f}/10.{price_note}"
        )

    assumptions = [
        "Scores are on a 1-10 scale where 10 is best",
        "Criteria weights are normalized to sum to 1.0",
        "Scores are estimated by AI based on gathered intelligence",
        "Manual score overrides are recommended for critical decisions",
    ]

    return ScoringResult(
        criteria=criteria,
        vendor_scores=vendor_scores,
        winner_id=winner.vendor_id if winner else "",
        winner_name=winner.vendor_name if winner else "",
        summary=summary,
        assumptions=assumptions,
    )
