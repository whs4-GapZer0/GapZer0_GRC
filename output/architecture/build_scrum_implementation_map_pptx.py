"""Create an editable companion deck for scrum-implementation-map.puml."""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "scrum-implementation-map.pptx"

NAVY = RGBColor(31, 41, 55)
MUTED = RGBColor(89, 99, 110)
LINE = RGBColor(138, 150, 163)
PALE_BLUE = RGBColor(225, 245, 255)
PALE_PURPLE = RGBColor(243, 229, 245)
PALE_GREEN = RGBColor(232, 245, 233)
PALE_YELLOW = RGBColor(255, 248, 225)
PALE_GRAY = RGBColor(245, 245, 245)
WHITE = RGBColor(255, 255, 255)


def add_text(slide, text, x, y, w, h, size=14, bold=False, color=NAVY, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.margin_left = frame.margin_right = Inches(0.04)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = text
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def box(slide, title, detail, x, y, w, h, fill, title_size=13, detail_size=10):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = LINE
    shape.line.width = Pt(1)
    frame = shape.text_frame
    frame.clear()
    frame.margin_left = frame.margin_right = Inches(0.09)
    frame.margin_top = frame.margin_bottom = Inches(0.06)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    first = frame.paragraphs[0]
    first.alignment = PP_ALIGN.CENTER
    run = first.add_run()
    run.text = title
    run.font.name = "Arial"
    run.font.size = Pt(title_size)
    run.font.bold = True
    run.font.color.rgb = NAVY
    if detail:
        second = frame.add_paragraph()
        second.alignment = PP_ALIGN.CENTER
        second.space_before = Pt(2)
        run = second.add_run()
        run.text = detail
        run.font.name = "Arial"
        run.font.size = Pt(detail_size)
        run.font.color.rgb = MUTED
    return shape


def container(slide, label, x, y, w, h):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = WHITE
    shape.line.color.rgb = RGBColor(183, 193, 204)
    shape.line.width = Pt(1)
    add_text(slide, label, x + 0.15, y + 0.08, w - 0.3, 0.3, size=11, bold=True, color=MUTED)
    return shape


def connect(slide, start, end, label=None):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        start.left + start.width,
        start.top + start.height // 2,
        end.left,
        end.top + end.height // 2,
    )
    line.line.color.rgb = LINE
    line.line.width = Pt(1.2)
    line.line.end_arrowhead = True
    if label:
        sx = start.left.inches + start.width.inches
        ex = end.left.inches
        y = min(start.top.inches + start.height.inches, end.top.inches + end.height.inches) / 2
        add_text(slide, label, (sx + ex) / 2 - 0.35, y - 0.13, 0.7, 0.25, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    return line


def arrow_down(slide, start, end, label=None):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        start.left + start.width // 2,
        start.top + start.height,
        end.left + end.width // 2,
        end.top,
    )
    line.line.color.rgb = LINE
    line.line.width = Pt(1.2)
    line.line.end_arrowhead = True
    if label:
        add_text(slide, label, start.left.inches + 0.02, (start.top.inches + start.height.inches + end.top.inches) / 2 - 0.1, start.width.inches, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    return line


def arrow_up(slide, start, end):
    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        start.left + start.width // 2,
        start.top,
        end.left + end.width // 2,
        end.top + end.height,
    )
    line.line.color.rgb = LINE
    line.line.width = Pt(1.2)
    line.line.end_arrowhead = True
    return line


def setup_slide(prs, title, subtitle):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_text(slide, title, 0.5, 0.27, 12.2, 0.45, size=24, bold=True)
    add_text(slide, subtitle, 0.5, 0.75, 12.2, 0.3, size=10, color=MUTED)
    return slide


def build_runtime_slide(prs):
    slide = setup_slide(
        prs,
        "GapZer0 verification delivery map",
        "Merged GitHub implementation: live review, evidence/Prowler, template-driven retest",
    )
    container(slide, "User-facing workflows", 0.45, 1.25, 3.0, 5.55)
    review = box(slide, "Control Detail", "Test & Review tab", 0.75, 1.75, 2.4, 0.8, PALE_BLUE)
    evidence = box(slide, "Evidence Upload", "Prowler JSON / OCSF", 0.75, 3.35, 2.4, 0.8, PALE_BLUE)
    retest = box(slide, "Improvement", "Retest for the linked control", 0.75, 4.95, 2.4, 0.8, PALE_BLUE)

    container(slide, "Application services", 4.1, 1.25, 4.15, 5.55)
    verify = box(slide, "Verification API", "GET: read-only live observations + stored history", 4.45, 1.75, 3.45, 0.8, PALE_PURPLE)
    prowler = box(slide, "Prowler Import API", "validate object, digest, scope, mapped check", 4.45, 3.35, 3.45, 0.8, PALE_PURPLE)
    retest_api = box(slide, "Retest API", "resolve active template for the control", 4.45, 4.95, 3.45, 0.8, PALE_PURPLE)

    container(slide, "Persistent records and external systems", 8.9, 1.25, 3.95, 5.55)
    providers = box(slide, "Live providers", "AWS / Microsoft Graph / GitHub", 9.2, 1.58, 3.35, 0.75, PALE_YELLOW)
    evidence_store = box(slide, "Evidence Version", "SHA-256 + private S3 object version", 9.2, 3.02, 3.35, 0.75, PALE_GREEN)
    test_run = box(slide, "Test Run", "revision + exact evidence version", 9.2, 4.3, 3.35, 0.75, PALE_GREEN)
    evaluator = box(slide, "Automated evaluator", "not connected: request stays pending", 9.2, 5.58, 3.35, 0.75, PALE_GRAY)

    connect(slide, review, verify)
    connect(slide, evidence, prowler)
    connect(slide, retest, retest_api)
    connect(slide, verify, providers)
    connect(slide, prowler, evidence_store)
    connect(slide, prowler, test_run)
    connect(slide, retest_api, test_run)
    connect(slide, retest_api, evaluator)

    add_text(slide, "Live snapshot worker: code and migration exist; the production schedule is a separate deployment task.", 4.45, 6.08, 3.45, 0.32, size=9, color=MUTED, align=PP_ALIGN.CENTER)
    add_text(slide, "Read refresh never writes evidence or a test run. Provider failure becomes inconclusive, never Pass.", 0.75, 6.95, 11.7, 0.32, size=10, color=MUTED)


def build_lineage_slide(prs):
    slide = setup_slide(
        prs,
        "Relational lineage: ownership and immutable evidence",
        "These are database relationships, not object-oriented inheritance.",
    )
    common = box(slide, "Common Control", "and Common Control Revision", 0.55, 1.65, 2.05, 0.85, PALE_GREEN)
    instance = box(slide, "Instance Control", "control applied to an instance", 3.15, 1.65, 2.05, 0.85, PALE_GREEN)
    run = box(slide, "Test Run", "the evaluated execution", 7.25, 1.65, 2.05, 0.85, PALE_GREEN)
    run_evidence = box(slide, "Test Run Evidence", "exact version is pinned", 10.05, 1.65, 2.35, 0.85, PALE_GREEN)

    connect(slide, common, instance)
    connect(slide, instance, run)
    connect(slide, run, run_evidence)
    add_text(slide, "applies", 2.56, 1.27, 0.7, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    add_text(slide, "subject", 5.8, 1.27, 0.7, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    add_text(slide, "evidence link", 9.45, 1.27, 0.8, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)

    issue = box(slide, "Issue", "linked to Instance Control", 0.55, 4.0, 2.05, 0.85, PALE_PURPLE)
    retest = box(slide, "Retest / Automated Request", "creates or plans a Test Run", 3.15, 4.0, 2.45, 0.85, PALE_PURPLE)
    template = box(slide, "Test Definition Revision", "method, criteria, collection_mode", 7.25, 3.55, 2.05, 0.85, PALE_GREEN)
    asset = box(slide, "Evidence Asset", "logical evidence item", 7.25, 5.05, 2.05, 0.85, PALE_BLUE)
    version = box(slide, "Evidence Version", "immutable SHA-256/object version", 10.05, 4.4, 2.35, 0.85, PALE_BLUE)

    connect(slide, issue, retest)
    arrow_up(slide, template, run)
    connect(slide, asset, version)
    arrow_down(slide, run_evidence, version)
    add_text(slide, "retest flow", 2.52, 3.62, 0.75, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    add_text(slide, "criteria", 8.0, 3.24, 0.65, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    add_text(slide, "versions", 9.3, 4.62, 0.65, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)
    add_text(slide, "pins", 11.55, 3.63, 0.5, 0.22, size=8, color=MUTED, align=PP_ALIGN.CENTER)

    container(slide, "Interpretation", 0.55, 6.25, 11.85, 0.65)
    add_text(slide, "Rolling evidence links resolve the latest usable version. Snapshot links and Test Run Evidence preserve the exact version used by a past test.", 0.8, 6.52, 11.35, 0.22, size=10, color=MUTED)


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    build_runtime_slide(prs)
    build_lineage_slide(prs)
    prs.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
