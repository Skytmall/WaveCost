@echo off
chcp 65001 >nul
title WaveCost - Debug Console

cd /d "%~dp0"

echo ========================================
echo WaveCost Debug Console
echo ========================================
echo Project: %CD%
echo Start: %date% %time%
echo ========================================
echo.

set PYTHONUNBUFFERED=1
set PYTHONFAULTHANDLER=1

".venv\Scripts\python.exe" -u -X faulthandler main.py

set "EXIT_CODE=%ERRORLEVEL%"

echo.
echo ========================================
echo Exit Code: %EXIT_CODE%
echo End: %date% %time%
echo ========================================
echo.

pause
