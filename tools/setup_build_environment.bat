@echo off
setlocal EnableDelayedExpansion
TITLE Hayday-Bot-Pro - Build Tools Setup

:: Check for administrative privileges
net session >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [i] Requesting Administrator privileges to install Visual Studio Build Tools...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process cmd.exe -ArgumentList '/c \"\"%~dp0tools\setup_build_environment.bat\"\"' -Verb RunAs"
    exit /b 0
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup_build_environment.ps1"

pause
