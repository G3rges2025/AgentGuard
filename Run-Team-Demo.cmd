@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
echo AgentGuard team presentation
echo The browser runs the four built-in examples locally.
echo Choose Sync demo, then Join private demo in each browser to share the example number via GitHub.
echo Each participant needs GitHub CLI signed in to their own account with access to the private repo.
echo Leave this window open. Press Ctrl+C here to stop.
python -B -S serve.py --team --open
if errorlevel 1 pause
