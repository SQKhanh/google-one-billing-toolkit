@echo off
setlocal
title 02 - Ghep tat ca goi dung thu Google AI Pro ($0.00 hom nay)
fltmc >nul 2>&1
if not errorlevel 1 goto :elevated
echo   Dang xin quyen Admin - hay bam "Yes" neu UAC hien ra...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>&1
exit /b

:elevated
call "%~dp0_common.bat"
if errorlevel 1 goto :fail

echo ============================================================
echo   Google AI Pro - Quet va Ghep goi dung thu mien phi
echo ============================================================
echo   1. Quet toan bo SKU dung thu mien phi (micros == 0)
echo   2. Sap xep tu ngan den dai
echo   3. Mo 1 bang thanh toan Play duy nhat (KHONG tu bam Dang ky)
echo ============================================================
echo.
"%PYEXE%" "%~dp0pro_trials.py" --list-devices
echo.
echo   Bam Enter de tu chon neu chi co 1 thiet bi ROOT (hoac nhap so [1..N] / serial):
set "SERIAL="
set /p "SERIAL=Chon thiet bi: "
echo.
if "%SERIAL%"=="" (
  "%PYEXE%" "%~dp0pro_trials.py" --auto-one-rooted
) else (
  "%PYEXE%" "%~dp0pro_trials.py" --serial %SERIAL%
)
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%

:fail
echo.
echo   [X] Khoi tao moi truong that bai. Hay chay 00_Kiem_tra_va_sua_moi_truong.bat truoc.
echo.
pause
exit /b 1
