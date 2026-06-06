"""실행 환경(개발 / 패키징된 exe)에 따라 올바른 경로를 반환한다."""
import sys
import os
from pathlib import Path


def _frozen() -> bool:
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def get_base_dir() -> Path:
    """번들된 읽기 전용 리소스 디렉토리 (templates, static, scripts)."""
    if _frozen():
        return Path(sys._MEIPASS)          # --onefile: 임시 압축 해제 디렉토리
    return Path(__file__).parent


def get_user_dir() -> Path:
    """사용자 쓰기 가능 디렉토리 (.env, exports) — 항상 exe 옆."""
    if _frozen():
        return Path(sys.executable).parent  # exe가 위치한 폴더
    return Path(__file__).parent


BASE_DIR = Path(os.environ.get("APP_BASE_DIR", str(get_base_dir())))
USER_DIR = Path(os.environ.get("APP_USER_DIR", str(get_user_dir())))
