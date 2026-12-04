@echo off
setlocal
title 00 - Kiem tra va sua moi truong (Pro Trial Stack)
fltmc >nul 2>&1
if not errorlevel 1 goto :elevated
echo   Dang xin quyen Admin - hay bam "Yes" neu UAC hien ra...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>&1
exit /b

:elevated
call "%~dp0_common.bat"
if not errorlevel 1 goto :have_python

echo   [*] Khong tim thay python.exe. Dang thu cai Python 3.12 qua winget ...
where winget >nul 2>&1
if errorlevel 1 goto :no_python
winget install --id Python.Python.3.12 -e --silent --accept-source-agreements --accept-package-agreements
echo.
echo   [i] Cai xong hay dong cua so nay va mo lai 00_Kiem_tra_va_sua_moi_truong.bat.
pause
exit /b 1

:no_python
echo   [X] Khong co winget de tu cai Python.
echo       Hay cai Python 3.12 hoac 3.13 va tich "Add python.exe to PATH",
echo       sau do chay lai file 00 nay.
echo.
pause
exit /b 1

:have_python
"%PYEXE%" "%~dp0env_check.py" --fix --prefetch-frida-server
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%
