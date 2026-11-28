@echo off
REM ============================================================
REM  Chạy Reporting Hub cho cả mạng nội bộ
REM  Người khác truy cập: http://<IP may nay>:8501
REM ============================================================
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [LOI] Chua cai moi truong. Chay setup.bat truoc.
    pause
    exit /b 1
)

echo Dia chi IP cua may nay (gui cho dong nghiep: http://IP:8501):
setlocal enabledelayedexpansion
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    set "ip=%%a"
    set "ip=!ip: =!"
    echo    http://!ip!:8501
)
endlocal
echo.

".venv\Scripts\python.exe" -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true
pause
