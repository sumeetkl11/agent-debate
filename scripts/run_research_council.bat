@echo off
cd /d "%~dp0\.."
set /p PROMPT_TEXT="Enter research question, essay topic, or proposal statement: "
python ai_council.py --mode research --prompt "%PROMPT_TEXT%"
pause
