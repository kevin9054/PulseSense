@echo off
cd /d "%~dp0"
if "%~1"=="" (
  python -m pulsesense.live
) else (
  python -m pulsesense.live --log-dir "%~1"
)
pause
