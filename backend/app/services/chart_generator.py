import io
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from app.models.scoring import ScoringResult

# Neutral color palette
COLORS = ["#2563EB", "#059669", "#D97706", "#7C3AED", "#DC2626", "#0891B2", "#4F46E5"]


def overall_comparison_bar(result: ScoringResult) -> io.BytesIO:
    """Total weighted scores per vendor — horizontal bar chart."""
    names = [vs.vendor_name for vs in result.vendor_scores]
    scores = [vs.weighted_total for vs in result.vendor_scores]
    colors = COLORS[:len(names)]

    fig, ax = plt.subplots(figsize=(8, max(3, len(names) * 0.8)))
    bars = ax.barh(names, scores, color=colors, height=0.5)
    ax.set_xlabel("Weighted Score (out of 10)")
    ax.set_title("Overall Vendor Comparison")
    ax.set_xlim(0, 10)
    ax.invert_yaxis()

    for bar, score in zip(bars, scores):
        ax.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height() / 2,
                f"{score:.1f}", va="center", fontsize=10, fontweight="bold")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def criteria_radar(result: ScoringResult) -> io.BytesIO:
    """Spider/radar chart of scores per criterion per vendor."""
    criteria_names = [c.name for c in result.criteria]
    n = len(criteria_names)
    if n < 3:
        return overall_comparison_bar(result)

    angles = np.linspace(0, 2 * math.pi, n, endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))

    for i, vs in enumerate(result.vendor_scores):
        values = [vs.criterion_scores.get(c, 5.0) for c in criteria_names]
        values += values[:1]
        color = COLORS[i % len(COLORS)]
        ax.plot(angles, values, "o-", linewidth=2, label=vs.vendor_name, color=color)
        ax.fill(angles, values, alpha=0.1, color=color)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(criteria_names, fontsize=9)
    ax.set_ylim(0, 10)
    ax.set_title("Criteria Comparison", pad=20, fontsize=14)
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1))

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def criteria_breakdown_bar(result: ScoringResult) -> io.BytesIO:
    """Grouped bar per criterion per vendor."""
    criteria_names = [c.name for c in result.criteria]
    n_vendors = len(result.vendor_scores)
    x = np.arange(len(criteria_names))
    width = 0.8 / max(n_vendors, 1)

    fig, ax = plt.subplots(figsize=(max(8, len(criteria_names) * 1.5), 5))

    for i, vs in enumerate(result.vendor_scores):
        scores = [vs.criterion_scores.get(c, 5.0) for c in criteria_names]
        offset = (i - n_vendors / 2 + 0.5) * width
        ax.bar(x + offset, scores, width, label=vs.vendor_name,
               color=COLORS[i % len(COLORS)])

    ax.set_xticks(x)
    ax.set_xticklabels(criteria_names, rotation=30, ha="right")
    ax.set_ylabel("Score (1-10)")
    ax.set_title("Score Breakdown by Criterion")
    ax.set_ylim(0, 10)
    ax.legend()

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def price_comparison_bar(vendors: list) -> io.BytesIO:
    """Price bar chart for vendors with known prices."""
    priced = [(v.name, v.price) for v in vendors if v.price is not None]
    if not priced:
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.text(0.5, 0.5, "No price data available", ha="center", va="center", fontsize=14)
        ax.axis("off")
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        plt.close(fig)
        buf.seek(0)
        return buf

    names, prices = zip(*priced)
    colors = COLORS[:len(names)]

    fig, ax = plt.subplots(figsize=(8, max(3, len(names) * 0.8)))
    bars = ax.barh(list(names), list(prices), color=colors, height=0.5)
    ax.set_xlabel("Price ($)")
    ax.set_title("Price Comparison")
    ax.invert_yaxis()

    for bar, price in zip(bars, prices):
        ax.text(bar.get_width() + max(prices) * 0.02, bar.get_y() + bar.get_height() / 2,
                f"${price:,.0f}", va="center", fontsize=10)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf
