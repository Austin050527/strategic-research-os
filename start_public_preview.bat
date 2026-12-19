@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==================================================================
echo  Strategic Research OS v4.2 - Instant Public HTTPS Preview Tunnel
echo ==================================================================
echo.

if not exist "tools\cloudflared.exe" (
    echo [1/3] Downloading official Cloudflare Tunnel binary into E-drive tools\...
    mkdir tools 2>nul
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile 'tools\cloudflared.exe'"
    if errorlevel 1 (
        echo [ERROR] Download failed. Please check network or deploy via Dockerfile to Railway/HF Spaces.
        pause
        exit /b 1
    )
)

set /p SROS_ACCESS_CODE="请输入本次临时公网访问口令（直接回车默认 sros2026）: "
if "%SROS_ACCESS_CODE%"=="" set SROS_ACCESS_CODE=sros2026
set SROS_CLOUD_MODE=1
set SROS_V4_PORT=8802

echo.
echo [2/3] Starting SR-OS v4.2 with Access Passcode Gate on http://127.0.0.1:%SROS_V4_PORT% ...
start "SR-OS v4.2 Public Backend" /MIN cmd /c "set SROS_ACCESS_CODE=%SROS_ACCESS_CODE%&& set SROS_CLOUD_MODE=1&& set SROS_V4_PORT=%SROS_V4_PORT%&& python backend\app.py"
timeout /t 3 /nobreak >nul

echo [3/3] Opening Cloudflare Public HTTPS URL (Ctrl+C to close tunnel)...
echo       Share the https://*.trycloudflare.com URL below + passcode [%SROS_ACCESS_CODE%]
echo.
tools\cloudflared.exe tunnel --url http://127.0.0.1:%SROS_V4_PORT%
pause
