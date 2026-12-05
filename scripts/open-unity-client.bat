@echo off
setlocal
for %%I in ("%~dp0..") do set "REPO_ROOT=%%~fI"
set "PROJECT_DIR=%REPO_ROOT%\buyu-client"
set "UNITY_EXE=%UNITY_EDITOR_PATH%"

if not defined UNITY_EXE (
  for %%D in (C D E F G) do (
    if not defined UNITY_EXE if exist "%%D:\u3d\7000.0.0a22\Editor\Unity.exe" set "UNITY_EXE=%%D:\u3d\7000.0.0a22\Editor\Unity.exe"
    if not defined UNITY_EXE if exist "%%D:\Program Files\Unity\Hub\Editor\7000.0.0a22\Editor\Unity.exe" set "UNITY_EXE=%%D:\Program Files\Unity\Hub\Editor\7000.0.0a22\Editor\Unity.exe"
    if not defined UNITY_EXE if exist "%%D:\Unity\Hub\Editor\7000.0.0a22\Editor\Unity.exe" set "UNITY_EXE=%%D:\Unity\Hub\Editor\7000.0.0a22\Editor\Unity.exe"
  )
)

if not defined UNITY_EXE (
  echo [Buyu] Unity 7000.0.0a22 not found automatically.
  echo [Buyu] Set UNITY_EDITOR_PATH or open project in Unity Hub: %PROJECT_DIR%
  pause
  exit /b 1
)

if exist "%PROJECT_DIR%\Temp\UnityLockfile" (
  tasklist /FI "IMAGENAME eq Unity.exe" 2>nul | find /I "Unity.exe" >nul
  if errorlevel 1 del /F /Q "%PROJECT_DIR%\Temp\UnityLockfile" >nul 2>nul
)

echo [Buyu] Launching Unity: "%UNITY_EXE%"
echo [Buyu] Project: "%PROJECT_DIR%"
start "" "%UNITY_EXE%" -projectPath "%PROJECT_DIR%"
endlocal
