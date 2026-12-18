@echo off
rem start_rpg_web.bat: start LM Studio's server, then the play window for phones on home Wi-Fi.
rem Put a shortcut to this file in your Startup folder (Win+R, shell:startup) to run it at login.
rem The model is NOT loaded here: LM Studio loads it on the first turn (JIT loading) and
rem unloads it after a quiet time (TTL), so the GPU is free for the other people on Eli.
cd /d "%~dp0.."
where lms >nul 2>&1 && lms server start
py scripts\rpg_web.py --host 0.0.0.0 --model gpt-oss-20b %*
pause
