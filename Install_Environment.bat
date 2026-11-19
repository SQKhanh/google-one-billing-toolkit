@echo off
chcp 65001 >nul
title One-Click Environment Setup
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

echo ============================================================
echo   Google AI Pro - One-Click Environment Setup
echo   - Check Python version
echo   - Install frida 16.5.9
echo   - Locate or download adb
echo   - Connect to MuMu Player and run environment check
echo ============================================================
echo.
pause

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" setup_env.py
) else (
    python setup_env.py
)

echo.
echo ------------------------------------------------------------
echo   Done. If all checks passed, open 2_Step1_Pro_12Months.bat
echo ------------------------------------------------------------
pause
