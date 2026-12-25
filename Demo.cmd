@echo off
cd /d "%~dp0"
python -m research.demo --open
if errorlevel 1 pause
