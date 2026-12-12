@echo off
if "%~1"=="" (
    echo Drag a .zhc file onto this file to compile and run it.
    echo.
    pause
    exit /b
)
set "SOURCE=%~f1"
cd /d "%~dp0..\.."
set "PY=python"
where python >nul 2>nul || set "PY=py -3"
echo Running: %~nx1
echo ------------------------------------------
%PY% zhc.py "%SOURCE%" --运行
echo ------------------------------------------
pause
