"""
기도문 작성 지원시스템 아이콘 생성 스크립트.
실행: python create_icon.py
출력: icon.ico (16·32·48·64·128·256 px 다중 크기)
"""
from PIL import Image, ImageDraw
from pathlib import Path


NAVY   = (26,  35, 126, 255)   # #1a237e
GOLD   = (212, 175,  55, 255)  # 골드
WHITE  = (255, 255, 255, 255)
TRANS  = (0,   0,   0,   0)


def make_frame(size: int) -> Image.Image:
    img  = Image.new("RGBA", (size, size), TRANS)
    draw = ImageDraw.Draw(img)

    # ── 배경 둥근 사각형 ──────────────────────────────────────────────────
    pad    = max(1, size // 12)
    radius = max(2, size // 5)
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=NAVY,
    )

    # ── 십자가 ────────────────────────────────────────────────────────────
    cx   = size // 2
    cy   = size // 2
    arm  = max(2, size // 7)        # 팔 두께

    top_y   = size * 15 // 100      # 세로 상단
    bot_y   = size * 85 // 100      # 세로 하단
    left_x  = size * 20 // 100     # 가로 좌측
    right_x = size * 80 // 100     # 가로 우측
    bar_y   = size * 38 // 100     # 가로대 중심 (전통 비율 — 약간 위)

    # 테두리 (흰색 그림자 효과)
    shadow = max(1, size // 40)
    draw.rectangle(
        [cx - arm // 2 - shadow, top_y - shadow,
         cx + arm // 2 + shadow, bot_y + shadow],
        fill=WHITE,
    )
    draw.rectangle(
        [left_x - shadow, bar_y - arm // 2 - shadow,
         right_x + shadow, bar_y + arm // 2 + shadow],
        fill=WHITE,
    )

    # 금색 십자가 본체
    draw.rectangle([cx - arm // 2, top_y,   cx + arm // 2, bot_y],  fill=GOLD)
    draw.rectangle([left_x,        bar_y - arm // 2,
                    right_x,       bar_y + arm // 2],                fill=GOLD)

    return img


def build_ico(output: Path = Path("icon.ico")):
    sizes  = [256, 128, 64, 48, 32, 16]
    frames = [make_frame(s) for s in sizes]

    frames[0].save(
        output,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[1:],
    )
    print(f"[OK] {output} 생성 완료 ({', '.join(str(s) for s in sizes)} px)")


if __name__ == "__main__":
    build_ico(Path(__file__).parent / "icon.ico")
