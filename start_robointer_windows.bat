@echo off
cd /d "%~dp0"
echo OSCF Capture Guardian - RoboInter dataset local test
set /p DATASET=RoboInter Annotation_demo_app path: 
python -m pip install -r requirements-robointer.txt || pause
python oscf_capture_guardian.py --dataset "%DATASET%" --list
if errorlevel 1 pause
set /p NAME=Enter exact video key from list: 
python oscf_capture_guardian.py --dataset "%DATASET%" --video-name "%NAME%" --out runs\robointer_episode --serve
if errorlevel 1 pause
