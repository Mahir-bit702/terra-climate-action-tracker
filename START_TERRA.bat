@echo off
title Terra Setup
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-windows.ps1"
if errorlevel 1 (
  echo.
  echo Setup could not finish. Read the error above, then try again.
  pause
)
