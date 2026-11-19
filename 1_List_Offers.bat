@echo off
chcp 65001 >nul
title List Pro 5TB Offers (Read-Only)
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   List all Google AI Pro (5 TB) offers (NO purchase)
echo ============================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ultra0.py --account "current@device" --no-add --force --list --plan pro12
) else (
    python ultra0.py --account "current@device" --no-add --force --list --plan pro12
)
echo.
pause
