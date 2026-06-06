@echo off
chcp 65001 > nul
echo.
echo ============================================
echo   기도문 작성 지원시스템 — 초기 설정
echo ============================================
echo.

cd /d "%~dp0"

:: .env 파일 생성
if not exist .env (
    echo ANTHROPIC_API_KEY 를 입력하세요.
    echo (https://console.anthropic.com 에서 발급)
    echo.
    set /p APIKEY="API 키: "
    echo ANTHROPIC_API_KEY=%APIKEY%> .env
    echo.
    echo [OK] .env 파일이 생성되었습니다.
) else (
    echo [OK] .env 파일이 이미 존재합니다.
)

echo.
echo 의존성 설치 중...
pip install -r requirements.txt --quiet
echo [OK] 설치 완료

echo.
echo 시스템을 시작합니다...
echo 브라우저에서 http://localhost:8000 을 열어주세요.
echo.
python app.py
pause
