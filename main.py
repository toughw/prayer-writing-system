"""
exe 실행 진입점 (PyInstaller용).
개발 시에도 `python main.py` 로 서버를 시작할 수 있다.
"""
import multiprocessing
multiprocessing.freeze_support()   # Windows exe 멀티프로세싱 안전 처리

import sys
import os
import socket
import threading
import webbrowser
from pathlib import Path


# ─── 경로 설정 ────────────────────────────────────────────────────────────────
def _frozen() -> bool:
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


if _frozen():
    BASE_DIR = Path(sys._MEIPASS)           # 임시 압축 해제 디렉토리
    USER_DIR = Path(sys.executable).parent  # exe 옆 (쓰기 가능)
else:
    BASE_DIR = USER_DIR = Path(__file__).parent

# app.py / utils 가 BASE_DIR 안에 있으므로 sys.path 에 추가
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# 경로를 환경변수로 전달 → app.py, file_export.py 가 참조
os.environ["APP_BASE_DIR"] = str(BASE_DIR)
os.environ["APP_USER_DIR"] = str(USER_DIR)

# ─── stdout/stderr 설정 ───────────────────────────────────────────────────────
# console=False(windowed) 모드에서는 sys.stdout/stderr 가 None
# → 로그 파일로 리디렉션하여 오류를 기록할 수 있도록 함
_log_path = USER_DIR / "startup.log"
if sys.stdout is None:
    try:
        _logfile = open(_log_path, "w", encoding="utf-8", buffering=1)
        sys.stdout = _logfile
        sys.stderr = _logfile
    except Exception:
        pass
elif sys.platform == "win32":
    os.system("chcp 65001 > nul 2>&1")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# ─── .env 로드 (exe 옆에 두면 자동 인식) ────────────────────────────────────
_env_path = USER_DIR / ".env"
if _env_path.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(_env_path, override=True)
    except ImportError:
        # 수동 파싱 폴백
        for line in _env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())


# ─── 포트 자동 선택 ──────────────────────────────────────────────────────────
def _find_free_port(candidates: list[int]) -> int:
    for port in candidates:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("", port))
                return port
            except OSError:
                continue
    raise RuntimeError(
        f"포트 {candidates} 모두 사용 중입니다.\n"
        "다른 프로그램을 종료하거나 .env 에 PORT=xxxx 를 설정하세요."
    )


# ─── 오류 팝업 (windowed 모드 전용) ─────────────────────────────────────────
def _show_error(title: str, message: str):
    """콘솔 없는 exe 에서 오류를 MessageBox 로 표시한다."""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
    except Exception:
        pass


# ─── 진입점 ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    candidates = [8000, 8080, 8888, 9000, 9090]
    try:
        custom = int(os.environ.get("PORT", "0"))
        if custom:
            candidates = [custom] + candidates
    except ValueError:
        pass

    try:
        port = _find_free_port(candidates)
    except RuntimeError as exc:
        _show_error("기도문 작성 지원시스템 — 포트 오류", str(exc))
        raise SystemExit(1)

    url = f"http://localhost:{port}"

    # 1.5초 후 브라우저 자동 오픈
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()

    # 동결(frozen) exe 환경에서는 문자열 "app:app" 형식이 동작하지 않음
    # app 객체를 직접 import해서 전달
    try:
        from app import app as fastapi_app
    except Exception as exc:
        import traceback
        msg = traceback.format_exc()
        _log_path.write_text(f"[import error]\n{msg}", encoding="utf-8")
        _show_error(
            "기도문 작성 지원시스템 — 시작 오류",
            f"앱 로드에 실패했습니다.\n{exc}\n\n로그: {_log_path}"
        )
        raise SystemExit(1)

    import uvicorn
    try:
        uvicorn.run(
            fastapi_app,
            host="0.0.0.0",
            port=port,
            reload=False,
            log_level="warning",
        )
    except Exception as exc:
        import traceback
        msg = traceback.format_exc()
        _log_path.write_text(f"[uvicorn error]\n{msg}", encoding="utf-8")
        _show_error(
            "기도문 작성 지원시스템 — 서버 오류",
            f"서버 시작에 실패했습니다.\n{exc}\n\n로그: {_log_path}"
        )
