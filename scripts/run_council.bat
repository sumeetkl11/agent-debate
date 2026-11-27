@echo off
cd /d "%~dp0\.."
set /p PROMPT_TEXT="Enter problem or prompt for AI Council: "
python ai_council.py --prompt "%PROMPT_TEXT%"
pause
