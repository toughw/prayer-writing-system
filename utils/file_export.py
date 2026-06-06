import os
import sys
from pathlib import Path
from datetime import datetime

# exe 모드: APP_USER_DIR(exe 옆) / 개발 모드: 프로젝트 루트
_project_root = Path(__file__).parent.parent
USER_DIR    = Path(os.environ.get("APP_USER_DIR", str(_project_root)))
EXPORT_DIR  = USER_DIR / "exports"
os.makedirs(EXPORT_DIR, exist_ok=True)


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _sections(content: dict) -> list[tuple[str, str]]:
    return [
        ("도입부", content.get("intro", "")),
        ("본문",   content.get("main", "")),
        ("맺음말", content.get("conclusion", "")),
    ]


# ─── PDF ─────────────────────────────────────────────────────────────────────

def export_pdf(content: dict, tab: str) -> str:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    filepath = os.path.join(EXPORT_DIR, f"{tab}_기도문_{_timestamp()}.pdf")

    # Korean font registration
    font_name = "Helvetica"
    for fp in [
        r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\gulim.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]:
        if os.path.exists(fp):
            try:
                pdfmetrics.registerFont(TTFont("KorFont", fp))
                font_name = "KorFont"
                break
            except Exception:
                pass

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2.5 * cm,
        leftMargin=2.5 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )

    title_s = ParagraphStyle("title", fontName=font_name, fontSize=16,
                              spaceAfter=8, alignment=1, textColor=(0.07, 0.13, 0.47))
    sub_s   = ParagraphStyle("sub",   fontName=font_name, fontSize=10,
                              spaceAfter=16, alignment=1, textColor=(0.4, 0.4, 0.4))
    head_s  = ParagraphStyle("head",  fontName=font_name, fontSize=12,
                              spaceBefore=14, spaceAfter=6, textColor=(0.1, 0.2, 0.6))
    body_s  = ParagraphStyle("body",  fontName=font_name, fontSize=10,
                              leading=20, spaceAfter=4, firstLineIndent=10)

    story = [
        Paragraph(f"[{tab}] 대표기도", title_s),
        Paragraph(datetime.now().strftime("%Y년 %m월 %d일"), sub_s),
        HRFlowable(width="100%", thickness=1, color=(0.07, 0.13, 0.47)),
        Spacer(1, 0.4 * cm),
    ]

    for sec_name, sec_text in _sections(content):
        if not sec_text.strip():
            continue
        story.append(Paragraph(f"[ {sec_name} ]", head_s))
        for line in sec_text.splitlines():
            if line.strip():
                story.append(Paragraph(line.strip(), body_s))
        story.append(Spacer(1, 0.3 * cm))

    doc.build(story)
    return filepath


# ─── DOCX ────────────────────────────────────────────────────────────────────

def export_docx(content: dict, tab: str) -> str:
    from docx import Document
    from docx.shared import Pt, RGBColor, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    filepath = os.path.join(EXPORT_DIR, f"{tab}_기도문_{_timestamp()}.docx")
    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin    = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin   = Cm(3.0)
        section.right_margin  = Cm(3.0)

    # Title
    t = doc.add_heading(f"[{tab}] 대표기도", 0)
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.runs[0].font.color.rgb = RGBColor(0x1A, 0x23, 0x7E)
    t.runs[0].font.name = "맑은 고딕"
    t.runs[0].font.size = Pt(18)

    # Date subtitle
    d = doc.add_paragraph(datetime.now().strftime("%Y년 %m월 %d일"))
    d.alignment = WD_ALIGN_PARAGRAPH.CENTER
    d.runs[0].font.color.rgb = RGBColor(0x88, 0x88, 0x88)
    d.runs[0].font.size = Pt(10)

    doc.add_paragraph()

    for sec_name, sec_text in _sections(content):
        if not sec_text.strip():
            continue
        h = doc.add_heading(f"[ {sec_name} ]", 2)
        h.runs[0].font.color.rgb = RGBColor(0x1A, 0x23, 0x7E)
        h.runs[0].font.name = "맑은 고딕"
        for line in sec_text.splitlines():
            if line.strip():
                p = doc.add_paragraph(line.strip())
                p.runs[0].font.name = "맑은 고딕"
                p.runs[0].font.size = Pt(10.5)
        doc.add_paragraph()

    doc.save(filepath)
    return filepath


# ─── HWPX ────────────────────────────────────────────────────────────────────

def export_hwpx(content: dict, tab: str) -> str:
    filepath = os.path.join(EXPORT_DIR, f"{tab}_기도문_{_timestamp()}.hwpx")

    try:
        # 패키지 임포트 (개발 + exe 양쪽 동작)
        from scripts.hwpx_styles import StyledHwpxBuilder, Style  # type: ignore

        builder = StyledHwpxBuilder(title=f"[{tab}] 대표기도")
        builder.add(f"[{tab}] 대표기도", style=Style.HEADING1)
        builder.add(datetime.now().strftime("%Y년 %m월 %d일"), style=Style.CAPTION)
        builder.add_divider()

        for sec_name, sec_text in _sections(content):
            if not sec_text.strip():
                continue
            builder.add(f"[ {sec_name} ]", style=Style.HEADING2)
            for line in sec_text.splitlines():
                if line.strip():
                    builder.add(line.strip(), style=Style.BODY)

        builder.save(filepath)

    except Exception:
        # Fallback: minimal HWPX via create_hwpx
        try:
            from scripts.create_hwpx import HwpxBuilder  # type: ignore

            hb = HwpxBuilder(title=f"[{tab}] 대표기도")
            hb.add_paragraph(f"[{tab}] 대표기도")
            for sec_name, sec_text in _sections(content):
                if not sec_text.strip():
                    continue
                hb.add_paragraph(f"[ {sec_name} ]")
                for line in sec_text.splitlines():
                    if line.strip():
                        hb.add_paragraph(line.strip())
            hb.save(filepath)

        except Exception:
            # Last resort: plain text inside a minimal ZIP
            _fallback_hwpx(content, tab, filepath)

    return filepath


def _fallback_hwpx(content: dict, tab: str, filepath: str):
    """Minimal valid HWPX as a ZIP containing section0.xml."""
    import zipfile
    from xml.etree import ElementTree as ET

    lines = [f"[{tab}] 대표기도", ""]
    for sec_name, sec_text in _sections(content):
        if not sec_text.strip():
            continue
        lines.append(f"[ {sec_name} ]")
        lines.extend(l.strip() for l in sec_text.splitlines() if l.strip())
        lines.append("")

    NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
    sec = ET.Element(f"{{{NS}}}sec")
    body = ET.SubElement(sec, f"{{{NS}}}body")
    for line in lines:
        p  = ET.SubElement(body, f"{{{NS}}}p")
        pp = ET.SubElement(p,    f"{{{NS}}}pp")
        t  = ET.SubElement(pp,   f"{{{NS}}}t")
        t.text = line

    xml_bytes = b'<?xml version="1.0" encoding="UTF-8"?>' + ET.tostring(sec, encoding="unicode").encode("utf-8")

    with zipfile.ZipFile(filepath, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype",                  "application/hwpml-package+zip")
        z.writestr("Contents/section0.xml",     xml_bytes)
        z.writestr("Preview/PrvText.txt",       "\n".join(lines).encode("utf-8"))


# ─── Dispatcher ──────────────────────────────────────────────────────────────

def export_file(content: dict, fmt: str, tab: str) -> str:
    fmt = fmt.lower()
    if fmt == "pdf":
        return export_pdf(content, tab)
    if fmt == "docx":
        return export_docx(content, tab)
    if fmt == "hwpx":
        return export_hwpx(content, tab)
    raise ValueError(f"지원하지 않는 형식: {fmt}")
