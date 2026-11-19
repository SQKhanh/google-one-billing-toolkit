@echo off
chcp 65001 >nul
title Pro +6 Months (Backup Offer)
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   Google AI Pro 5TB - Backup +6 Months (6months-eft-ss-2026)
echo   Optional extra stack after Steps 1-3 succeed
echo ============================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ultra0.py --account "current@device" --no-add --force --stack --plan pro6c
) else (
    python ultra0.py --account "current@device" --no-add --force --stack --plan pro6c
)
echo.
pause
