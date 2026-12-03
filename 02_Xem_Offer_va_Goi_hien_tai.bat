@echo off
setlocal
title Plan A - 02 Kiem tra Offer
fltmc >nul 2>&1
if not errorlevel 1 goto :elevated
echo   Dang xin quyen Admin - hay bam "Yes" neu UAC hien ra...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>&1
exit /b

:elevated
call "%~dp0_common.bat"
if errorlevel 1 goto :fail

"%PYEXE%" "%~dp0plan_a_launcher.py" --stage inspect
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%

:fail
echo.
echo   [X] Khoi tao moi truong that bai. Hay chay 01_Kiem_tra_va_sua_moi_truong.bat truoc.
echo.
pause
exit /b 1