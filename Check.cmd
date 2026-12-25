@echo off
cd /d "%~dp0"
python -m pulsesense.live --check --policy fixed1
pause
