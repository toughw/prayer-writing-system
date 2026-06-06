"""기도문 작성 지원시스템 — FastAPI 백엔드"""
import os
import asyncio
from pathlib import Path

# .env 파일 자동 로드
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from utils.prayer_generator import generate_prayer, stream_prayer
from utils.search import search_keyword
from utils.file_export import export_file

# ─── 앱 설정 ─────────────────────────────────────────────────────────────────
# 개발 모드: __file__ 기준 / exe 모드: APP_BASE_DIR 환경변수 기준
BASE_DIR = Path(os.environ.get("APP_BASE_DIR", str(Path(__file__).parent)))
app = FastAPI(title="기도문 작성 지원시스템", version="1.0.0")

_static_dir = BASE_DIR / "static"
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")


# ─── 스키마 ──────────────────────────────────────────────────────────────────
class PrayerRequest(BaseModel):
    tab:   str          # "1부예배" | "새가족부"
    who:   str = ""     # 누가
    when:  str = ""     # 언제
    what:  str = ""     # 무엇을
    why:   str = ""     # 왜
    how:   str = ""     # 어떻게
    extra: str = ""     # 추가 사항


class SearchRequest(BaseModel):
    keyword: str


class ExportRequest(BaseModel):
    content: dict       # {intro, main, conclusion}
    format:  str        # "pdf" | "docx" | "hwpx"
    tab:     str


# ─── 라우트 ──────────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = BASE_DIR / "templates" / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.post("/api/generate")
async def api_generate(req: PrayerRequest):
    """기도문 생성 (일반 JSON 응답)"""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "ANTHROPIC_API_KEY가 설정되지 않았습니다.")
    try:
        result = await generate_prayer(req.tab, req.who, req.when, req.what, req.why, req.how, req.extra)
        return {"ok": True, "prayer": result}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/generate/stream")
async def api_generate_stream(req: PrayerRequest):
    """기도문 스트리밍 생성 (SSE)"""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "ANTHROPIC_API_KEY가 설정되지 않았습니다.")

    async def event_gen():
        accumulated = ""
        try:
            async for chunk in stream_prayer(req.tab, req.who, req.when, req.what, req.why, req.how, req.extra):
                accumulated += chunk
                yield f"data: {chunk.replace(chr(10), '\\n')}\n\n"
        except Exception as e:
            yield f"event: error\ndata: {e}\n\n"
        yield "event: done\ndata: [DONE]\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/search")
async def api_search(req: SearchRequest):
    """키워드 검색 — 성경 구절 + 백과사전/신학 참고자료"""
    if not req.keyword.strip():
        raise HTTPException(400, "키워드를 입력하세요.")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "ANTHROPIC_API_KEY가 설정되지 않았습니다.")
    try:
        result = await search_keyword(req.keyword.strip())
        return {"ok": True, **result}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/export")
async def api_export(req: ExportRequest):
    """기도문 파일 내보내기 (PDF / DOCX / HWPX)"""
    if not req.content or not req.format or not req.tab:
        raise HTTPException(400, "content, format, tab 이 모두 필요합니다.")
    try:
        loop = asyncio.get_event_loop()
        filepath = await loop.run_in_executor(None, export_file, req.content, req.format, req.tab)
        filename  = os.path.basename(filepath)
        media = {
            "pdf":  "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "hwpx": "application/octet-stream",
        }.get(req.format.lower(), "application/octet-stream")
        return FileResponse(filepath, media_type=media,
                            filename=filename,
                            headers={"Content-Disposition": f'attachment; filename="{filename}"'})
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/api/status")
async def api_status():
    key_set = bool(os.environ.get("ANTHROPIC_API_KEY"))
    naver   = bool(os.environ.get("NAVER_CLIENT_ID"))
    return {"api_key": key_set, "naver": naver}


# ─── 실행 (개발 편의용 — exe는 main.py 사용) ──────────────────────────────────
def _find_free_port(candidates: list[int]) -> int:
    """후보 포트 중 사용 가능한 첫 번째 포트를 반환한다."""
    import socket
    for port in candidates:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("", port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"포트 {candidates} 모두 사용 중입니다. 다른 프로그램을 종료 후 다시 시도하세요.")


if __name__ == "__main__":
    import uvicorn
    import webbrowser, threading

    port = _find_free_port([8000, 8080, 8888, 9000, 9090])
    url  = f"http://localhost:{port}"
    print(f"\n✝  기도문 작성 지원시스템 시작")
    print(f"   접속 주소 : {url}\n")

    # 브라우저 자동 오픈 (1초 뒤)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
