@echo off
cd /d "%~dp0"
py desktop.py
if errorlevel 1 pause
