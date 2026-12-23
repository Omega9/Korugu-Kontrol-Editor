@echo off
rem Launch Korugu Kontrol Editor (GUI) from the project folder.
setlocal
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py -3"
%PY% -m korugu_gui --connect %*
if errorlevel 1 pause
