@echo off
cd /d "%~dp0\.."
echo Starting AI Council File Watcher...
python watcher.py --dir "%CD%"
pause
