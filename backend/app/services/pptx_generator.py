import io
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from app.models.report import ComparisonReport

# Brand colors
DARK_CHARCOAL = RGBColor(0x1B, 0x1B, 0x2F)
BLUE_ACCENT = RGBColor(0x25, 0x63, 0xEB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GRAY = RGBColor(0xF3, 0xF4, 0xF6)
MEDIUM_GRAY = RGBColor(0x6B, 0x72, 0x80)


def _add_title_slide(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = DARK_CHARCOAL

    # Title
    title_box = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(8), Inches(1.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = report.context.comparison_title if report.context and report.context.comparison_title else "Vendor Comparison Report"
    p.font.size = Pt(36)
    p.font.color.rgb = WHITE
    p.font.bold = True
    p.alignment = PP_ALIGN.CENTER

    # Subtitle
    sub_box = slide.shapes.add_textbox(Inches(1), Inches(3.5), Inches(8), Inches(0.8))
    tf2 = sub_box.text_frame
    tf2.word_wrap = True
    p2 = tf2.paragraphs[0]
    category = report.context.category if report.context else "General"
    vendor_count = len(report.vendors)
    p2.text = f"{category} | {vendor_count} Vendors Compared | {datetime.now().strftime('%B %Y')}"
    p2.font.size = Pt(18)
    p2.font.color.rgb = LIGHT_GRAY
    p2.alignment = PP_ALIGN.CENTER


def _add_executive_summary(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Executive Summary"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = DARK_CHARCOAL

    content_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.3), Inches(9), Inches(5))
    tf2 = content_box.text_frame
    tf2.word_wrap = True

    if report.scoring_result:
        sr = report.scoring_result
        p2 = tf2.paragraphs[0]
        p2.text = f"Winner: {sr.winner_name}"
        p2.font.size = Pt(20)
        p2.font.bold = True
        p2.font.color.rgb = BLUE_ACCENT

        p3 = tf2.add_paragraph()
        p3.text = sr.summary
        p3.font.size = Pt(14)
        p3.space_before = Pt(12)

        for vs in sr.vendor_scores:
            p4 = tf2.add_paragraph()
            p4.text = f"#{vs.rank} {vs.vendor_name} — Score: {vs.weighted_total:.1f}/10"
            p4.font.size = Pt(13)
            p4.space_before = Pt(8)


def _add_criteria_slide(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Evaluation Criteria"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = DARK_CHARCOAL

    if report.scoring_result:
        rows = len(report.scoring_result.criteria) + 1
        table = slide.shapes.add_table(rows, 3, Inches(0.5), Inches(1.3), Inches(9), Inches(0.5 * rows)).table
        table.columns[0].width = Inches(3)
        table.columns[1].width = Inches(1.5)
        table.columns[2].width = Inches(4.5)

        for i, header in enumerate(["Criterion", "Weight", "Description"]):
            cell = table.cell(0, i)
            cell.text = header
            cell.fill.solid()
            cell.fill.fore_color.rgb = BLUE_ACCENT
            for p in cell.text_frame.paragraphs:
                p.font.color.rgb = WHITE
                p.font.bold = True
                p.font.size = Pt(11)

        for row_idx, c in enumerate(report.scoring_result.criteria, 1):
            table.cell(row_idx, 0).text = c.name
            table.cell(row_idx, 1).text = f"{c.weight:.0%}"
            table.cell(row_idx, 2).text = c.description
            for col in range(3):
                for p in table.cell(row_idx, col).text_frame.paragraphs:
                    p.font.size = Pt(10)


def _add_vendor_profiles(prs: Presentation, report: ComparisonReport):
    for vendor in report.vendors:
        slide = prs.slides.add_slide(prs.slide_layouts[6])

        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = f"{vendor.name} ({vendor.vendor})"
        p.font.size = Pt(24)
        p.font.bold = True
        p.font.color.rgb = DARK_CHARCOAL

        content_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.3), Inches(4), Inches(5))
        tf2 = content_box.text_frame
        tf2.word_wrap = True

        if vendor.price:
            p2 = tf2.paragraphs[0]
            p2.text = f"Price: ${vendor.price:,.0f}"
            p2.font.size = Pt(14)
            p2.font.bold = True

        for key, val in vendor.specs.items():
            p3 = tf2.add_paragraph()
            p3.text = f"{key}: {val}"
            p3.font.size = Pt(11)

        # Pros/Cons on the right
        right_box = slide.shapes.add_textbox(Inches(5), Inches(1.3), Inches(4.5), Inches(5))
        tf3 = right_box.text_frame
        tf3.word_wrap = True

        if vendor.pros:
            p4 = tf3.paragraphs[0]
            p4.text = "Strengths"
            p4.font.size = Pt(14)
            p4.font.bold = True
            p4.font.color.rgb = RGBColor(0x05, 0x96, 0x69)
            for pro in vendor.pros[:5]:
                p5 = tf3.add_paragraph()
                p5.text = f"+ {pro}"
                p5.font.size = Pt(11)

        if vendor.cons:
            p6 = tf3.add_paragraph()
            p6.text = "Weaknesses"
            p6.font.size = Pt(14)
            p6.font.bold = True
            p6.font.color.rgb = RGBColor(0xDC, 0x26, 0x26)
            p6.space_before = Pt(12)
            for con in vendor.cons[:5]:
                p7 = tf3.add_paragraph()
                p7.text = f"- {con}"
                p7.font.size = Pt(11)


def _add_scoring_matrix(prs: Presentation, report: ComparisonReport):
    if not report.scoring_result:
        return

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    sr = report.scoring_result

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Scoring Matrix"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = DARK_CHARCOAL

    cols = len(sr.vendor_scores) + 2  # criterion + weight + vendors
    rows = len(sr.criteria) + 2  # header + criteria + total
    table = slide.shapes.add_table(
        rows, cols, Inches(0.3), Inches(1.3),
        Inches(9.4), Inches(0.4 * rows)
    ).table

    # Headers
    table.cell(0, 0).text = "Criterion"
    table.cell(0, 1).text = "Weight"
    for i, vs in enumerate(sr.vendor_scores):
        table.cell(0, i + 2).text = vs.vendor_name
    for col in range(cols):
        cell = table.cell(0, col)
        cell.fill.solid()
        cell.fill.fore_color.rgb = BLUE_ACCENT
        for p in cell.text_frame.paragraphs:
            p.font.color.rgb = WHITE
            p.font.bold = True
            p.font.size = Pt(9)

    # Criteria rows
    for row_idx, c in enumerate(sr.criteria, 1):
        table.cell(row_idx, 0).text = c.name
        table.cell(row_idx, 1).text = f"{c.weight:.0%}"
        for v_idx, vs in enumerate(sr.vendor_scores):
            score = vs.criterion_scores.get(c.name, 0)
            table.cell(row_idx, v_idx + 2).text = f"{score:.1f}"
        for col in range(cols):
            for p in table.cell(row_idx, col).text_frame.paragraphs:
                p.font.size = Pt(9)

    # Total row
    total_row = len(sr.criteria) + 1
    table.cell(total_row, 0).text = "TOTAL"
    table.cell(total_row, 1).text = ""
    for v_idx, vs in enumerate(sr.vendor_scores):
        table.cell(total_row, v_idx + 2).text = f"{vs.weighted_total:.2f}"
    for col in range(cols):
        cell = table.cell(total_row, col)
        cell.fill.solid()
        cell.fill.fore_color.rgb = LIGHT_GRAY
        for p in cell.text_frame.paragraphs:
            p.font.bold = True
            p.font.size = Pt(9)


def _add_recommendation(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Recommendation"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = DARK_CHARCOAL

    content_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(5))
    tf2 = content_box.text_frame
    tf2.word_wrap = True

    if report.scoring_result:
        sr = report.scoring_result
        winner = next((vs for vs in sr.vendor_scores if vs.rank == 1), None)
        if winner:
            p2 = tf2.paragraphs[0]
            p2.text = f"Recommended: {winner.vendor_name}"
            p2.font.size = Pt(22)
            p2.font.bold = True
            p2.font.color.rgb = BLUE_ACCENT

            p3 = tf2.add_paragraph()
            p3.text = f"Weighted Score: {winner.weighted_total:.2f}/10"
            p3.font.size = Pt(16)
            p3.space_before = Pt(12)

            if winner.strengths:
                p4 = tf2.add_paragraph()
                p4.text = f"Key Strengths: {', '.join(winner.strengths)}"
                p4.font.size = Pt(13)
                p4.space_before = Pt(12)


def _add_appendix(prs: Presentation, report: ComparisonReport):
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Appendix"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = DARK_CHARCOAL

    content_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.3), Inches(9), Inches(5))
    tf2 = content_box.text_frame
    tf2.word_wrap = True

    p2 = tf2.paragraphs[0]
    p2.text = "Assumptions & Data Sources"
    p2.font.size = Pt(16)
    p2.font.bold = True

    if report.scoring_result:
        for assumption in report.scoring_result.assumptions:
            p3 = tf2.add_paragraph()
            p3.text = f"  {assumption}"
            p3.font.size = Pt(11)
            p3.space_before = Pt(4)

    p4 = tf2.add_paragraph()
    p4.text = f"\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    p4.font.size = Pt(10)
    p4.font.color.rgb = MEDIUM_GRAY
    p4.space_before = Pt(20)


def generate_comparison_pptx(report: ComparisonReport) -> io.BytesIO:
    """Generate a vendor comparison PPTX deck."""
    prs = Presentation()
    prs.slide_width = Emu(12192000)  # 10 inches
    prs.slide_height = Emu(6858000)  # 7.5 inches

    _add_title_slide(prs, report)
    _add_executive_summary(prs, report)
    _add_criteria_slide(prs, report)
    _add_vendor_profiles(prs, report)
    _add_scoring_matrix(prs, report)
    _add_recommendation(prs, report)
    _add_appendix(prs, report)

    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    return buf
