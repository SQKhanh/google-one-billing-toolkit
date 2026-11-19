@echo off
chcp 65001 >nul
title Pro 12 Months - Step 1
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   Google AI Pro 5TB - 12 Months Free Trial (Step 1)
echo   Verify the sheet shows: 12-month free trial ($0 today)
echo   DO NOT confirm if it shows 1 month or charges immediately
echo ============================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ultra0.py --account "current@device" --no-add --force --plan pro12
) else (
    python ultra0.py --account "current@device" --no-add --force --plan pro12
)
echo.
pause
