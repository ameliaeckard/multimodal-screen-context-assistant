REM -------------------------
REM Last Edited by: Amelia on 11/30/2026
REM Launches Iris on Windows. It is a convenience wrapper for the Python entry point.
REM -------------------------
@echo off
cd /d "%~dp0"
py desktop.py
if errorlevel 1 pause
