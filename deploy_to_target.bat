@echo off
setlocal
set TARGET=ok@192.168.4.26
set ZIP=agv_ws_P1.zip
if not exist "%ZIP%" (
    echo ERROR: %ZIP% not in this folder.
    pause & exit /b 1
)
powershell -ExecutionPolicy Bypass -File "%~dp0deploy_to_target.ps1" -Target %TARGET% -ZipPath "%~dp0%ZIP%" %*
pause
