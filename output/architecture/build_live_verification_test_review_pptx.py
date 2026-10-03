#!/usr/bin/env python3
"""
재사용 템플릿 — python-pptx로 편집가능 아키텍처 다이어그램(단일 슬라이드, 네이티브 도형).
사용법: NODES / EDGES / OUT / TITLE 만 수정 후 `python3 build_pptx_template.py`.
  - shape: 'rrect'(서비스) | 'db'(실린더/DB) | 'cube'(HW/GPU) | 'cloud'(외부 플랫폼)
  - 화살표는 parent.right-center -> child.left-center 자동 라우팅(좌->우 트리 기준)
채워진 예시는 NODES/EDGES/OUT/TITLE 를 대상 시스템 값으로 교체해 사용.
검증: 빌드 후 재오픈해 슬라이드/커넥터(p:cxnSp)/화살촉(a:tailEnd)/경계 확인. soffice 無 → 픽셀렌더 Unknown.
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

FONT = 'Arial'
OUT = 'output/architecture/live-verification-test-review.pptx'
TITLE = 'GapZer0 live Test & Review architecture'

SHAPES = {'rrect': MSO_SHAPE.ROUNDED_RECTANGLE, 'db': MSO_SHAPE.CAN,
          'cube': MSO_SHAPE.CUBE, 'cloud': MSO_SHAPE.CLOUD}

# 색상 팔레트 예시: 서비스 파랑/보라/주황, DB 초록, 보안 분홍, HW 회색, 플랫폼 주황
# key: (label, sub, x, y, w, h, fill_hex, shape)   — 단위 inch, 슬라이드 16:9 = 13.333 x 7.5
NODES = {
    'USER': ('Web user', 'browser', 0.20, 1.50, 1.20, 0.75, 'F3F6FA', 'cloud'),
    'FE': ('Next.js control detail', 'Test & Review tab', 1.65, 1.42, 1.75, 0.92, 'E1F5FF', 'rrect'),
    'API': ('Flask Verification API', 'GET /instance-controls/{id}/verification', 3.70, 1.32, 2.25, 1.12, 'EDE9FE', 'rrect'),
    'SERVICE': ('Response composition', 'definition / cycle / evidence', 6.25, 1.32, 1.92, 1.12, 'F3E8FF', 'rrect'),
    'COLLECT': ('Collector registry', 'control key to collector', 8.48, 1.32, 1.88, 1.12, 'FEF3C7', 'rrect'),
    'AWS': ('AWS', 'S3 · Security Groups · IAM', 10.72, 0.45, 2.30, 0.72, 'FFF7ED', 'cloud'),
    'GRAPH': ('Microsoft Graph', 'MFA · 앱 자격증명', 10.72, 1.40, 2.30, 0.72, 'FFF7ED', 'cloud'),
    'GITHUB': ('GitHub', 'REST API · Actions', 10.72, 2.35, 2.30, 0.72, 'FFF7ED', 'cloud'),
    'WAZUH': ('Wazuh API', 'agent 상태', 10.72, 3.30, 2.30, 0.72, 'FFF7ED', 'cloud'),
    'SCHEDULER': ('Platform scheduler', 'due cycle', 0.20, 4.85, 1.50, 0.90, 'E2E8F0', 'cube'),
    'WORKER': ('Snapshot worker', 'due controls', 2.10, 4.85, 1.60, 0.90, 'DBEAFE', 'cube'),
    'SNAPSHOT': ('Snapshot materializer', 'judgment / SHA-256 / links', 4.10, 4.75, 2.00, 1.10, 'DCFCE7', 'rrect'),
    'DB': ('PostgreSQL', 'run / version / link / audit', 6.55, 4.78, 1.95, 1.05, 'ECFCE7', 'db'),
    'OBJECT': ('Evidence object store', 'private S3 / MinIO JSON', 9.00, 4.78, 2.35, 1.05, 'ECFDF5', 'cloud'),
}
EDGES = [
    ('USER', 'FE'), ('FE', 'API'), ('API', 'SERVICE'), ('SERVICE', 'COLLECT'),
    ('COLLECT', 'AWS'), ('COLLECT', 'GRAPH'), ('COLLECT', 'GITHUB'), ('COLLECT', 'WAZUH'),
    ('SCHEDULER', 'WORKER'), ('WORKER', 'SNAPSHOT'), ('SNAPSHOT', 'DB'), ('SNAPSHOT', 'OBJECT'),
    ('SNAPSHOT', 'COLLECT'),
]  # (parent, child)


def set_run(r, text, size, bold=False, color='222222'):
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = RGBColor.from_string(color)
    r.font.name = FONT
    rPr = r._r.get_or_add_rPr()
    for tag in ('a:latin', 'a:ea', 'a:cs'):  # ea 필수 — 누락 시 한글 tofu 위험
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set('typeface', FONT)


prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank

tb = slide.shapes.add_textbox(Inches(0.4), Inches(0.25), Inches(12.5), Inches(0.6))
p = tb.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
set_run(p.add_run(), TITLE, 24, True, '1A1A1A')

rects = {}
for key, (label, sub, x, y, w, h, fill, shp) in NODES.items():
    sp = slide.shapes.add_shape(SHAPES[shp], Inches(x), Inches(y), Inches(w), Inches(h))
    sp.fill.solid(); sp.fill.fore_color.rgb = RGBColor.from_string(fill)
    sp.line.color.rgb = RGBColor.from_string('9E9E9E'); sp.line.width = Pt(1)
    try:
        sp.shadow.inherit = False
    except Exception:
        pass
    tf = sp.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = tf.paragraphs[0]; pp.alignment = PP_ALIGN.CENTER
    set_run(pp.add_run(), label, 12.5, True, '1A1A1A')
    if sub:
        p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
        set_run(p2.add_run(), sub, 9, False, '555555')
    rects[key] = (x, y, w, h)


def arrow(x1, y1, x2, y2):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = RGBColor.from_string('5A5A5A'); c.line.width = Pt(1.5)
    ln = c._element.spPr.get_or_add_ln()  # 화살촉: ln 얻어 a:tailEnd append
    ln.append(ln.makeelement(qn('a:tailEnd'), {'type': 'triangle', 'w': 'med', 'len': 'med'}))


for a, b in EDGES:  # parent.right-center -> child.left-center (좌->우)
    ax, ay, aw, ah = rects[a]; bx, by, bw, bh = rects[b]
    arrow(ax + aw, ay + ah / 2, bx, by + bh / 2)

import os
os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
prs.save(OUT)
print('saved', OUT)
