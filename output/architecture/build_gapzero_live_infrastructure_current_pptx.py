#!/usr/bin/env python3
"""Build an editable companion diagram for the local infrastructure report."""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt


FONT = "Arial Unicode MS"
OUT = Path("output/architecture/gapzero-live-infrastructure-current.pptx")
TITLE = "GapZer0 Current Infrastructure & Live Verification Boundary"
SHAPES = {"rrect": MSO_SHAPE.ROUNDED_RECTANGLE, "db": MSO_SHAPE.CAN, "cube": MSO_SHAPE.CUBE, "cloud": MSO_SHAPE.CLOUD}

# label, subtitle, x, y, width, height, fill, shape
NODES = {
    "USER": ("User", "HTTPS", 0.20, 1.00, 1.15, 0.80, "F3F6FA", "cloud"),
    "DNS": ("Public DNS", "whs4-gapzer0.kro.kr", 1.55, 1.00, 1.65, 0.80, "FFF3E0", "cloud"),
    "WEB": ("GapZer0 Runtime", "Nginx → FE :3000 / API :8000", 3.50, 0.86, 2.60, 1.08, "E3F2FD", "cube"),
    "GRCDB": ("GapZer0 PostgreSQL", "GRC · Evidence · Workflow", 6.45, 1.00, 2.00, 0.82, "E8F5E9", "db"),
    "AWS": ("AWS Read APIs", "S3 · EC2/VPC · IAM", 9.00, 0.86, 2.00, 1.08, "E1F5FE", "cloud"),
    "EXT": ("External Providers", "Graph · GitHub · Wazuh paused", 11.25, 1.00, 1.85, 0.82, "F3E5F5", "cloud"),
    "PDNS": ("Private DNS", "netbox.gapzero.internal", 3.50, 4.25, 2.00, 0.82, "E8F5E9", "rrect"),
    "NETBOX": ("NetBox EC2", "t3.medium · private · HTTPS", 5.90, 4.12, 2.25, 1.08, "E1F5FE", "cube"),
    "NETDB": ("NetBox RDS", "db.t4g.medium · gp3 40 GiB", 8.55, 4.25, 2.05, 0.82, "E8F5E9", "db"),
    "NAT": ("NAT Gateway + EIP", "SSM · Secrets · image egress", 5.90, 6.05, 2.25, 0.82, "FFF3E0", "rrect"),
    "FLOW": ("VPC Flow Log", "ACTIVE · ALL → S3", 9.00, 6.05, 2.00, 0.82, "FFFDE7", "rrect"),
    "S3": ("S3", "Flow Log storage", 11.25, 6.05, 1.85, 0.82, "FFF3E0", "cloud"),
}
EDGES = [
    ("USER", "DNS"), ("DNS", "WEB"), ("WEB", "GRCDB"), ("WEB", "AWS"), ("WEB", "EXT"),
    ("WEB", "PDNS"), ("PDNS", "NETBOX"), ("NETBOX", "NETDB"), ("NETBOX", "NAT"),
    ("AWS", "FLOW"), ("FLOW", "S3"),
]


def set_run(run, text: str, size: float, *, bold: bool = False, color: str = "222222") -> None:
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    run.font.name = FONT
    properties = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        element = properties.find(qn(tag))
        if element is None:
            element = properties.makeelement(qn(tag), {})
            properties.append(element)
        element.set("typeface", FONT)


def arrow(slide, start: tuple[float, float], end: tuple[float, float]) -> None:
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Inches(start[0]),
        Inches(start[1]),
        Inches(end[0]),
        Inches(end[1]),
    )
    connector.line.color.rgb = RGBColor.from_string("5A5A5A")
    connector.line.width = Pt(1.3)
    line = connector._element.spPr.get_or_add_ln()
    line.append(line.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def main() -> None:
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    heading = slide.shapes.add_textbox(Inches(0.35), Inches(0.20), Inches(12.6), Inches(0.55))
    paragraph = heading.text_frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    set_run(paragraph.add_run(), TITLE, 22, bold=True)

    positions: dict[str, tuple[float, float, float, float]] = {}
    for key, (label, subtitle, x, y, width, height, fill, shape) in NODES.items():
        item = slide.shapes.add_shape(SHAPES[shape], Inches(x), Inches(y), Inches(width), Inches(height))
        item.fill.solid()
        item.fill.fore_color.rgb = RGBColor.from_string(fill)
        item.line.color.rgb = RGBColor.from_string("9E9E9E")
        item.text_frame.word_wrap = True
        item.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        title = item.text_frame.paragraphs[0]
        title.alignment = PP_ALIGN.CENTER
        set_run(title.add_run(), label, 11, bold=True)
        detail = item.text_frame.add_paragraph()
        detail.alignment = PP_ALIGN.CENTER
        set_run(detail.add_run(), subtitle, 8.5, color="555555")
        positions[key] = (x, y, width, height)

    for source, target in EDGES:
        x, y, width, height = positions[source]
        next_x, next_y, _, next_height = positions[target]
        arrow(slide, (x + width, y + height / 2), (next_x, next_y + next_height / 2))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(OUT)
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
