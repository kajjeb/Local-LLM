@echo off
rem stop_rpg_web.bat: stop the hidden play window (start_rpg_web_hidden.pyw).
set PIDFILE=%~dp0rpg_saves\web.pid
if not exist "%PIDFILE%" (echo It is not running. & pause & exit /b)
set /p GAMEPID=<"%PIDFILE%"
taskkill /F /FI "PID eq %GAMEPID%" /FI "IMAGENAME eq python*"
del "%PIDFILE%"
pause
