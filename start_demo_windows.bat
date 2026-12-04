@echo off
cd /d "%~dp0"
echo [OSCF] Installing base dependencies when needed...
python -m pip install -r requirements.txt || pause
python oscf_capture_guardian.py --demo --serve --out demo\run
if errorlevel 1 pause
