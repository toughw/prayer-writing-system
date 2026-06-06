"""
hwpx_styles.py
--------------
스타일(제목/본문/강조/인용 등)을 지원하는 HWPX 빌더.

사용법:
    from hwpx_styles import StyledHwpxBuilder, Style

    doc = StyledHwpxBuilder(title="스타일 문서")
    doc.add("제1장 개요", style=Style.HEADING1)
    doc.add("1.1 배경", style=Style.HEADING2)
    doc.add("본문 내용입니다.", style=Style.BODY)
    doc.add("중요 항목", style=Style.EMPHASIS)
    doc.add("※ 참고: 인용 텍스트", style=Style.QUOTE)
    doc.add_list(["항목 1", "항목 2", "항목 3"])
    doc.add_table([["구분", "내용"], ["항목A", "설명A"]], has_header=True)
    doc.save("output.hwpx")

스타일 목록:
    HEADING1    제목 1 (크고 굵음)
    HEADING2    제목 2 (중간)
    HEADING3    제목 3 (소제목)
    BODY        본문 (기본)
    EMPHASIS    강조 (굵게)
    QUOTE       인용 (이탤릭 + 들여쓰기)
    CAPTION     캡션 (작고 회색)
    CODE        코드 (고정폭)
    BLANK       빈 줄
"""

import zipfile
import os
from datetime import datetime
from enum import Enum

# ─── 스타일 열거형 ────────────────────────────────────────────────

class Style(Enum):
    HEADING1  = "heading1"
    HEADING2  = "heading2"
    HEADING3  = "heading3"
    BODY      = "body"
    EMPHASIS  = "emphasis"
    QUOTE     = "quote"
    CAPTION   = "caption"
    CODE      = "code"
    BLANK     = "blank"


# ─── 스타일 → CharShape / ParaShape 매핑 ─────────────────────────
# CharShape ID 정의 (header.xml 에서 Id 로 참조)
CHAR_SHAPES = {
    "body":     {"id": "0",  "size": 1000, "bold": 0, "italic": 0, "color": (0,0,0),       "font": "함초롬바탕"},
    "bold":     {"id": "1",  "size": 1000, "bold": 1, "italic": 0, "color": (0,0,0),       "font": "함초롬돋움"},
    "h1":       {"id": "2",  "size": 1600, "bold": 1, "italic": 0, "color": (0,70,127),    "font": "함초롬돋움"},
    "h2":       {"id": "3",  "size": 1300, "bold": 1, "italic": 0, "color": (31,73,125),   "font": "함초롬돋움"},
    "h3":       {"id": "4",  "size": 1100, "bold": 1, "italic": 0, "color": (54,95,145),   "font": "함초롬돋움"},
    "quote":    {"id": "5",  "size": 950,  "bold": 0, "italic": 1, "color": (89,89,89),    "font": "함초롬바탕"},
    "caption":  {"id": "6",  "size": 850,  "bold": 0, "italic": 0, "color": (128,128,128), "font": "함초롬바탕"},
    "code":     {"id": "7",  "size": 950,  "bold": 0, "italic": 0, "color": (0,0,0),       "font": "Courier New"},
    "bullet":   {"id": "8",  "size": 1000, "bold": 0, "italic": 0, "color": (0,0,0),       "font": "함초롬바탕"},
}

# ParaShape ID 정의
PARA_SHAPES = {
    "body":    {"id": "0", "align": "JUSTIFY", "indent": 0,    "left": 0,   "space_before": 0,   "space_after": 0,   "linespace": 160},
    "h1":      {"id": "1", "align": "LEFT",    "indent": 0,    "left": 0,   "space_before": 600, "space_after": 300, "linespace": 160},
    "h2":      {"id": "2", "align": "LEFT",    "indent": 0,    "left": 0,   "space_before": 400, "space_after": 200, "linespace": 160},
    "h3":      {"id": "3", "align": "LEFT",    "indent": 0,    "left": 0,   "space_before": 200, "space_after": 100, "linespace": 160},
    "quote":   {"id": "4", "align": "JUSTIFY", "indent": 1000, "left": 1000,"space_before": 200, "space_after": 200, "linespace": 160},
    "caption": {"id": "5", "align": "CENTER",  "indent": 0,    "left": 0,   "space_before": 100, "space_after": 100, "linespace": 140},
    "code":    {"id": "6", "align": "LEFT",    "indent": 500,  "left": 500, "space_before": 100, "space_after": 100, "linespace": 140},
    "bullet":  {"id": "7", "align": "LEFT",    "indent": -500, "left": 1000,"space_before": 0,   "space_after": 0,   "linespace": 160},
    "center":  {"id": "8", "align": "CENTER",  "indent": 0,    "left": 0,   "space_before": 0,   "space_after": 0,   "linespace": 160},
}

STYLE_MAP = {
    Style.HEADING1:  ("h1",    "h1"),
    Style.HEADING2:  ("h2",    "h2"),
    Style.HEADING3:  ("h3",    "h3"),
    Style.BODY:      ("body",  "body"),
    Style.EMPHASIS:  ("bold",  "body"),
    Style.QUOTE:     ("quote", "quote"),
    Style.CAPTION:   ("caption","caption"),
    Style.CODE:      ("code",  "code"),
    Style.BLANK:     ("body",  "body"),
}


def _escape(text: str) -> str:
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


# ─── header.xml 동적 생성 ────────────────────────────────────────

def _build_header_xml(title: str) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<hh:HEAD xmlns:hh="http://www.hancom.co.kr/hwpml/2012/HWPMLHead" version="1.2">',
        f'  <hh:DOCSUMNINFO><hh:TITLE>{_escape(title)}</hh:TITLE></hh:DOCSUMNINFO>',
    ]

    for key, cs in CHAR_SHAPES.items():
        r, g, b = cs["color"]
        lines += [
            f'  <hh:CHARSHAPE Id="{cs["id"]}">',
            f'    <hh:HEIGHT>{cs["size"]}</hh:HEIGHT>',
            f'    <hh:BOLD>{cs["bold"]}</hh:BOLD>',
            f'    <hh:ITALIC>{cs["italic"]}</hh:ITALIC>',
            f'    <hh:TEXTCOLOR R="{r}" G="{g}" B="{b}"/>',
            f'    <hh:FACE Lang="HANGUL" Name="{cs["font"]}"/>',
            f'    <hh:FACE Lang="LATIN" Name="{cs["font"]}"/>',
            f'  </hh:CHARSHAPE>',
        ]

    for key, ps in PARA_SHAPES.items():
        lines += [
            f'  <hh:PARASHAPE Id="{ps["id"]}">',
            f'    <hh:ALIGN>{ps["align"]}</hh:ALIGN>',
            f'    <hh:INDENT>{ps["indent"]}</hh:INDENT>',
            f'    <hh:LEFTMARGIN>{ps["left"]}</hh:LEFTMARGIN>',
            f'    <hh:SPACEABOVE>{ps["space_before"]}</hh:SPACEABOVE>',
            f'    <hh:SPACEBELOW>{ps["space_after"]}</hh:SPACEBELOW>',
            f'    <hh:LINESPACING Type="RATIO" Value="{ps["linespace"]}"/>',
            f'  </hh:PARASHAPE>',
        ]

    lines.append('</hh:HEAD>')
    return '\n'.join(lines)


# ─── 단락 XML ────────────────────────────────────────────────────

def _para_xml(text: str, char_key: str, para_key: str) -> str:
    cid = CHAR_SHAPES[char_key]["id"]
    pid = PARA_SHAPES[para_key]["id"]
    escaped = _escape(text)
    return (
        f'  <hml:P parashapeId="{pid}" styleId="0">\n'
        f'    <hml:LINESEGARRAY/>\n'
        f'    <hml:T charShapeId="{cid}">{escaped}</hml:T>\n'
        f'  </hml:P>\n'
    )


def _table_xml(rows: list[list[str]], has_header: bool = False) -> str:
    lines = ['  <hml:TABLE>\n']
    for r_idx, row in enumerate(rows):
        lines.append('    <hml:TR>\n')
        for cell in row:
            char_key = "bold" if (has_header and r_idx == 0) else "body"
            cid = CHAR_SHAPES[char_key]["id"]
            pid = PARA_SHAPES["body"]["id"]
            escaped = _escape(str(cell))
            lines.append(
                f'      <hml:TC>\n'
                f'        <hml:P parashapeId="{pid}" styleId="0">'
                f'<hml:T charShapeId="{cid}">{escaped}</hml:T></hml:P>\n'
                f'      </hml:TC>\n'
            )
        lines.append('    </hml:TR>\n')
    lines.append('  </hml:TABLE>\n')
    return ''.join(lines)


# ─── 메인 클래스 ──────────────────────────────────────────────────

class StyledHwpxBuilder:
    def __init__(self, title: str = "문서"):
        self.title = title
        self._body: list[str] = []

    def add(self, text: str, style: Style = Style.BODY) -> "StyledHwpxBuilder":
        """텍스트 단락 추가. 줄바꿈(\n) 포함 시 여러 단락으로 분리."""
        if style == Style.BLANK or text == "":
            char_key, para_key = "body", "body"
            self._body.append(_para_xml("", char_key, para_key))
            return self

        char_key, para_key = STYLE_MAP[style]
        for line in text.split('\n'):
            self._body.append(_para_xml(line, char_key, para_key))
        return self

    def add_list(
        self,
        items: list[str],
        bullet: str = "•",
        ordered: bool = False,
    ) -> "StyledHwpxBuilder":
        """글머리 기호 / 번호 목록 추가"""
        for i, item in enumerate(items):
            prefix = f"{i+1}. " if ordered else f"{bullet} "
            cid = CHAR_SHAPES["bullet"]["id"]
            pid = PARA_SHAPES["bullet"]["id"]
            escaped = _escape(prefix + item)
            self._body.append(
                f'  <hml:P parashapeId="{pid}" styleId="0">\n'
                f'    <hml:LINESEGARRAY/>\n'
                f'    <hml:T charShapeId="{cid}">{escaped}</hml:T>\n'
                f'  </hml:P>\n'
            )
        return self

    def add_table(
        self,
        rows: list[list],
        has_header: bool = True,
    ) -> "StyledHwpxBuilder":
        """표 추가. has_header=True 이면 첫 행을 굵게 처리."""
        self._body.append(_table_xml(rows, has_header=has_header))
        return self

    def add_divider(self) -> "StyledHwpxBuilder":
        """구분선 역할의 빈 줄 2개"""
        self._body.append(_para_xml("", "body", "body"))
        self._body.append(_para_xml("─" * 40, "caption", "body"))
        self._body.append(_para_xml("", "body", "body"))
        return self

    def save(self, output_path: str) -> str:
        section_body = ''.join(self._body)
        section_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<hml:SEC xmlns:hml="http://www.hancom.co.kr/hwpml/2012/HWPMLBody" id="0">\n'
            + section_body +
            '</hml:SEC>'
        )
        header_xml = _build_header_xml(self.title)
        content_hpf = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0">
  <metadata>
    <dc:title xmlns:dc="http://purl.org/dc/elements/1.1/">{_escape(self.title)}</dc:title>
    <dc:date xmlns:dc="http://purl.org/dc/elements/1.1/">{datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")}</dc:date>
  </metadata>
  <manifest>
    <item id="header" href="header.xml" media-type="application/xml"/>
    <item id="section0" href="section0.xml" media-type="application/xml"/>
  </manifest>
  <spine><itemref idref="section0"/></spine>
</package>"""

        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as z:
            zi = zipfile.ZipInfo("mimetype")
            zi.compress_type = zipfile.ZIP_STORED
            z.writestr(zi, b"application/hwp+zip")
            z.writestr("META-INF/container.xml",
                       '<?xml version="1.0"?><container><rootfiles>'
                       '<rootfile full-path="Contents/content.hpf" '
                       'media-type="application/oebps-package+xml"/>'
                       '</rootfiles></container>'.encode())
            z.writestr("Contents/content.hpf", content_hpf.encode("utf-8"))
            z.writestr("Contents/header.xml", header_xml.encode("utf-8"))
            z.writestr("Contents/section0.xml", section_xml.encode("utf-8"))
            # PrvText 미리보기
            preview = ''.join(
                line.split('<hml:T')[1].split('>')[1].split('<')[0] + '\n'
                for line in section_body.split('\n')
                if '<hml:T' in line
            )
            z.writestr("Preview/PrvText.txt", preview.encode("utf-8"))

        return output_path


# ─── CLI ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    # 샘플 문서 생성
    doc = StyledHwpxBuilder(title="스타일 샘플 문서")
    doc.add("제1장 개요", style=Style.HEADING1)
    doc.add("1.1 배경 및 목적", style=Style.HEADING2)
    doc.add("본 문서는 HWPX 스킬의 스타일 기능을 시연하기 위한 샘플입니다.", style=Style.BODY)
    doc.add_blank = lambda: doc.add("", Style.BLANK)
    doc.add("1.2 주요 기능", style=Style.HEADING2)
    doc.add_list(["텍스트 스타일 (제목, 본문, 강조)", "표 삽입", "목록 생성", "이미지 삽입"])
    doc.add_divider()
    doc.add("제2장 상세 내용", style=Style.HEADING1)
    doc.add("중요: 이 항목은 강조 스타일입니다.", style=Style.EMPHASIS)
    doc.add("※ 참고 문헌: 아래아한글 개발자 문서 (한컴)", style=Style.QUOTE)
    doc.add_table(
        [["구분", "설명", "비고"],
         ["HEADING1", "대제목", "크기 16pt"],
         ["BODY", "본문", "크기 10pt"],
         ["QUOTE", "인용", "이탤릭"]],
        has_header=True
    )
    result = doc.save("/tmp/styled_sample.hwpx")
    print(f"✅ 샘플 저장: {result}")
    print("열기: 아래아한글 또는 LibreOffice Writer")
