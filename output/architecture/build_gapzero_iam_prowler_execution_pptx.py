#!/usr/bin/env python3
"""Build the editable companion slide for the IAM/Prowler execution diagram."""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
import os

FONT = "Apple SD Gothic Neo"
OUT = "output/architecture/gapzero-iam-prowler-execution.pptx"
TITLE = "GapZer0 · 치뽀 AWS 권한 경로와 정기 Prowler 실행"
SHAPES = {"rrect": MSO_SHAPE.ROUNDED_RECTANGLE, "db": MSO_SHAPE.CAN, "cube": MSO_SHAPE.CUBE, "cloud": MSO_SHAPE.CLOUD}

NODES = {
    "GITHUB": ("GitHub Actions", "main 배포", 0.20, 0.82, 1.45, 0.76, "F3E5F5", "cloud"),
    "OIDC": ("GitHub OIDC", "federation", 1.88, 0.82, 1.45, 0.76, "E8EAF6", "rrect"),
    "DEPLOY": ("IAM deploy role", "gapzero-github-deploy", 3.56, 0.82, 1.85, 0.76, "FCE4EC", "rrect"),
    "ECR": ("Amazon ECR", "immutable image", 5.65, 0.48, 1.55, 0.76, "FFF3E0", "rrect"),
    "SSM": ("Systems Manager", "deploy command", 5.65, 1.42, 1.55, 0.76, "E0F2F1", "rrect"),
    "EC2": ("EC2 gapzero-web", "IMDSv2 · hop limit 2", 7.55, 0.82, 2.05, 0.98, "E1F5FE", "cube"),
    "PROFILE": ("Instance Profile", "gapzero-ec2-runtime", 7.55, 2.20, 2.05, 0.74, "E3F2FD", "rrect"),
    "RUNTIME": ("IAM runtime role", "ECR · secret · AssumeRole", 7.55, 3.18, 2.05, 0.84, "FCE4EC", "rrect"),
    "SECRET": ("Connector secret", "Role ARN · ExternalId", 10.05, 2.15, 1.95, 0.82, "FFF8E1", "db"),
    "APP": ("GapZer0 API", "live collection", 5.65, 3.20, 1.55, 0.82, "E3F2FD", "rrect"),
    "PROWLER": ("Prowler runner", "systemd timer · scheduled", 5.45, 4.35, 1.95, 0.84, "E8F5E9", "rrect"),
    "TARGET": ("Target read role", "GapZeroReadOnlyRole", 10.05, 3.55, 1.95, 0.84, "FCE4EC", "rrect"),
    "CHIBBO": ("치뽀 AWS 대상", "S3 · EC2 · IAM · VPC read", 10.05, 5.03, 1.95, 0.90, "E8F5E9", "cloud"),
}
EDGES = [
    ("GITHUB", "OIDC"), ("OIDC", "DEPLOY"), ("DEPLOY", "ECR"), ("DEPLOY", "SSM"),
    ("ECR", "EC2"), ("SSM", "EC2"), ("EC2", "PROFILE"), ("PROFILE", "RUNTIME"),
    ("RUNTIME", "SECRET"), ("APP", "RUNTIME"), ("PROWLER", "RUNTIME"), ("RUNTIME", "TARGET"),
    ("TARGET", "CHIBBO"),
]


def set_run(run, text, size, bold=False, color="222222"):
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


def arrow(slide, start, end):
    x1, y1, width, height = start
    x2, y2, _, height2 = end
    connector = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1 + width), Inches(y1 + height / 2), Inches(x2), Inches(y2 + height2 / 2))
    connector.line.color.rgb = RGBColor.from_string("5A5A5A")
    connector.line.width = Pt(1.35)
    line = connector._element.spPr.get_or_add_ln()
    line.append(line.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


presentation = Presentation()
presentation.slide_width = Inches(13.333)
presentation.slide_height = Inches(7.5)
slide = presentation.slides.add_slide(presentation.slide_layouts[6])

title = slide.shapes.add_textbox(Inches(0.35), Inches(0.18), Inches(12.6), Inches(0.45))
paragraph = title.text_frame.paragraphs[0]
paragraph.alignment = PP_ALIGN.CENTER
set_run(paragraph.add_run(), TITLE, 21, True)

bounds = {}
for key, (label, sub, x, y, width, height, fill, shape) in NODES.items():
    item = slide.shapes.add_shape(SHAPES[shape], Inches(x), Inches(y), Inches(width), Inches(height))
    item.fill.solid()
    item.fill.fore_color.rgb = RGBColor.from_string(fill)
    item.line.color.rgb = RGBColor.from_string("9E9E9E")
    item.line.width = Pt(1)
    frame = item.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    set_run(paragraph.add_run(), label, 11, True)
    if sub:
        sub_paragraph = frame.add_paragraph()
        sub_paragraph.alignment = PP_ALIGN.CENTER
        set_run(sub_paragraph.add_run(), sub, 8.2, False, "555555")
    bounds[key] = (x, y, width, height)

for source, destination in EDGES:
    arrow(slide, bounds[source], bounds[destination])

note = slide.shapes.add_textbox(Inches(0.55), Inches(6.42), Inches(12.15), Inches(0.72))
note_frame = note.text_frame
note_frame.word_wrap = True
note_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
note_paragraph = note_frame.paragraphs[0]
note_paragraph.alignment = PP_ALIGN.CENTER
set_run(note_paragraph.add_run(), "Target role trust = gapzero-ec2-runtime + exact ExternalId. Prowler 결과는 증적이며, 권한 있는 import 전에는 통제 판정으로 자동 확정되지 않습니다.", 10, False, "444444")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
presentation.save(OUT)
print("saved", OUT)
