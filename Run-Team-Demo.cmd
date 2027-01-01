@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
echo AgentGuard - public research demo
echo Cross-computer sharing is unavailable in the public release.
echo To link two windows, open the same file twice and use Sync demo in both.
start "" "%~dp0index.html"
