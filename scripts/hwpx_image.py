"""
hwpx_image.py
-------------
HWPX 문서에 이미지를 삽입하는 유틸리티.

사용법 (API):
    from hwpx_image import HwpxImageInserter

    # 새 문서에 이미지 삽입
    ins = HwpxImageInserter()
    ins.add_paragraph("이미지 삽입 예시")
    ins.add_image("photo.jpg", width_mm=80, caption="그림 1. 예시 이미지")
    ins.add_paragraph("이미지 아래 텍스트")
    ins.save("output.hwpx")

    # 기존 HWPX에 이미지 추가
    ins = HwpxImageInserter.from_hwpx("existing.hwpx")
    ins.add_image("logo.png", width_mm=40)
    ins.save("existing_with_img.hwpx")

지원 포맷: PNG, JPG/JPEG, GIF, BMP, TIFF
"""

import zipfile
import os
import io
import base64
import mimetypes
from pathlib import Path
from datetime import datetime

try:
    from PIL import Image as PILImage
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# ─── 단위 변환 ────────────────────────────────────────────────────
# HWP 내부 단위: 1/100 mm (hwp unit = 0.01 mm)
def mm_to_hwp(mm: float) -> int:
    return int(mm * 100)


# ─── XML 템플릿 (기존 create_hwpx.py 와 공유 가능) ───────────────

MIMETYPE = "application/hwp+zip"

CONTAINER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<container>
  <rootfiles>
    <rootfile full-path="Contents/content.hpf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

CONTENT_HPF_TMPL = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="docId">
  <metadata>
    <dc:title xmlns:dc="http://purl.org/dc/elements/1.1/">{title}</dc:title>
    <dc:date xmlns:dc="http://purl.org/dc/elements/1.1/">{date}</dc:date>
  </metadata>
  <manifest>
    <item id="header" href="header.xml" media-type="application/xml"/>
    <item id="section0" href="section0.xml" media-type="application/xml"/>
    {image_items}
  </manifest>
  <spine>
    <itemref idref="section0"/>
  </spine>
</package>"""

HEADER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<hh:HEAD xmlns:hh="http://www.hancom.co.kr/hwpml/2012/HWPMLHead"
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
  <hh:CHARSHAPE Id="2">
    <hh:HEIGHT>900</hh:HEIGHT>
    <hh:ITALIC>1</hh:ITALIC>
    <hh:TEXTCOLOR R="100" G="100" B="100"/>
    <hh:FACE Lang="HANGUL" Name="함초롬바탕"/>
    <hh:FACE Lang="LATIN" Name="함초롬바탕"/>
  </hh:CHARSHAPE>
  <hh:PARASHAPE Id="0">
    <hh:ALIGN>JUSTIFY</hh:ALIGN>
  </hh:PARASHAPE>
  <hh:PARASHAPE Id="1">
    <hh:ALIGN>CENTER</hh:ALIGN>
  </hh:PARASHAPE>
</hh:HEAD>"""


def _escape(text: str) -> str:
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


# ─── 이미지 정보 추출 ─────────────────────────────────────────────

def get_image_dimensions(img_bytes: bytes) -> tuple[int, int]:
    """(width_px, height_px) 반환. PIL 없으면 (800, 600) 기본값."""
    if HAS_PIL:
        with PILImage.open(io.BytesIO(img_bytes)) as img:
            return img.size
    return (800, 600)


def get_mime_type(filename: str) -> str:
    mt, _ = mimetypes.guess_type(filename)
    return mt or "image/png"


# ─── 이미지 삽입 XML 생성 ─────────────────────────────────────────

def _image_para_xml(bin_id: str, href: str,
                    width_hwp: int, height_hwp: int,
                    caption: str | None = None) -> str:
    """이미지 단락 XML 생성 (인라인 배치)"""
    parts = []

    # 이미지 단락 (가운데 정렬)
    parts.append(
        f'  <hml:P parashapeId="1" styleId="0">\n'
        f'    <hml:LINESEGARRAY/>\n'
        f'    <hml:PICTURE id="{bin_id}" href="{href}"\n'
        f'                 width="{width_hwp}" height="{height_hwp}"\n'
        f'                 posType="INLINE"\n'
        f'                 widthRelTo="PAPER" heightRelTo="PAPER">\n'
        f'    </hml:PICTURE>\n'
        f'  </hml:P>\n'
    )

    # 캡션 (있으면)
    if caption:
        escaped_cap = _escape(caption)
        parts.append(
            f'  <hml:P parashapeId="1" styleId="0">\n'
            f'    <hml:LINESEGARRAY/>\n'
            f'    <hml:T charShapeId="2">{escaped_cap}</hml:T>\n'
            f'  </hml:P>\n'
        )

    return ''.join(parts)


# ─── 메인 클래스 ──────────────────────────────────────────────────

class HwpxImageInserter:
    def __init__(self, title: str = "문서"):
        self.title = title
        self._body_parts: list[str] = []
        self._images: dict[str, bytes] = {}   # bin_filename → bytes
        self._img_counter = 0

    @classmethod
    def from_hwpx(cls, path: str) -> "HwpxImageInserter":
        """기존 HWPX 파일을 로드해서 편집 가능한 인스턴스로 반환"""
        ins = cls()
        try:
            with zipfile.ZipFile(path) as z:
                # 기존 이미지 로드
                for name in z.namelist():
                    if name.startswith("BinData/"):
                        ins._images[os.path.basename(name)] = z.read(name)
                # 기존 섹션 텍스트를 그대로 body_parts에 추가 (raw XML)
                if "Contents/section0.xml" in z.namelist():
                    from xml.etree import ElementTree as ET
                    root = ET.fromstring(z.read("Contents/section0.xml"))
                    for child in root:
                        ins._body_parts.append(ET.tostring(child, encoding="unicode"))
        except zipfile.BadZipFile:
            raise ValueError(f"유효하지 않은 HWPX: {path}")
        return ins

    def add_paragraph(self, text: str, bold: bool = False) -> "HwpxImageInserter":
        char_id = "1" if bold else "0"
        for line in text.split('\n'):
            escaped = _escape(line)
            self._body_parts.append(
                f'  <hml:P parashapeId="0" styleId="0">\n'
                f'    <hml:LINESEGARRAY/>\n'
                f'    <hml:T charShapeId="{char_id}">{escaped}</hml:T>\n'
                f'  </hml:P>\n'
            )
        return self

    def add_image(
        self,
        image_source: str | bytes,
        width_mm: float = 80.0,
        caption: str | None = None,
        filename: str | None = None,
    ) -> "HwpxImageInserter":
        """
        이미지 삽입.

        Args:
            image_source: 파일 경로(str) 또는 bytes
            width_mm: 삽입 너비(mm). 높이는 원본 비율 유지.
            caption: 이미지 아래 캡션 텍스트
            filename: BinData 내 저장 파일명 (자동 생성 가능)
        """
        # bytes 로드
        if isinstance(image_source, str):
            with open(image_source, "rb") as f:
                img_bytes = f.read()
            if filename is None:
                filename = os.path.basename(image_source)
        else:
            img_bytes = image_source
            if filename is None:
                filename = f"image{self._img_counter}.png"

        # 중복 방지
        self._img_counter += 1
        stem, ext = os.path.splitext(filename)
        bin_filename = f"{stem}_{self._img_counter}{ext}"

        self._images[bin_filename] = img_bytes

        # 크기 계산 (비율 유지)
        w_px, h_px = get_image_dimensions(img_bytes)
        aspect = h_px / w_px if w_px > 0 else 1.0
        width_hwp = mm_to_hwp(width_mm)
        height_hwp = int(width_hwp * aspect)

        href = f"BinData/{bin_filename}"
        bin_id = f"img{self._img_counter}"

        xml = _image_para_xml(bin_id, href, width_hwp, height_hwp, caption)
        self._body_parts.append(xml)
        return self

    def add_blank(self) -> "HwpxImageInserter":
        return self.add_paragraph("")

    def save(self, output_path: str) -> str:
        section_body = ''.join(self._body_parts)
        section_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<hml:SEC xmlns:hml="http://www.hancom.co.kr/hwpml/2012/HWPMLBody" id="0">\n'
            + section_body +
            '</hml:SEC>'
        )

        # manifest image items
        image_items = "\n    ".join(
            f'<item id="bindata_{i}" href="BinData/{fname}" '
            f'media-type="{get_mime_type(fname)}"/>'
            for i, fname in enumerate(self._images)
        )

        content_hpf = CONTENT_HPF_TMPL.format(
            title=_escape(self.title),
            date=datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            image_items=image_items,
        )
        header_xml = HEADER_XML.format(title=_escape(self.title))

        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as z:
            zi = zipfile.ZipInfo("mimetype")
            zi.compress_type = zipfile.ZIP_STORED
            z.writestr(zi, MIMETYPE.encode())
            z.writestr("META-INF/container.xml", CONTAINER_XML.encode("utf-8"))
            z.writestr("Contents/content.hpf", content_hpf.encode("utf-8"))
            z.writestr("Contents/header.xml", header_xml.encode("utf-8"))
            z.writestr("Contents/section0.xml", section_xml.encode("utf-8"))
            for fname, data in self._images.items():
                z.writestr(f"BinData/{fname}", data)

        return output_path


# ─── CLI ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="HWPX 이미지 삽입")
    parser.add_argument("--title", default="문서", help="문서 제목")
    parser.add_argument("--text", help="이미지 앞 텍스트")
    parser.add_argument("--image", required=True, help="삽입할 이미지 경로")
    parser.add_argument("--width", type=float, default=80.0, help="이미지 너비(mm)")
    parser.add_argument("--caption", help="이미지 캡션")
    parser.add_argument("--output", required=True, help="출력 .hwpx 경로")
    args = parser.parse_args()

    ins = HwpxImageInserter(title=args.title)
    if args.text:
        ins.add_paragraph(args.text)
    ins.add_image(args.image, width_mm=args.width, caption=args.caption)
    result = ins.save(args.output)
    print(f"✅ 저장 완료: {result}")
