@echo off
chcp 65001 >nul
title Check Environment
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   Check Emulator / Root / Frida / Billing Module
echo ============================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ultra0.py --check
) else (
    python ultra0.py --check
)
echo.
pause
