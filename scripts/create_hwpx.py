"""
create_hwpx.py
--------------
최소 유효 HWPX 파일 생성 유틸리티.

사용법:
    python create_hwpx.py --title "문서 제목" --text "본문 내용" --output output.hwpx
    python create_hwpx.py --input content.txt --output output.hwpx

API:
    from create_hwpx import HwpxBuilder
    b = HwpxBuilder()
    b.add_paragraph("첫 번째 단락")
    b.add_paragraph("두 번째 단락", bold=True)
    b.add_table([["이름", "나이"], ["홍길동", "30"]])
    b.save("output.hwpx")
"""

import zipfile
import os
import io
import argparse
from datetime import datetime

# ─────────────────────────────────────────
# XML 템플릿
# ─────────────────────────────────────────

MIMETYPE = "application/hwp+zip"

CONTAINER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<container>
  <rootfiles>
    <rootfile full-path="Contents/content.hpf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

MANIFEST_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<manifest xmlns="http://www.idpf.org/2007/opf">
  <item id="content" href="Contents/content.hpf" media-type="application/oebps-package+xml"/>
  <item id="header" href="Contents/header.xml" media-type="application/xml"/>
  <item id="section0" href="Contents/section0.xml" media-type="application/xml"/>
</manifest>"""

CONTENT_HPF = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="docId">
  <metadata>
    <dc:title xmlns:dc="http://purl.org/dc/elements/1.1/">{title}</dc:title>
    <dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/"></dc:creator>
    <dc:date xmlns:dc="http://purl.org/dc/elements/1.1/">{date}</dc:date>
  </metadata>
  <manifest>
    <item id="header" href="header.xml" media-type="application/xml"/>
    <item id="section0" href="section0.xml" media-type="application/xml"/>
  </manifest>
  <spine>
    <itemref idref="section0"/>
  </spine>
</package>"""

HEADER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<hh:HEAD xmlns:hh="http://www.hancom.co.kr/hwpml/2012/HWPMLHead"
         xmlns:hp="http://www.hancom.co.kr/hwpml/2012/HWPMLPara"
         xmlns:hc="http://www.hancom.co.kr/hwpml/2012/HWPMLChar"
         version="1.2">
  <hh:DOCSUMNINFO>
    <hh:TITLE>{title}</hh:TITLE>
  </hh:DOCSUMNINFO>
  <hh:CHARSHAPE Id="0">
    <hh:HEIGHT>1000</hh:HEIGHT>
    <hh:TEXTCOLOR R="0" G="0" B="0"/>
    <hh:FACE Lang="HANGUL" Name="함초롬바탕"/>
    <hh:FACE Lang="LATIN" Name="함초롬바탕"/>
  </hh:CHARSHAPE>
  <hh:CHARSHAPE Id="1">
    <hh:HEIGHT>1000</hh:HEIGHT>
    <hh:BOLD>1</hh:BOLD>
    <hh:TEXTCOLOR R="0" G="0" B="0"/>
    <hh:FACE Lang="HANGUL" Name="함초롬돋움"/>
    <hh:FACE Lang="LATIN" Name="함초롬돋움"/>
  </hh:CHARSHAPE>
  <hh:PARASHAPE Id="0">
    <hh:ALIGN>JUSTIFY</hh:ALIGN>
  </hh:PARASHAPE>
</hh:HEAD>"""

SECTION_HEADER = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<hml:SEC xmlns:hml="http://www.hancom.co.kr/hwpml/2012/HWPMLBody"
         xmlns:hp="http://www.hancom.co.kr/hwpml/2012/HWPMLPara"
         xmlns:hc="http://www.hancom.co.kr/hwpml/2012/HWPMLChar"
         id="0">"""

SECTION_FOOTER = """</hml:SEC>"""


def _para_xml(text: str, bold: bool = False, align: str = "JUSTIFY") -> str:
    char_shape = "1" if bold else "0"
    escaped = (text
               .replace("&", "&amp;")
               .replace("<", "&lt;")
               .replace(">", "&gt;")
               .replace('"', "&quot;"))
    return (
        f'  <hml:P parashapeId="0" styleId="0">\n'
        f'    <hml:LINESEGARRAY/>\n'
        f'    <hml:T charShapeId="{char_shape}">{escaped}</hml:T>\n'
        f'  </hml:P>\n'
    )


def _table_xml(rows: list[list[str]]) -> str:
    """rows: [["헤더1","헤더2"], ["데이터1","데이터2"], ...]"""
    lines = ['  <hml:TABLE>\n']
    for row in rows:
        lines.append('    <hml:TR>\n')
        for cell in row:
            escaped = cell.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            lines.append(
                f'      <hml:TC>\n'
                f'        <hml:P parashapeId="0" styleId="0">'
                f'<hml:T charShapeId="0">{escaped}</hml:T></hml:P>\n'
                f'      </hml:TC>\n'
            )
        lines.append('    </hml:TR>\n')
    lines.append('  </hml:TABLE>\n')
    return ''.join(lines)


# ─────────────────────────────────────────
# Builder
# ─────────────────────────────────────────

class HwpxBuilder:
    def __init__(self, title: str = "문서"):
        self.title = title
        self._body_parts: list[str] = []

    def add_paragraph(self, text: str, bold: bool = False) -> "HwpxBuilder":
        """단락 추가. 빈 줄은 text="" 로 추가."""
        for line in text.split('\n'):
            self._body_parts.append(_para_xml(line, bold=bold))
        return self

    def add_table(self, rows: list[list[str]]) -> "HwpxBuilder":
        """표 추가. rows = [헤더행, 데이터행, ...]"""
        self._body_parts.append(_table_xml(rows))
        return self

    def add_blank(self) -> "HwpxBuilder":
        return self.add_paragraph("")

    def build_section_xml(self) -> str:
        body = ''.join(self._body_parts)
        return f"{SECTION_HEADER}\n{body}{SECTION_FOOTER}"

    def save(self, output_path: str) -> str:
        """HWPX 파일 저장. output_path 반환."""
        section_xml = self.build_section_xml()
        header_xml = HEADER_XML.format(title=self.title)
        content_hpf = CONTENT_HPF.format(
            title=self.title,
            date=datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        preview_text = ''.join(
            p.strip() + '\n'
            for p in self._body_parts
            if '<hml:T' in p
        )

        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as z:
            # mimetype은 압축 없이 첫 번째로 저장 (EPUB/HWPX 규약)
            z.writestr(
                zipfile.ZipInfo("mimetype"),
                MIMETYPE.encode()
            )
            z.writestr("META-INF/container.xml", CONTAINER_XML.encode('utf-8'))
            z.writestr("META-INF/manifest.xml", MANIFEST_XML.encode('utf-8'))
            z.writestr("Contents/content.hpf", content_hpf.encode('utf-8'))
            z.writestr("Contents/header.xml", header_xml.encode('utf-8'))
            z.writestr("Contents/section0.xml", section_xml.encode('utf-8'))
            z.writestr("Preview/PrvText.txt", preview_text.encode('utf-8'))

        return output_path


# ─────────────────────────────────────────
# CLI
# ─────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="HWPX 파일 생성기")
    parser.add_argument("--title", default="문서", help="문서 제목")
    parser.add_argument("--text", help="본문 텍스트 (직접 입력)")
    parser.add_argument("--input", help="텍스트 파일 경로")
    parser.add_argument("--output", required=True, help="출력 .hwpx 경로")
    args = parser.parse_args()

    builder = HwpxBuilder(title=args.title)

    if args.input:
        with open(args.input, encoding='utf-8') as f:
            content = f.read()
        builder.add_paragraph(content)
    elif args.text:
        builder.add_paragraph(args.text)
    else:
        builder.add_paragraph("(내용 없음)")

    out = builder.save(args.output)
    print(f"✅ 저장 완료: {out}")


if __name__ == "__main__":
    main()
