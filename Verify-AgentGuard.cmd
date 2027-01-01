@echo off
setlocal
cd /d "%~dp0"
python -B verify_offline.py
if errorlevel 1 echo Verification failed. See the error above.
pause
