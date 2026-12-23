@echo off
rem Run the Korugu CLI from the project folder, e.g.: korugu-cli.bat info
setlocal
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py -3"
%PY% -m korugu %*
if "%~1"=="" pause
