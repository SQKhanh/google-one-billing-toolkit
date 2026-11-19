@echo off
chcp 65001 >nul
title Pro +6 Months - Step 2
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   Google AI Pro 5TB - Stack +6 Months (Step 2)
echo   Run ONLY after Step 1 succeeded (total becomes 18 months)
echo   Uses subscription upgrade (old purchaseToken + CHARGE_FULL_PRICE)
echo   so remaining trial time is converted and added to the next billing date.
echo ============================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ultra0.py --account "current@device" --no-add --force --stack --plan pro6
) else (
    python ultra0.py --account "current@device" --no-add --force --stack --plan pro6
)
echo.
pause
