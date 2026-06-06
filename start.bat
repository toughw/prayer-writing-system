@echo off
chcp 65001 > nul
echo.
echo ===================================================
echo   기도문 작성 지원시스템 시작
echo   Prayer Writing Support System
echo ===================================================
echo.

cd /d "%~dp0"

:: .env 로드
if exist .env (
    for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
        if not "%%A"=="" if not "%%A:~0,1%"=="#" set "%%A=%%B"
    )
    echo [OK] .env 파일 로드됨
) else (
    echo [WARN] .env 파일 없음 — .env.example 을 .env 로 복사 후 API 키를 입력하세요
)

echo.
echo 브라우저가 자동으로 열립니다. (포트: 8000 → 8080 → 8888 순으로 자동 선택)
echo 종료: Ctrl+C
echo.

python app.py
pause
