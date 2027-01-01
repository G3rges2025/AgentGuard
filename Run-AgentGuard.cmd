@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if defined AGENTGUARD_HOME goto configured
set "LAB=%~dp0"
if exist "%LAB%.venv\Scripts\python.exe" if exist "%LAB%.local\risk.pt" goto choose
set "LAB=%USERPROFILE%\Downloads\AgentGuard\AgentGuard\"
if not exist "%LAB%.venv\Scripts\python.exe" goto browser
if not exist "%LAB%.local\risk.pt" goto browser
echo Found an earlier AgentGuard environment in your Downloads folder.
echo Choose Q or C only if this is your trusted local installation.
goto choose
:configured
set "LAB=%AGENTGUARD_HOME%\"
if not exist "%LAB%.venv\Scripts\python.exe" goto browser
if not exist "%LAB%.local\risk.pt" goto browser
:choose
set "DEVICE=auto"
choice /c QCB /n /m "[Q] Qwen GPU + CPU (auto)    [C] Qwen CPU only    [B] Browser model   "
if errorlevel 3 goto browser
if not errorlevel 1 goto browser
if errorlevel 2 set "DEVICE=cpu"
:launch
"%LAB%.venv\Scripts\python.exe" -B serve.py --local "%LAB%.local" --backend %DEVICE% --open
if not errorlevel 1 exit /b 0
echo The Python process stopped. Check LOCAL_SETUP.md for the local model requirements.
pause
exit /b 1
:browser
echo Opening the offline browser classifier.
start "" "%~dp0index.html"
exit /b 0
