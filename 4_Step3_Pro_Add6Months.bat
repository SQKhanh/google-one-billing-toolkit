@echo off
chcp 65001 >nul
title Pro +6 Months - Step 3
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   Google AI Pro 5TB - Stack +6 Months (Step 3)
echo   Run after Step 2 succeeded (total becomes 24 months / 2 years)
echo ============================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ultra0.py --account "current@device" --no-add --force --stack --plan pro6b
) else (
    python ultra0.py --account "current@device" --no-add --force --stack --plan pro6b
)
echo.
pause
