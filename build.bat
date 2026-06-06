@echo off
chcp 65001 > nul
echo.
echo ============================================================
echo   기도문 작성 지원시스템 — EXE 빌드
echo ============================================================
echo.

cd /d "%~dp0"

:: 아이콘 생성
echo [1/3] 아이콘 생성 중...
python create_icon.py
if errorlevel 1 ( echo 아이콘 생성 실패 & pause & exit /b 1 )

:: PyInstaller 빌드
echo.
echo [2/3] PyInstaller 빌드 중 (수 분 소요)...
python -m PyInstaller 기도문작성시스템.spec --noconfirm --clean
if errorlevel 1 ( echo 빌드 실패 & pause & exit /b 1 )

:: .env.example 복사
echo.
echo [3/3] 배포 파일 준비 중...
copy /Y .env.example "dist\기도문작성시스템\.env.example" > nul
echo. >> "dist\기도문작성시스템\README.txt"
(
  echo 기도문 작성 지원시스템 — 사용 방법
  echo =====================================
  echo.
  echo 1. .env.example 파일을 .env 로 복사하세요
  echo    copy .env.example .env
  echo.
  echo 2. .env 파일을 메모장으로 열어 API 키를 입력하세요
  echo    ANTHROPIC_API_KEY=sk-ant-...
  echo    (발급처: https://console.anthropic.com)
  echo.
  echo 3. 기도문작성시스템.exe 를 실행하면
  echo    브라우저가 자동으로 열립니다.
  echo.
  echo 4. 포트 충돌 시 자동으로 8000→8080→8888→9000→9090 순 선택
  echo    특정 포트 지정: .env 에 PORT=9999 추가
  echo.
  echo 생성 파일 위치: exports 폴더 (exe 옆에 자동 생성)
) > "dist\기도문작성시스템\README.txt"

echo.
echo ============================================================
echo   빌드 완료!
echo   배포 폴더: dist\기도문작성시스템\
echo ============================================================
echo.
explorer "dist\기도문작성시스템"
pause
