import io
import math
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

from app.models.report import ComparisonReport
from app.services.chart_generator import (
    overall_comparison_bar,
    criteria_radar,
    criteria_breakdown_bar,
    price_comparison_bar,
    weight_distribution_pie,
    value_for_money_scatter,
    gap_analysis_bar,
)

# ── Color palette ───────────────────────────────────────────────────
SLATE_900 = RGBColor(0x0F, 0x17, 0x2A)
SLATE_800 = RGBColor(0x1E, 0x29, 0x3B)
SLATE_700 = RGBColor(0x33, 0x41, 0x55)
SLATE_600 = RGBColor(0x47, 0x55, 0x69)
SLATE_400 = RGBColor(0x94, 0xA3, 0xB8)
SLATE_200 = RGBColor(0xE2, 0xE8, 0xF0)
SLATE_100 = RGBColor(0xF1, 0xF5, 0xF9)
SLATE_50 = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

BLUE_700 = RGBColor(0x1D, 0x4E, 0xD8)
BLUE_600 = RGBColor(0x25, 0x63, 0xEB)
BLUE_500 = RGBColor(0x3B, 0x82, 0xF6)
BLUE_100 = RGBColor(0xDB, 0xEA, 0xFE)
BLUE_50 = RGBColor(0xEF, 0xF6, 0xFF)

EMERALD_600 = RGBColor(0x05, 0x96, 0x69)
EMERALD_100 = RGBColor(0xD1, 0xFA, 0xE5)

AMBER_600 = RGBColor(0xD9, 0x77, 0x06)
AMBER_100 = RGBColor(0xFE, 0xF3, 0xC7)

RED_600 = RGBColor(0xDC, 0x26, 0x26)
RED_100 = RGBColor(0xFE, 0xE2, 0xE2)

TEAL_600 = RGBColor(0x0D, 0x94, 0x88)

# ── Typography scale (8-point modular scale) ────────────────────────
# Display:  Pt(36)  — title slide only
# H1:       Pt(22)  — section headers
# H2:       Pt(16)  — card titles, prominent labels
# H3:       Pt(13)  — sub-headers, TOC titles
# Body:     Pt(11)  — primary body text
# Caption:  Pt(9)   — descriptions, secondary info
# Micro:    Pt(8)   — slide numbers, fine print

# ── Layout grid (16:9 widescreen = 13.333" × 7.5") ─────────────────
SLIDE_W = Emu(12192000)   # 13.333"
SLIDE_H = Emu(6858000)    # 7.5"
SL_W = 13.333             # slide width in inches (for calculations)
SL_H = 7.5                # slide height in inches
SAFE_BOTTOM = Inches(6.75)  # max Y for content bottom (above footer at 6.95)
MARGIN = Inches(0.75)
CONTENT_W = Inches(SL_W - 1.5)  # 11.833"
HEADER_Y = Inches(0.35)
CONTENT_Y = Inches(1.3)
FOOTER_Y = Inches(6.95)
HALF_W = Inches((SL_W - 1.5 - 0.4) / 2)  # ~5.717"
HALF_GAP = Inches(0.4)
RIGHT_X = MARGIN + HALF_W + HALF_GAP  # left edge of right column


# ── Helper utilities ────────────────────────────────────────────────

def _set_cell_text(cell, text: str, font_size: int = 11, bold: bool = False,
                   color: RGBColor = SLATE_700, alignment=PP_ALIGN.LEFT):
    cell.text = text
    for p in cell.text_frame.paragraphs:
        p.font.size = Pt(font_size)
        p.font.bold = bold
        p.font.color.rgb = color
        p.alignment = alignment
    cell.text_frame.word_wrap = True


def _set_cell_fill(cell, color: RGBColor):
    cell.fill.solid()
    cell.fill.fore_color.rgb = color


def _add_accent_bar(slide, left, top, width, height, color=BLUE_600):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def _add_rounded_card(slide, left, top, width, height, fill=WHITE, border_color=SLATE_200):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = border_color
    shape.line.width = Pt(0.75)
    shape.adjustments[0] = 0.04
    return shape


def _add_circle_badge(slide, left, top, size, fill_color, text,
                      font_size=13, text_color=WHITE):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, left, top, size, size)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.fill.background()
    tf = shape.text_frame
    tf.word_wrap = False
    tf.margin_top = Emu(0)
    tf.margin_bottom = Emu(0)
    p = tf.paragraphs[0]
    p.text = str(text)
    p.font.size = Pt(font_size)
    p.font.bold = True
    p.font.color.rgb = text_color
    p.alignment = PP_ALIGN.CENTER
    p.space_before = Pt(0)
    p.space_after = Pt(0)
    return shape


def _add_slide_number(slide, number: int, total: int):
    box = slide.shapes.add_textbox(
        Inches(SL_W - 1.5), Inches(7.05), Inches(1), Inches(0.25))
    tf = box.text_frame
    p = tf.paragraphs[0]
    p.text = f"{number} / {total}"
    p.font.size = Pt(8)
    p.font.color.rgb = SLATE_400
    p.alignment = PP_ALIGN.RIGHT


def _add_footer_line(slide):
    _add_accent_bar(slide, MARGIN, FOOTER_Y, CONTENT_W, Pt(1), SLATE_200)


def _add_section_header(slide, title: str, subtitle: str = ""):
    _add_accent_bar(slide, MARGIN, HEADER_Y + Inches(0.05),
                    Inches(0.06), Inches(0.45), BLUE_600)

    title_box = slide.shapes.add_textbox(
        MARGIN + Inches(0.2), HEADER_Y, CONTENT_W - Inches(0.2), Inches(0.5))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = SLATE_900

    if subtitle:
        sub_box = slide.shapes.add_textbox(
            MARGIN + Inches(0.2), HEADER_Y + Inches(0.5),
            CONTENT_W - Inches(0.2), Inches(0.35))
        tf2 = sub_box.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = subtitle
        p2.font.size = Pt(9)
        p2.font.color.rgb = SLATE_400


def _add_chart_image(slide, buf: io.BytesIO, left, top, width, height):
    buf.seek(0)
    slide.shapes.add_picture(buf, left, top, width, height)


def _score_color(score: float) -> RGBColor:
    if score >= 8.0:
        return EMERALD_600
    elif score >= 6.0:
        return BLUE_600
    elif score >= 4.0:
        return AMBER_600
    return RED_600


def _score_bg_color(score: float) -> RGBColor:
    if score >= 8.0:
        return EMERALD_100
    elif score >= 6.0:
        return BLUE_100
    elif score >= 4.0:
        return AMBER_100
    return RED_100


def _truncate(text: str, max_len: int = 80) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len - 1] + "\u2026"


# ── Slide builders ──────────────────────────────────────────────────

def _add_title_slide(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = SLATE_900

    # Top-right decorative bar
    _add_accent_bar(slide, Inches(SL_W - 4), Inches(0), Inches(4), Inches(0.08), BLUE_600)

    # Left accent line
    _add_accent_bar(slide, Inches(1.2), Inches(2.4), Inches(0.06), Inches(1.8), BLUE_500)

    # Title
    title_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(2.4), Inches(SL_W - 3), Inches(1.0))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = (report.context.comparison_title
              if report.context and report.context.comparison_title
              else "Vendor Comparison Report")
    p.font.size = Pt(36)
    p.font.color.rgb = WHITE
    p.font.bold = True

    # Subtitle
    sub_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(3.5), Inches(SL_W - 3), Inches(0.4))
    tf2 = sub_box.text_frame
    tf2.word_wrap = True
    p2 = tf2.paragraphs[0]
    category = report.context.category if report.context and report.context.category else "General"
    vendor_count = len(report.vendors)
    p2.text = f"{category}  \u2022  {vendor_count} Vendors Compared"
    p2.font.size = Pt(16)
    p2.font.color.rgb = SLATE_400

    # Date
    date_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(4.1), Inches(SL_W - 3), Inches(0.35))
    tf3 = date_box.text_frame
    p3 = tf3.paragraphs[0]
    p3.text = datetime.now().strftime("%B %d, %Y")
    p3.font.size = Pt(11)
    p3.font.color.rgb = SLATE_600

    # Bottom bar
    _add_accent_bar(slide, Inches(0), Inches(7.15), Inches(SL_W), Inches(0.06), BLUE_600)

    # Branding
    brand_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(6.3), Inches(SL_W - 3), Inches(0.35))
    tf4 = brand_box.text_frame
    p4 = tf4.paragraphs[0]
    p4.text = "Generated by Procurement AI Agent"
    p4.font.size = Pt(9)
    p4.font.color.rgb = SLATE_700


def _add_table_of_contents(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Agenda")

    sections = [
        ("Executive Summary", "Key findings and recommendation at a glance"),
        ("Evaluation Criteria", "Scoring methodology and weighted criteria"),
        ("Vendor Profiles", "Detailed analysis of each vendor"),
        ("Scoring Matrix", "Side-by-side score comparison"),
        ("Score Analysis", "Criterion-level reasoning and justifications"),
        ("Overall Comparison", "Weighted scores and radar analysis"),
        ("Score Breakdown", "Criterion-level performance comparison"),
        ("Price & Value Analysis", "Cost comparison and value positioning"),
        ("Gap Analysis", "Performance gaps and criteria weights"),
        ("Recommendation", "Final recommendation with rationale"),
    ]

    y_start = CONTENT_Y + Inches(0.1)
    row_h = Inches(0.53)

    for i, (title, desc) in enumerate(sections):
        y = y_start + row_h * i

        # Number badge
        _add_circle_badge(slide, MARGIN, y + Inches(0.04), Inches(0.36),
                          BLUE_600, str(i + 1), font_size=11, text_color=WHITE)

        # Title
        title_box = slide.shapes.add_textbox(
            MARGIN + Inches(0.5), y, CONTENT_W - Inches(0.5), Inches(0.28))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = SLATE_900

        # Description
        desc_box = slide.shapes.add_textbox(
            MARGIN + Inches(0.5), y + Inches(0.28), CONTENT_W - Inches(0.5), Inches(0.22))
        tf2 = desc_box.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = desc
        p2.font.size = Pt(9)
        p2.font.color.rgb = SLATE_400

        # Separator
        if i < len(sections) - 1:
            _add_accent_bar(slide, MARGIN + Inches(0.5), y + Inches(0.5),
                            CONTENT_W - Inches(0.5), Pt(0.5), SLATE_200)

    _add_footer_line(slide)


def _add_executive_summary(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Executive Summary", "Key findings from the vendor comparison")

    if not report.scoring_result:
        box = slide.shapes.add_textbox(MARGIN, CONTENT_Y, CONTENT_W, Inches(1))
        tf = box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = "Scoring data not yet available."
        p.font.size = Pt(13)
        p.font.color.rgb = SLATE_600
        _add_footer_line(slide)
        return

    sr = report.scoring_result

    # Winner callout card
    _add_rounded_card(slide, MARGIN, CONTENT_Y, CONTENT_W, Inches(1.4),
                      fill=BLUE_50, border_color=BLUE_500)

    # Star badge
    _add_circle_badge(slide, MARGIN + Inches(0.15), CONTENT_Y + Inches(0.2),
                      Inches(0.6), BLUE_600, "\u2605", font_size=16, text_color=WHITE)

    # Winner name
    winner_box = slide.shapes.add_textbox(
        MARGIN + Inches(0.95), CONTENT_Y + Inches(0.15), Inches(7), Inches(0.4))
    tf = winner_box.text_frame
    p = tf.paragraphs[0]
    p.text = f"Recommended: {sr.winner_name}"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = BLUE_700

    # Winner score
    winner = next((vs for vs in sr.vendor_scores if vs.rank == 1), None)
    if winner:
        score_box = slide.shapes.add_textbox(
            MARGIN + CONTENT_W - Inches(1.8), CONTENT_Y + Inches(0.12),
            Inches(1.6), Inches(0.4))
        tf2 = score_box.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = f"{winner.weighted_total:.1f} / 10"
        p2.font.size = Pt(22)
        p2.font.bold = True
        p2.font.color.rgb = _score_color(winner.weighted_total)
        p2.alignment = PP_ALIGN.RIGHT

    # Summary
    summary_box = slide.shapes.add_textbox(
        MARGIN + Inches(0.95), CONTENT_Y + Inches(0.6),
        CONTENT_W - Inches(1.1), Inches(0.65))
    tf3 = summary_box.text_frame
    tf3.word_wrap = True
    p3 = tf3.paragraphs[0]
    p3.text = sr.summary
    p3.font.size = Pt(10)
    p3.font.color.rgb = SLATE_600

    # Vendor ranking cards
    card_y = CONTENT_Y + Inches(1.7)
    num_vendors = len(sr.vendor_scores)
    gap = Inches(0.25)
    card_width = min(Inches(3.6),
                     (CONTENT_W - gap * max(num_vendors - 1, 0)) // max(num_vendors, 1))
    total_width = num_vendors * card_width + (num_vendors - 1) * gap
    start_x = MARGIN + (CONTENT_W - total_width) // 2

    for i, vs in enumerate(sorted(sr.vendor_scores, key=lambda v: v.rank)):
        x = start_x + i * (card_width + gap)
        is_winner = vs.rank == 1
        card_fill = BLUE_50 if is_winner else WHITE
        card_border = BLUE_500 if is_winner else SLATE_200

        _add_rounded_card(slide, x, card_y, card_width, Inches(3.6),
                          fill=card_fill, border_color=card_border)

        # Rank badge
        rank_color = BLUE_600 if vs.rank == 1 else (SLATE_700 if vs.rank == 2 else SLATE_400)
        _add_circle_badge(slide, x + Inches(0.12), card_y + Inches(0.12), Inches(0.36),
                          rank_color, f"#{vs.rank}", font_size=11, text_color=WHITE)

        # Vendor name
        name_box = slide.shapes.add_textbox(
            x + Inches(0.12), card_y + Inches(0.6),
            card_width - Inches(0.24), Inches(0.4))
        tf = name_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = vs.vendor_name
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = SLATE_900

        # Score
        score_box = slide.shapes.add_textbox(
            x + Inches(0.12), card_y + Inches(1.0),
            card_width - Inches(0.24), Inches(0.35))
        tf2 = score_box.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = f"{vs.weighted_total:.1f} / 10"
        p2.font.size = Pt(16)
        p2.font.bold = True
        p2.font.color.rgb = _score_color(vs.weighted_total)

        # Strengths
        str_label = slide.shapes.add_textbox(
            x + Inches(0.12), card_y + Inches(1.45),
            card_width - Inches(0.24), Inches(0.2))
        tf_sl = str_label.text_frame
        p_sl = tf_sl.paragraphs[0]
        p_sl.text = "Strengths"
        p_sl.font.size = Pt(8)
        p_sl.font.bold = True
        p_sl.font.color.rgb = EMERALD_600

        str_box = slide.shapes.add_textbox(
            x + Inches(0.12), card_y + Inches(1.65),
            card_width - Inches(0.24), Inches(0.8))
        tf3 = str_box.text_frame
        tf3.word_wrap = True
        for si, s in enumerate(vs.strengths[:3]):
            p3 = tf3.paragraphs[0] if si == 0 else tf3.add_paragraph()
            p3.text = f"\u2713 {_truncate(s, 35)}"
            p3.font.size = Pt(8)
            p3.font.color.rgb = EMERALD_600
            p3.space_before = Pt(1)

        # Weaknesses
        weak_label = slide.shapes.add_textbox(
            x + Inches(0.12), card_y + Inches(2.5),
            card_width - Inches(0.24), Inches(0.2))
        tf_wl = weak_label.text_frame
        p_wl = tf_wl.paragraphs[0]
        p_wl.text = "Risks"
        p_wl.font.size = Pt(8)
        p_wl.font.bold = True
        p_wl.font.color.rgb = RED_600

        weak_box = slide.shapes.add_textbox(
            x + Inches(0.12), card_y + Inches(2.7),
            card_width - Inches(0.24), Inches(0.7))
        tf4 = weak_box.text_frame
        tf4.word_wrap = True
        for wi, w in enumerate(vs.weaknesses[:2]):
            p4 = tf4.paragraphs[0] if wi == 0 else tf4.add_paragraph()
            p4.text = f"\u2717 {_truncate(w, 35)}"
            p4.font.size = Pt(8)
            p4.font.color.rgb = RED_600
            p4.space_before = Pt(1)

    # Key assumptions note at bottom
    if sr.assumptions:
        note_box = slide.shapes.add_textbox(MARGIN, FOOTER_Y - Inches(0.3),
                                             CONTENT_W, Inches(0.25))
        tf_note = note_box.text_frame
        tf_note.word_wrap = True
        p_note = tf_note.paragraphs[0]
        p_note.text = (f"Note: {sr.assumptions[0]}" if len(sr.assumptions) == 1 else
                       f"Notes: {'; '.join(sr.assumptions[:3])}")
        p_note.font.size = Pt(7)
        p_note.font.color.rgb = SLATE_400
        p_note.font.italic = True

    _add_footer_line(slide)


def _add_criteria_slide(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Evaluation Criteria", "Weighted scoring methodology")

    if not report.scoring_result:
        _add_footer_line(slide)
        return

    criteria = report.scoring_result.criteria
    y_start = CONTENT_Y + Inches(0.15)
    bar_max_width = Inches(4.5)

    for i, c in enumerate(criteria):
        y = y_start + Inches(i * 0.9)

        # Name
        name_box = slide.shapes.add_textbox(MARGIN, y, Inches(3.2), Inches(0.3))
        tf = name_box.text_frame
        p = tf.paragraphs[0]
        p.text = c.name
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = SLATE_900

        # Weight
        pct_box = slide.shapes.add_textbox(Inches(4.0), y, Inches(0.8), Inches(0.3))
        tf2 = pct_box.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = f"{c.weight:.0%}"
        p2.font.size = Pt(13)
        p2.font.bold = True
        p2.font.color.rgb = BLUE_600
        p2.alignment = PP_ALIGN.RIGHT

        # Bar background
        bar_x = Inches(5.1)
        bar_y = y + Inches(0.06)
        bar_h = Inches(0.2)
        bg = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                     bar_x, bar_y, bar_max_width, bar_h)
        bg.fill.solid()
        bg.fill.fore_color.rgb = SLATE_100
        bg.line.fill.background()
        bg.adjustments[0] = 0.5

        # Bar fill
        fill_w = max(int(bar_max_width * c.weight), Emu(50000))
        fill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                       bar_x, bar_y, fill_w, bar_h)
        fill.fill.solid()
        fill.fill.fore_color.rgb = BLUE_600
        fill.line.fill.background()
        fill.adjustments[0] = 0.5

        # Description
        desc_box = slide.shapes.add_textbox(MARGIN, y + Inches(0.33), CONTENT_W, Inches(0.3))
        tf3 = desc_box.text_frame
        tf3.word_wrap = True
        p3 = tf3.paragraphs[0]
        p3.text = _truncate(c.description, 140)
        p3.font.size = Pt(9)
        p3.font.color.rgb = SLATE_400

    _add_footer_line(slide)


def _add_vendor_profile_slide(prs: Presentation, vendor, rank: int = 0,
                               score: float = 0, criterion_scores: dict = None,
                               justifications: dict = None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, vendor.name, vendor.vendor)

    # Rank badge (top right)
    if rank:
        rank_colors = {1: BLUE_600, 2: SLATE_700, 3: SLATE_400}
        badge_color = rank_colors.get(rank, SLATE_400)
        _add_circle_badge(slide, Inches(SL_W - 1.25), HEADER_Y + Inches(0.05), Inches(0.5),
                          badge_color, f"#{rank}", font_size=13, text_color=WHITE)

    if score > 0:
        score_box = slide.shapes.add_textbox(
            Inches(SL_W - 2.8), HEADER_Y, Inches(1.3), Inches(0.45))
        tf = score_box.text_frame
        p = tf.paragraphs[0]
        p.text = f"{score:.1f}/10"
        p.font.size = Pt(16)
        p.font.bold = True
        p.font.color.rgb = _score_color(score)
        p.alignment = PP_ALIGN.RIGHT

    # Left: Key Info card
    _add_rounded_card(slide, MARGIN, CONTENT_Y, HALF_W, Inches(2.5))

    info_title = slide.shapes.add_textbox(
        MARGIN + Inches(0.15), CONTENT_Y + Inches(0.1), HALF_W - Inches(0.3), Inches(0.3))
    tf = info_title.text_frame
    p = tf.paragraphs[0]
    p.text = "Key Information"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = SLATE_900

    info_box = slide.shapes.add_textbox(
        MARGIN + Inches(0.15), CONTENT_Y + Inches(0.45),
        HALF_W - Inches(0.3), Inches(1.9))
    tf2 = info_box.text_frame
    tf2.word_wrap = True

    first = True
    if vendor.price:
        p2 = tf2.paragraphs[0]
        p2.text = f"Price: ${vendor.price:,.0f}"
        p2.font.size = Pt(11)
        p2.font.bold = True
        p2.font.color.rgb = SLATE_800
        first = False

    if vendor.review_summary:
        p_r = tf2.add_paragraph() if not first else tf2.paragraphs[0]
        p_r.text = f"Reviews: {vendor.review_summary}"
        p_r.font.size = Pt(9)
        p_r.font.color.rgb = SLATE_600
        p_r.space_before = Pt(4)
        first = False

    for key, val in list(vendor.specs.items())[:6]:
        p_s = tf2.add_paragraph() if not first else tf2.paragraphs[0]
        p_s.text = f"{key}: {_truncate(str(val), 55)}"
        p_s.font.size = Pt(9)
        p_s.font.color.rgb = SLATE_600
        p_s.space_before = Pt(3)
        first = False

    # Right: Strengths card
    right_w = CONTENT_W - HALF_W - HALF_GAP

    _add_rounded_card(slide, RIGHT_X, CONTENT_Y, right_w, Inches(1.15),
                      fill=EMERALD_100, border_color=EMERALD_600)

    str_title = slide.shapes.add_textbox(
        RIGHT_X + Inches(0.15), CONTENT_Y + Inches(0.08), right_w - Inches(0.3), Inches(0.25))
    tf = str_title.text_frame
    p = tf.paragraphs[0]
    p.text = "\u2713  Strengths"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = EMERALD_600

    str_box = slide.shapes.add_textbox(
        RIGHT_X + Inches(0.15), CONTENT_Y + Inches(0.38), right_w - Inches(0.3), Inches(0.7))
    tf2 = str_box.text_frame
    tf2.word_wrap = True
    for i, pro in enumerate(vendor.pros[:4]):
        p2 = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
        p2.text = f"\u2022 {_truncate(pro, 60)}"
        p2.font.size = Pt(9)
        p2.font.color.rgb = SLATE_700
        p2.space_before = Pt(1)

    # Right: Weaknesses card
    weak_y = CONTENT_Y + Inches(1.25)
    _add_rounded_card(slide, RIGHT_X, weak_y, right_w, Inches(1.15),
                      fill=RED_100, border_color=RED_600)

    weak_title = slide.shapes.add_textbox(
        RIGHT_X + Inches(0.15), weak_y + Inches(0.08), right_w - Inches(0.3), Inches(0.25))
    tf = weak_title.text_frame
    p = tf.paragraphs[0]
    p.text = "\u2717  Weaknesses"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = RED_600

    weak_box = slide.shapes.add_textbox(
        RIGHT_X + Inches(0.15), weak_y + Inches(0.38), right_w - Inches(0.3), Inches(0.7))
    tf3 = weak_box.text_frame
    tf3.word_wrap = True
    for i, con in enumerate(vendor.cons[:4]):
        p3 = tf3.paragraphs[0] if i == 0 else tf3.add_paragraph()
        p3.text = f"\u2022 {_truncate(con, 60)}"
        p3.font.size = Pt(9)
        p3.font.color.rgb = SLATE_700
        p3.space_before = Pt(1)

    # Bottom: score breakdown with justifications
    if criterion_scores:
        breakdown_y = Inches(4.0)
        _add_accent_bar(slide, MARGIN, breakdown_y, CONTENT_W, Pt(0.5), SLATE_200)

        score_title = slide.shapes.add_textbox(MARGIN, breakdown_y + Inches(0.1),
                                                CONTENT_W, Inches(0.3))
        tf = score_title.text_frame
        p = tf.paragraphs[0]
        p.text = "Score Breakdown & Analysis"
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = SLATE_900

        items = list(criterion_scores.items())
        col_w = HALF_W + Inches(0.1)
        for idx, (crit_name, crit_score) in enumerate(items[:8]):
            col = idx % 2
            row = idx // 2
            x = MARGIN + col * (col_w + Inches(0.2))
            y = breakdown_y + Inches(0.5) + row * Inches(0.65)

            dot_color = _score_color(crit_score)
            _add_circle_badge(slide, x, y + Inches(0.02), Inches(0.32),
                              dot_color, f"{crit_score:.0f}", font_size=9, text_color=WHITE)

            item_box = slide.shapes.add_textbox(
                x + Inches(0.4), y, col_w - Inches(0.5), Inches(0.6))
            tf = item_box.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = f"{crit_name}  ({crit_score:.1f}/10)"
            p.font.size = Pt(9)
            p.font.bold = True
            p.font.color.rgb = SLATE_800

            if justifications and crit_name in justifications:
                p2 = tf.add_paragraph()
                p2.text = justifications[crit_name]
                p2.font.size = Pt(8)
                p2.font.color.rgb = SLATE_600
                p2.space_before = Pt(1)
            else:
                if crit_score >= 8.0:
                    note = "Strong performance in this area"
                elif crit_score >= 6.0:
                    note = "Acceptable but room for improvement"
                elif crit_score >= 4.0:
                    note = "Below expectations \u2014 potential risk"
                else:
                    note = "Significant concern \u2014 requires attention"
                p2 = tf.add_paragraph()
                p2.text = note
                p2.font.size = Pt(8)
                p2.font.color.rgb = SLATE_400
                p2.font.italic = True
                p2.space_before = Pt(1)

    _add_footer_line(slide)


def _add_vendor_profiles(prs: Presentation, report: ComparisonReport):
    score_map = {}
    justification_map = {}
    rank_map = {}
    if report.scoring_result:
        for vs in report.scoring_result.vendor_scores:
            score_map[vs.vendor_id] = vs.weighted_total
            rank_map[vs.vendor_id] = vs.rank
            justification_map[vs.vendor_id] = vs.criterion_justifications

    for vendor in report.vendors:
        _add_vendor_profile_slide(
            prs, vendor,
            rank=rank_map.get(vendor.id, 0),
            score=score_map.get(vendor.id, 0),
            criterion_scores=report.scoring_result.vendor_scores[
                next((i for i, vs in enumerate(report.scoring_result.vendor_scores)
                      if vs.vendor_id == vendor.id), 0)
            ].criterion_scores if report.scoring_result else None,
            justifications=justification_map.get(vendor.id),
        )


def _add_scoring_matrix(prs: Presentation, report: ComparisonReport):
    if not report.scoring_result:
        return

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sr = report.scoring_result
    _add_section_header(slide, "Scoring Matrix", "Color-coded performance comparison")

    cols = len(sr.vendor_scores) + 2
    rows = len(sr.criteria) + 2

    name_col_w = Inches(2.2)
    weight_col_w = Inches(0.8)
    remaining = CONTENT_W - name_col_w - weight_col_w
    vendor_col_w = remaining // max(len(sr.vendor_scores), 1)

    table_shape = slide.shapes.add_table(
        rows, cols, MARGIN, CONTENT_Y,
        CONTENT_W, Inches(min(0.42 * rows, 5.0))
    )
    table = table_shape.table
    table.columns[0].width = name_col_w
    table.columns[1].width = weight_col_w
    for i in range(2, cols):
        table.columns[i].width = vendor_col_w

    # Header
    _set_cell_text(table.cell(0, 0), "Criterion", 9, True, WHITE, PP_ALIGN.LEFT)
    _set_cell_fill(table.cell(0, 0), SLATE_800)
    _set_cell_text(table.cell(0, 1), "Weight", 9, True, WHITE, PP_ALIGN.CENTER)
    _set_cell_fill(table.cell(0, 1), SLATE_800)
    for i, vs in enumerate(sr.vendor_scores):
        cell = table.cell(0, i + 2)
        _set_cell_text(cell, vs.vendor_name, 9, True, WHITE, PP_ALIGN.CENTER)
        _set_cell_fill(cell, BLUE_600 if vs.rank == 1 else SLATE_800)

    # Data rows
    for row_idx, c in enumerate(sr.criteria, 1):
        _set_cell_text(table.cell(row_idx, 0), c.name, 9, False, SLATE_900)
        _set_cell_text(table.cell(row_idx, 1), f"{c.weight:.0%}", 9, False, SLATE_600, PP_ALIGN.CENTER)
        if row_idx % 2 == 0:
            _set_cell_fill(table.cell(row_idx, 0), SLATE_50)
            _set_cell_fill(table.cell(row_idx, 1), SLATE_50)

        for v_idx, vs in enumerate(sr.vendor_scores):
            cell = table.cell(row_idx, v_idx + 2)
            score = vs.criterion_scores.get(c.name, 0)
            _set_cell_text(cell, f"{score:.1f}", 11, True,
                           _score_color(score), PP_ALIGN.CENTER)
            _set_cell_fill(cell, _score_bg_color(score))

    # Total row
    total_row = len(sr.criteria) + 1
    _set_cell_text(table.cell(total_row, 0), "WEIGHTED TOTAL", 9, True, WHITE)
    _set_cell_fill(table.cell(total_row, 0), SLATE_800)
    _set_cell_text(table.cell(total_row, 1), "", 9, False, WHITE)
    _set_cell_fill(table.cell(total_row, 1), SLATE_800)
    for v_idx, vs in enumerate(sr.vendor_scores):
        cell = table.cell(total_row, v_idx + 2)
        _set_cell_text(cell, f"{vs.weighted_total:.2f}", 13, True,
                       _score_color(vs.weighted_total), PP_ALIGN.CENTER)
        _set_cell_fill(cell, SLATE_900)

    _add_footer_line(slide)


def _add_score_analysis(prs: Presentation, report: ComparisonReport):
    """Narrative analysis slide -- criterion-by-criterion breakdown with reasons."""
    if not report.scoring_result:
        return

    sr = report.scoring_result
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Score Analysis",
                        "Criterion-level reasoning and comparative insights")

    y = CONTENT_Y + Inches(0.1)

    def _new_analysis_slide(prs, is_cont=False):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        title = "Score Analysis (cont.)" if is_cont else "Score Analysis"
        _add_section_header(s, title,
                            "Criterion-level reasoning and comparative insights")
        return s, CONTENT_Y + Inches(0.1)

    for ci, criterion in enumerate(sr.criteria):
        # Each criterion header needs ~0.35" + vendors need ~0.55" each
        needed = Inches(0.35 + len(sr.vendor_scores) * 0.55)
        if y + needed > SAFE_BOTTOM:
            _add_footer_line(slide)
            slide, y = _new_analysis_slide(prs, is_cont=True)

        # Criterion header row
        _add_accent_bar(slide, MARGIN, y, Inches(0.05), Inches(0.28), BLUE_600)
        crit_box = slide.shapes.add_textbox(
            MARGIN + Inches(0.15), y, Inches(4.5), Inches(0.28))
        tf = crit_box.text_frame
        p = tf.paragraphs[0]
        p.text = f"{criterion.name} ({criterion.weight:.0%} weight)"
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = SLATE_900

        scores_for_crit = [(vs.vendor_name, vs.criterion_scores.get(criterion.name, 0))
                           for vs in sr.vendor_scores]
        scores_for_crit.sort(key=lambda x: x[1], reverse=True)
        best_name, best_score = scores_for_crit[0]
        spread = best_score - scores_for_crit[-1][1]

        stat_box = slide.shapes.add_textbox(
            MARGIN + Inches(5.0), y, CONTENT_W - Inches(5.0), Inches(0.28))
        tf2 = stat_box.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = (f"Leader: {best_name} ({best_score:.1f})  \u2022  "
                   f"Gap: {spread:.1f} pts")
        p2.font.size = Pt(9)
        p2.font.color.rgb = SLATE_600
        p2.alignment = PP_ALIGN.RIGHT

        y += Inches(0.35)

        # Per-vendor justifications
        for vs in sr.vendor_scores:
            crit_score = vs.criterion_scores.get(criterion.name, 0)
            justification = vs.criterion_justifications.get(criterion.name, "")
            row_h = Inches(0.52) if justification else Inches(0.3)

            # Check if this row would overflow
            if y + row_h > SAFE_BOTTOM:
                _add_footer_line(slide)
                slide, y = _new_analysis_slide(prs, is_cont=True)

            score_color = _score_color(crit_score)
            _add_circle_badge(slide, MARGIN + Inches(0.15), y, Inches(0.28),
                              score_color, f"{crit_score:.0f}", font_size=8,
                              text_color=WHITE)

            just_box = slide.shapes.add_textbox(
                MARGIN + Inches(0.55), y, CONTENT_W - Inches(0.65), Inches(0.28))
            tf3 = just_box.text_frame
            tf3.word_wrap = True
            p3 = tf3.paragraphs[0]
            p3.text = vs.vendor_name
            p3.font.size = Pt(9)
            p3.font.bold = True
            p3.font.color.rgb = SLATE_800

            if justification:
                reason_box = slide.shapes.add_textbox(
                    MARGIN + Inches(0.55), y + Inches(0.22),
                    CONTENT_W - Inches(0.65), Inches(0.35))
                tf4 = reason_box.text_frame
                tf4.word_wrap = True
                p4 = tf4.paragraphs[0]
                p4.text = justification
                p4.font.size = Pt(8)
                p4.font.color.rgb = SLATE_600
                y += Inches(0.52)
            else:
                y += Inches(0.3)

        y += Inches(0.15)

    _add_footer_line(slide)


# ── Chart slides ────────────────────────────────────────────────────

def _chart_dims():
    """Return chart dimensions in inches derived from layout grid."""
    cw = SL_W - 1.5  # CONTENT_W in inches
    hw = (cw - 0.4) / 2  # HALF_W in inches
    chart_h = 5.2
    return cw, hw, chart_h


def _add_overall_chart_slide(prs: Presentation, report: ComparisonReport):
    if not report.scoring_result:
        return
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Overall Comparison",
                        "Weighted score overview and multi-criteria radar")

    cw, hw, ch = _chart_dims()

    bar_buf = overall_comparison_bar(report.scoring_result, width=hw, height=ch)
    _add_chart_image(slide, bar_buf, MARGIN, CONTENT_Y, HALF_W, Inches(ch))

    radar_buf = criteria_radar(report.scoring_result, width=hw, height=ch)
    _add_chart_image(slide, radar_buf, RIGHT_X, CONTENT_Y,
                     CONTENT_W - HALF_W - HALF_GAP, Inches(ch))

    _add_footer_line(slide)


def _add_breakdown_chart_slide(prs: Presentation, report: ComparisonReport):
    if not report.scoring_result:
        return
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Score Breakdown",
                        "Criterion-level comparison across vendors")

    cw, hw, ch = _chart_dims()

    buf = criteria_breakdown_bar(report.scoring_result, width=cw, height=ch)
    _add_chart_image(slide, buf, MARGIN, CONTENT_Y, CONTENT_W, Inches(ch))

    _add_footer_line(slide)


def _add_price_value_slide(prs: Presentation, report: ComparisonReport):
    if not report.scoring_result:
        return
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Price & Value Analysis",
                        "Cost comparison and value-for-money positioning")

    cw, hw, ch = _chart_dims()

    price_buf = price_comparison_bar(report.vendors, width=hw, height=ch)
    _add_chart_image(slide, price_buf, MARGIN, CONTENT_Y, HALF_W, Inches(ch))

    value_buf = value_for_money_scatter(report.scoring_result, report.vendors,
                                        width=hw, height=ch)
    _add_chart_image(slide, value_buf, RIGHT_X, CONTENT_Y,
                     CONTENT_W - HALF_W - HALF_GAP, Inches(ch))

    _add_footer_line(slide)


def _add_gap_analysis_slide(prs: Presentation, report: ComparisonReport):
    if not report.scoring_result:
        return
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Gap Analysis",
                        "Performance gaps and criteria weight distribution")

    cw, hw, ch = _chart_dims()
    gap_w = cw * 0.58  # wider left panel for bar chart
    pie_w = cw - gap_w - 0.2  # remainder minus gap

    gap_buf = gap_analysis_bar(report.scoring_result, width=gap_w, height=ch)
    _add_chart_image(slide, gap_buf, MARGIN, CONTENT_Y,
                     Inches(gap_w), Inches(ch))

    pie_buf = weight_distribution_pie(report.scoring_result, width=pie_w, height=ch)
    _add_chart_image(slide, pie_buf,
                     MARGIN + Inches(gap_w + 0.2), CONTENT_Y,
                     Inches(pie_w), Inches(ch))

    _add_footer_line(slide)


# ── Final slides ────────────────────────────────────────────────────

def _add_recommendation(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Recommendation")

    if not report.scoring_result:
        _add_footer_line(slide)
        return

    sr = report.scoring_result
    winner = next((vs for vs in sr.vendor_scores if vs.rank == 1), None)
    if not winner:
        _add_footer_line(slide)
        return

    # Winner card
    _add_rounded_card(slide, MARGIN, CONTENT_Y, CONTENT_W, Inches(1.6),
                      fill=BLUE_50, border_color=BLUE_600)

    _add_circle_badge(slide, MARGIN + Inches(0.2), CONTENT_Y + Inches(0.2),
                      Inches(0.7), BLUE_600, "\u2605", font_size=18, text_color=WHITE)

    name_box = slide.shapes.add_textbox(
        MARGIN + Inches(1.1), CONTENT_Y + Inches(0.2), Inches(7), Inches(0.4))
    tf = name_box.text_frame
    p = tf.paragraphs[0]
    p.text = f"Recommended: {winner.vendor_name}"
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = BLUE_700

    # Score
    score_box = slide.shapes.add_textbox(
        MARGIN + CONTENT_W - Inches(1.8), CONTENT_Y + Inches(0.1),
        Inches(1.6), Inches(0.55))
    tf2 = score_box.text_frame
    p2 = tf2.paragraphs[0]
    p2.text = f"{winner.weighted_total:.1f}"
    p2.font.size = Pt(36)
    p2.font.bold = True
    p2.font.color.rgb = _score_color(winner.weighted_total)
    p2.alignment = PP_ALIGN.RIGHT
    p3 = tf2.add_paragraph()
    p3.text = "out of 10"
    p3.font.size = Pt(9)
    p3.font.color.rgb = SLATE_400
    p3.alignment = PP_ALIGN.RIGHT

    # Strengths
    if winner.strengths:
        str_box = slide.shapes.add_textbox(
            MARGIN + Inches(1.1), CONTENT_Y + Inches(0.65), Inches(8), Inches(0.8))
        tf3 = str_box.text_frame
        tf3.word_wrap = True
        for i, s in enumerate(winner.strengths[:4]):
            p4 = tf3.paragraphs[0] if i == 0 else tf3.add_paragraph()
            p4.text = f"\u2713  {s}"
            p4.font.size = Pt(10)
            p4.font.color.rgb = EMERALD_600
            p4.space_before = Pt(2)

    # Summary
    summary_box = slide.shapes.add_textbox(MARGIN, CONTENT_Y + Inches(1.8),
                                            CONTENT_W, Inches(1.6))
    tf4 = summary_box.text_frame
    tf4.word_wrap = True
    p_label = tf4.paragraphs[0]
    p_label.text = "Analysis Summary"
    p_label.font.size = Pt(13)
    p_label.font.bold = True
    p_label.font.color.rgb = SLATE_900
    p_label.space_after = Pt(6)

    p_s = tf4.add_paragraph()
    p_s.text = sr.summary
    p_s.font.size = Pt(10)
    p_s.font.color.rgb = SLATE_600

    # Key differentiators
    runners = sorted([vs for vs in sr.vendor_scores if vs.rank != 1],
                     key=lambda v: v.rank)
    if runners:
        runner = runners[0]
        advantages = []
        for c in sr.criteria:
            w_score = winner.criterion_scores.get(c.name, 0)
            r_score = runner.criterion_scores.get(c.name, 0)
            if w_score > r_score:
                advantages.append(f"{c.name} (+{w_score - r_score:.1f})")
        if advantages:
            p_diff = tf4.add_paragraph()
            p_diff.text = f"Key advantages over #{runner.rank} {runner.vendor_name}: {', '.join(advantages[:4])}"
            p_diff.font.size = Pt(9)
            p_diff.font.color.rgb = BLUE_600
            p_diff.space_before = Pt(6)

        tradeoffs = []
        for c in sr.criteria:
            w_score = winner.criterion_scores.get(c.name, 0)
            r_score = runner.criterion_scores.get(c.name, 0)
            if r_score > w_score:
                tradeoffs.append(f"{c.name} ({r_score - w_score:.1f} pts behind)")
        if tradeoffs:
            p_trade = tf4.add_paragraph()
            p_trade.text = f"Trade-offs to consider: {', '.join(tradeoffs[:3])}"
            p_trade.font.size = Pt(9)
            p_trade.font.color.rgb = AMBER_600
            p_trade.space_before = Pt(3)

    # Assumptions
    if sr.assumptions:
        p_note = tf4.add_paragraph()
        p_note.text = f"Assumptions: {'; '.join(sr.assumptions[:3])}"
        p_note.font.size = Pt(8)
        p_note.font.color.rgb = SLATE_400
        p_note.font.italic = True
        p_note.space_before = Pt(8)

    # Runner-up cards — must fit above footer (6.75" safe bottom)
    if runners:
        alt_y = CONTENT_Y + Inches(3.7)
        _add_accent_bar(slide, MARGIN, alt_y, CONTENT_W, Pt(0.5), SLATE_200)

        alt_label = slide.shapes.add_textbox(MARGIN, alt_y + Inches(0.08),
                                              CONTENT_W, Inches(0.22))
        tf5 = alt_label.text_frame
        p5 = tf5.paragraphs[0]
        p5.text = "Alternative Options"
        p5.font.size = Pt(11)
        p5.font.bold = True
        p5.font.color.rgb = SLATE_700

        card_top = alt_y + Inches(0.35)
        card_h = SAFE_BOTTOM - card_top  # fill to safe bottom (both EMU)

        runner_gap = Inches(0.25)
        runner_count = min(len(runners), 3)
        runner_card_w = (CONTENT_W - runner_gap * (runner_count - 1)) // runner_count
        for i, rv in enumerate(runners[:3]):
            x = MARGIN + i * (runner_card_w + runner_gap)
            _add_rounded_card(slide, x, card_top, runner_card_w, card_h)

            rn_box = slide.shapes.add_textbox(
                x + Inches(0.12), card_top + Inches(0.08),
                runner_card_w - Inches(0.24), Inches(0.25))
            tf6 = rn_box.text_frame
            p6 = tf6.paragraphs[0]
            p6.text = f"#{rv.rank}  {rv.vendor_name}"
            p6.font.size = Pt(10)
            p6.font.bold = True
            p6.font.color.rgb = SLATE_800

            score_gap = winner.weighted_total - rv.weighted_total
            rs_box = slide.shapes.add_textbox(
                x + Inches(0.12), card_top + Inches(0.33),
                runner_card_w - Inches(0.24), Inches(0.2))
            tf7 = rs_box.text_frame
            p7 = tf7.paragraphs[0]
            p7.text = f"{rv.weighted_total:.1f}/10  ({score_gap:+.1f} vs winner)"
            p7.font.size = Pt(9)
            p7.font.color.rgb = _score_color(rv.weighted_total)

            best_criteria = sorted(rv.criterion_scores.items(),
                                   key=lambda x: x[1], reverse=True)[:2]
            rd_box = slide.shapes.add_textbox(
                x + Inches(0.12), card_top + Inches(0.58),
                runner_card_w - Inches(0.24), Inches(0.5))
            tf8 = rd_box.text_frame
            tf8.word_wrap = True
            p8 = tf8.paragraphs[0]
            p8.text = f"Best in: {', '.join(f'{n} ({s:.1f})' for n, s in best_criteria)}"
            p8.font.size = Pt(8)
            p8.font.color.rgb = SLATE_600

            if rv.strengths:
                p9 = tf8.add_paragraph()
                p9.text = f"\u2713 {', '.join(rv.strengths[:3])}"
                p9.font.size = Pt(8)
                p9.font.color.rgb = EMERALD_600
                p9.space_before = Pt(2)

            if rv.weaknesses:
                p10 = tf8.add_paragraph()
                p10.text = f"\u2717 {', '.join(rv.weaknesses[:2])}"
                p10.font.size = Pt(8)
                p10.font.color.rgb = RED_600
                p10.space_before = Pt(2)

    _add_footer_line(slide)


def _add_appendix(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_section_header(slide, "Appendix", "Assumptions, data sources, and methodology")

    y = CONTENT_Y + Inches(0.15)

    if report.scoring_result and report.scoring_result.assumptions:
        items = report.scoring_result.assumptions[:10]
        card_h = Inches(0.4 + 0.28 * len(items))
        _add_rounded_card(slide, MARGIN, y, CONTENT_W, card_h)

        label = slide.shapes.add_textbox(MARGIN + Inches(0.15), y + Inches(0.1),
                                          CONTENT_W - Inches(0.3), Inches(0.25))
        tf = label.text_frame
        p = tf.paragraphs[0]
        p.text = "Assumptions & Notes"
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = SLATE_900

        items_box = slide.shapes.add_textbox(MARGIN + Inches(0.15), y + Inches(0.4),
                                              CONTENT_W - Inches(0.3), Inches(4))
        tf2 = items_box.text_frame
        tf2.word_wrap = True
        for i, assumption in enumerate(items):
            p2 = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
            p2.text = f"\u2022  {assumption}"
            p2.font.size = Pt(9)
            p2.font.color.rgb = SLATE_600
            p2.space_before = Pt(3)

    # Data source info
    src_y = Inches(5.4)
    _add_accent_bar(slide, MARGIN, src_y, CONTENT_W, Pt(0.5), SLATE_200)

    src_box = slide.shapes.add_textbox(MARGIN, src_y + Inches(0.12),
                                        CONTENT_W, Inches(0.6))
    tf3 = src_box.text_frame
    tf3.word_wrap = True
    sources_used = {v.source_url for v in report.vendors if v.source_url}
    source_text = (f"Data Sources: {len(sources_used)} web sources, RAG knowledge base"
                   if sources_used else "Data Sources: RAG knowledge base")
    p3 = tf3.paragraphs[0]
    p3.text = source_text
    p3.font.size = Pt(8)
    p3.font.color.rgb = SLATE_400

    p4 = tf3.add_paragraph()
    p4.text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  \u2022  Procurement AI Agent"
    p4.font.size = Pt(8)
    p4.font.color.rgb = SLATE_400
    p4.space_before = Pt(3)

    _add_footer_line(slide)


def _add_closing_slide(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = SLATE_900

    _add_accent_bar(slide, Inches(0), Inches(0), Inches(SL_W), Inches(0.06), BLUE_600)

    title_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(2.5), Inches(SL_W - 3), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Thank You"
    p.font.size = Pt(36)
    p.font.bold = True
    p.font.color.rgb = WHITE
    p.alignment = PP_ALIGN.CENTER

    sub_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(3.5), Inches(SL_W - 3), Inches(0.5))
    tf2 = sub_box.text_frame
    p2 = tf2.paragraphs[0]
    category = report.context.category if report.context and report.context.category else "vendor selection"
    p2.text = f"Ready to move forward with {category}?"
    p2.font.size = Pt(16)
    p2.font.color.rgb = SLATE_400
    p2.alignment = PP_ALIGN.CENTER

    action_box = slide.shapes.add_textbox(
        Inches(2), Inches(4.4), Inches(SL_W - 4), Inches(0.4))
    tf3 = action_box.text_frame
    p3 = tf3.paragraphs[0]
    p3.text = "Next Steps: Schedule vendor demos  \u2022  Negotiate terms  \u2022  Finalize contract"
    p3.font.size = Pt(11)
    p3.font.color.rgb = SLATE_600
    p3.alignment = PP_ALIGN.CENTER

    _add_accent_bar(slide, Inches(0), Inches(7.15), Inches(SL_W), Inches(0.06), BLUE_600)

    brand_box = slide.shapes.add_textbox(
        Inches(1.5), Inches(6.4), Inches(SL_W - 3), Inches(0.3))
    tf4 = brand_box.text_frame
    p4 = tf4.paragraphs[0]
    p4.text = "Procurement AI Agent"
    p4.font.size = Pt(9)
    p4.font.color.rgb = SLATE_700
    p4.alignment = PP_ALIGN.CENTER


# ── Main generator ──────────────────────────────────────────────────

def generate_comparison_pptx(report: ComparisonReport) -> io.BytesIO:
    """Generate a professional vendor comparison PPTX deck."""
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    _add_title_slide(prs, report)
    _add_table_of_contents(prs, report)
    _add_executive_summary(prs, report)
    _add_criteria_slide(prs, report)
    _add_vendor_profiles(prs, report)
    _add_scoring_matrix(prs, report)
    _add_score_analysis(prs, report)
    _add_overall_chart_slide(prs, report)
    _add_breakdown_chart_slide(prs, report)
    _add_price_value_slide(prs, report)
    _add_gap_analysis_slide(prs, report)
    _add_recommendation(prs, report)
    _add_appendix(prs, report)
    _add_closing_slide(prs, report)

    total = len(prs.slides)
    for i, slide in enumerate(prs.slides):
        if 0 < i < total - 1:
            _add_slide_number(slide, i, total - 2)

    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    return buf
