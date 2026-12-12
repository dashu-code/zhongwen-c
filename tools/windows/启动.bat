@echo off
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py -3"
%PY% "%~dpn0.py"
if errorlevel 1 pause
