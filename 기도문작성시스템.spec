# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller 스펙 파일 — 기도문 작성 지원시스템 (단일 exe)
빌드: pyinstaller 기도문작성시스템.spec
"""

block_cipher = None

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[
        ("templates",  "templates"),
        ("static",     "static"),
        ("scripts",    "scripts"),
    ],
    hiddenimports=[
        # uvicorn
        "uvicorn",
        "uvicorn.main",
        "uvicorn.config",
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.loops.asyncio",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        # fastapi / starlette
        "fastapi",
        "fastapi.routing",
        "starlette",
        "starlette.routing",
        "starlette.staticfiles",
        "starlette.responses",
        "starlette.middleware",
        "starlette.middleware.cors",
        # pydantic
        "pydantic",
        "pydantic.v1",
        # httpx / anyio
        "httpx",
        "anyio",
        "anyio._backends._asyncio",
        "anyio._backends._trio",
        # anthropic
        "anthropic",
        "anthropic.types",
        # python-dotenv
        "dotenv",
        # reportlab
        "reportlab",
        "reportlab.pdfbase",
        "reportlab.pdfbase.pdfmetrics",
        "reportlab.pdfbase.ttfonts",
        "reportlab.platypus",
        "reportlab.lib.pagesizes",
        "reportlab.lib.styles",
        "reportlab.lib.units",
        # python-docx
        "docx",
        "docx.shared",
        "docx.enum.text",
        # pillow (아이콘용)
        "PIL",
        "PIL.Image",
        # misc
        "email.mime.multipart",
        "multipart",
        "h11",
        "sniffio",
        "distro",
        "jiter",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "scipy"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ── 단일 exe (onefile) ── 모든 바이너리·데이터를 exe 안에 포함
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,      # 바이너리 포함 (onefile)
    a.zipfiles,
    a.datas,         # 데이터 포함 (onefile)
    [],
    name="기도문작성시스템",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX 압축은 일부 백신에서 오탐 유발
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,      # 콘솔 창 숨김 (백그라운드 실행)
    disable_windowed_traceback=False,
    icon="기도문 작성.ico",
)
# COLLECT 단계 없음 → 단일 exe 생성
