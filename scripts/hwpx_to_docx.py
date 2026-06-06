"""
hwpx_to_docx.py
---------------
HWPX → DOCX 변환기.

사용법 (CLI):
    python hwpx_to_docx.py input.hwpx output.docx
    python hwpx_to_docx.py input.hwpx          # output = input.docx

API:
    from hwpx_to_docx import HwpxToDocx
    converter = HwpxToDocx("input.hwpx")
    converter.convert("output.docx")

변환 범위:
    ✅ 단락·텍스트 (굵게/기울임/밑줄/취소선)
    ✅ 글꼴 크기 (근사값)
    ✅ 단락 정렬 (좌/우/가운데/양쪽)
    ✅ 표 (행/열)
    ✅ 이미지 (BinData 포함 시)
    ⚠️  복잡한 레이아웃(단 나누기, 텍스트박스)은 근사 변환
"""

import zipfile
import re
import io
import sys
import os
from xml.etree import ElementTree as ET
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

# ─── 네임스페이스 ───────────────────────────────────────────────────
NS_BODY = "http://www.hancom.co.kr/hwpml/2012/HWPMLBody"
NS_HEAD = "http://www.hancom.co.kr/hwpml/2012/HWPMLHead"

def _tag(ns, local):
    return f"{{{ns}}}{local}"

# ─── 헤더 파싱 (스타일 맵) ─────────────────────────────────────────

def parse_header(z: zipfile.ZipFile) -> dict:
    """header.xml → charshape/parashape 딕셔너리 반환"""
    char_shapes = {}   # id → {bold, italic, underline, size, color}
    para_shapes = {}   # id → {align}

    if "Contents/header.xml" not in z.namelist():
        return {"char": char_shapes, "para": para_shapes}

    raw = z.read("Contents/header.xml")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return {"char": char_shapes, "para": para_shapes}

    # CharShape
    for cs in root.iter(_tag(NS_HEAD, "CHARSHAPE")):
        cid = cs.get("Id", "0")
        bold_el = cs.find(_tag(NS_HEAD, "BOLD"))
        italic_el = cs.find(_tag(NS_HEAD, "ITALIC"))
        under_el = cs.find(_tag(NS_HEAD, "UNDERLINE"))
        strike_el = cs.find(_tag(NS_HEAD, "STRIKEOUT"))
        height_el = cs.find(_tag(NS_HEAD, "HEIGHT"))
        color_el = cs.find(_tag(NS_HEAD, "TEXTCOLOR"))

        char_shapes[cid] = {
            "bold": (bold_el is not None and bold_el.text == "1"),
            "italic": (italic_el is not None and italic_el.text == "1"),
            "underline": (under_el is not None and under_el.text == "1"),
            "strikethrough": (strike_el is not None and strike_el.text == "1"),
            "size": int(height_el.text) // 100 if height_el is not None else 10,
            "color": (
                (int(color_el.get("R", 0)),
                 int(color_el.get("G", 0)),
                 int(color_el.get("B", 0)))
                if color_el is not None else None
            ),
        }

    # ParaShape
    ALIGN_MAP = {
        "JUSTIFY": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "LEFT":    WD_ALIGN_PARAGRAPH.LEFT,
        "RIGHT":   WD_ALIGN_PARAGRAPH.RIGHT,
        "CENTER":  WD_ALIGN_PARAGRAPH.CENTER,
    }
    for ps in root.iter(_tag(NS_HEAD, "PARASHAPE")):
        pid = ps.get("Id", "0")
        align_el = ps.find(_tag(NS_HEAD, "ALIGN"))
        para_shapes[pid] = {
            "align": ALIGN_MAP.get(align_el.text if align_el is not None else "", WD_ALIGN_PARAGRAPH.LEFT)
        }

    return {"char": char_shapes, "para": para_shapes}


# ─── 섹션 XML 순회 ────────────────────────────────────────────────

def _apply_run_style(run, char_id: str, char_map: dict):
    cs = char_map.get(char_id, char_map.get("0", {}))
    if cs.get("bold"):
        run.bold = True
    if cs.get("italic"):
        run.italic = True
    if cs.get("underline"):
        run.underline = True
    if cs.get("strikethrough"):
        run.font.strike = True
    size = cs.get("size", 10)
    if size > 0:
        run.font.size = Pt(size)
    color = cs.get("color")
    if color:
        run.font.color.rgb = RGBColor(*color)


def _process_paragraph(p_el, doc: Document, char_map: dict, para_map: dict, z: zipfile.ZipFile):
    para_id = p_el.get("parashapeId", "0")
    para_style = para_map.get(para_id, {})

    para = doc.add_paragraph()
    para.alignment = para_style.get("align", WD_ALIGN_PARAGRAPH.LEFT)

    for child in p_el:
        local = child.tag.split("}")[-1] if "}" in child.tag else child.tag

        if local == "T":
            text = child.text or ""
            char_id = child.get("charShapeId", "0")
            run = para.add_run(text)
            _apply_run_style(run, char_id, char_map)

        elif local == "PICTURE":
            href = child.get("href", "")
            _insert_inline_image(href, para, z)

    return para


def _process_table(tbl_el, doc: Document, char_map: dict, para_map: dict, z: zipfile.ZipFile):
    rows = list(tbl_el.iter(_tag(NS_BODY, "TR")))
    if not rows:
        # 네임스페이스 없이 재시도
        rows = [c for c in tbl_el.iter() if c.tag.split("}")[-1] == "TR"]
    if not rows:
        return

    max_cols = max(
        len([c for c in r.iter() if c.tag.split("}")[-1] == "TC"])
        for r in rows
    )
    if max_cols == 0:
        return

    table = doc.add_table(rows=len(rows), cols=max_cols)
    table.style = "Table Grid"

    for r_idx, row_el in enumerate(rows):
        cells = [c for c in row_el.iter() if c.tag.split("}")[-1] == "TC"]
        for c_idx, cell_el in enumerate(cells):
            if c_idx >= max_cols:
                break
            cell = table.cell(r_idx, c_idx)
            cell.text = ""
            para = cell.paragraphs[0]
            for t_el in cell_el.iter():
                if t_el.tag.split("}")[-1] == "T" and t_el.text:
                    char_id = t_el.get("charShapeId", "0")
                    run = para.add_run(t_el.text)
                    _apply_run_style(run, char_id, char_map)


def _insert_inline_image(href: str, para, z: zipfile.ZipFile):
    """BinData 이미지를 단락에 인라인 삽입"""
    candidates = [
        href,
        f"BinData/{os.path.basename(href)}",
        href.lstrip("/"),
    ]
    for candidate in candidates:
        if candidate in z.namelist():
            img_bytes = z.read(candidate)
            img_stream = io.BytesIO(img_bytes)
            try:
                run = para.add_run()
                run.add_picture(img_stream, width=Inches(4))
                return
            except Exception:
                pass


def process_section(sec_xml: bytes, doc: Document, styles: dict, z: zipfile.ZipFile):
    char_map = styles["char"]
    para_map = styles["para"]

    try:
        root = ET.fromstring(sec_xml)
    except ET.ParseError:
        doc.add_paragraph("[섹션 파싱 오류]")
        return

    def recurse(el):
        local = el.tag.split("}")[-1] if "}" in el.tag else el.tag

        if local == "P":
            _process_paragraph(el, doc, char_map, para_map, z)
        elif local == "TABLE":
            _process_table(el, doc, char_map, para_map, z)
        else:
            for child in el:
                recurse(child)

    recurse(root)


# ─── 메인 변환 클래스 ─────────────────────────────────────────────

class HwpxToDocx:
    def __init__(self, hwpx_path: str):
        self.hwpx_path = hwpx_path

    def convert(self, output_path: str | None = None) -> str:
        if output_path is None:
            base = os.path.splitext(self.hwpx_path)[0]
            output_path = base + ".docx"

        try:
            z = zipfile.ZipFile(self.hwpx_path)
        except zipfile.BadZipFile:
            raise ValueError(f"유효하지 않은 HWPX 파일: {self.hwpx_path}")

        with z:
            styles = parse_header(z)
            doc = Document()

            sections = sorted(
                [n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n)]
            )

            if not sections:
                # 폴백: PrvText.txt
                if "Preview/PrvText.txt" in z.namelist():
                    text = z.read("Preview/PrvText.txt").decode("utf-8", errors="ignore")
                    doc.add_paragraph(text)
                else:
                    doc.add_paragraph("[변환할 본문 없음]")
            else:
                for sec_name in sections:
                    process_section(z.read(sec_name), doc, styles, z)

        doc.save(output_path)
        return output_path


# ─── CLI ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python hwpx_to_docx.py <input.hwpx> [output.docx]")
        sys.exit(1)

    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else None

    converter = HwpxToDocx(src)
    result = converter.convert(dst)
    print(f"✅ 변환 완료: {result}")
