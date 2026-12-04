@echo off
setlocal
title 07 - Tu kiem tra Offline (Unit test + Compile + APK)
call "%~dp0_common.bat"
if errorlevel 1 goto :fail

echo [1/3] Chay unit test
"%PYEXE%" -m unittest discover -s "%~dp0tests" -v
if errorlevel 1 goto :err

echo.
echo [2/3] Kiem tra cu phap Python
"%PYEXE%" -m py_compile "%~dp0adb_device.py" "%~dp0billing_bridge.py" "%~dp0env_check.py" "%~dp0pro_trials.py"
if errorlevel 1 goto :err
echo       [OK] Ca 4 file Python bien dich sach

echo.
echo [3/3] Kiem tra modules\module_910.apk
"%PYEXE%" -m zipfile -t "%~dp0modules\module_910.apk"
if errorlevel 1 goto :err
echo       [OK] modules\module_910.apk nguyen ven

echo.
echo   [OK] Kiem tra offline dat het!
echo.
pause
exit /b 0

:err
echo.
echo   [X] Kiem tra that bai.
echo.
pause
exit /b 1

:fail
echo.
echo   [X] Khong tim thay Python. Hay chay 00_Kiem_tra_va_sua_moi_truong.bat truoc.
echo.
pause
exit /b 1
