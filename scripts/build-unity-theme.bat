@echo off
setlocal
set "THEME=%~1"
if "%THEME%"=="" set "THEME=dao_q"
set "ORIENT=%~2"
if "%ORIENT%"=="" set "ORIENT=both"
set "TARGET=%~3"
if "%TARGET%"=="" set "TARGET=WebGL"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build-unity-theme.ps1" -GameTheme "%THEME%" -Orientation "%ORIENT%" -Target "%TARGET%"
exit /b %ERRORLEVEL%
