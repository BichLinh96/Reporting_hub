@echo off
REM ============================================================
REM  Cài môi trường cho Reporting Hub (chạy 1 lần, hoặc khi requirements.txt thay đổi)
REM  Yêu cầu: đã cài Python 3.12 (tick "Add python.exe to PATH" khi cài)
REM ============================================================
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [LOI] Chua tim thay Python. Cai Python 3.12 tu python.org va tick "Add python.exe to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Dang tao moi truong ao .venv ...
    python -m venv .venv
)

echo Dang cai thu vien ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [LOI] Cai thu vien that bai. Kiem tra ket noi mang / proxy cong ty.
    pause
    exit /b 1
)

echo.
echo === Cai dat xong. Chay run.bat de mo app. ===
pause
