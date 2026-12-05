@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

set "REPO_ROOT=%~dp0.."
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
  echo [Buyu] 未自动找到 Unity 7000.0.0a22，请设置环境变量 UNITY_EDITOR_PATH 或通过 Unity Hub 打开：
  echo        %PROJECT_DIR%
  pause
  exit /b 1
)

if exist "%PROJECT_DIR%\Temp\UnityLockfile" (
  tasklist /FI "IMAGENAME eq Unity.exe" 2>nul | find /I "Unity.exe" >nul
  if errorlevel 1 del /F /Q "%PROJECT_DIR%\Temp\UnityLockfile" >nul 2>nul
)

echo [Buyu] 正在打开 Unity 7000.0.0a22 客户端工程：%PROJECT_DIR%
echo [Buyu] 编辑器加载完毕后，打开 Assets\Scenes\BuyuOnlineMain.unity 并点击 Play 即可进入游戏。
start "" "%UNITY_EXE%" -projectPath "%PROJECT_DIR%"
endlocal
