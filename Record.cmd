@echo off
cd /d "%~dp0"
if "%~1"=="" (
  python -m research.capture --open
) else (
  python -m research.capture --open --log-dir "%~1"
)
pause
