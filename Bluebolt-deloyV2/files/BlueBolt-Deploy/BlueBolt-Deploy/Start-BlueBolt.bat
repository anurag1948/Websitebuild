@echo off
title BlueBolt Identity Sentinel
color 1F
:menu
cls
echo ================================================================
echo   BlueBolt Identity Sentinel
echo ================================================================
echo.
echo   1. Deploy BlueBolt on this server  (first-time setup)
echo   2. Generate the report right now   (run collection + report)
echo   3. Open the latest report in your browser
echo   4. Run the Agentic AI advisor      (writes a remediation roadmap)
echo   5. Open the latest roadmap in your browser
echo   6. Open the deployment guide
echo   7. Exit
echo.
set /p choice="Type a number and press Enter: "

if "%choice%"=="1" goto deploy
if "%choice%"=="2" goto runnow
if "%choice%"=="3" goto openreport
if "%choice%"=="4" goto runagent
if "%choice%"=="5" goto openroadmap
if "%choice%"=="6" goto openguide
if "%choice%"=="7" goto end
goto menu

:deploy
echo.
echo Launching Deploy-BlueBolt.ps1 - this needs to run as Administrator.
echo A Windows prompt may ask you to confirm - click Yes.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"%~dp0Deploy-BlueBolt.ps1\"' -Verb RunAs"
pause
goto menu

:runnow
echo.
echo Running a full collection and rebuilding the report now...
if defined BLUEBOLT_ROOT (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "python '%BLUEBOLT_ROOT%\scripts\python\run_all.py'"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "python 'C:\BlueBolt\scripts\python\run_all.py'"
)
pause
goto menu

:openreport
if defined BLUEBOLT_ROOT (
    start "" "%BLUEBOLT_ROOT%\reports\HTML\latest.html"
) else (
    start "" "C:\BlueBolt\reports\HTML\latest.html"
)
goto menu

:runagent
echo.
echo Running the Agentic AI advisor - it will investigate the environment and
echo may take a minute or two while it calls tools and reasons about findings.
if defined BLUEBOLT_ROOT (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "python '%BLUEBOLT_ROOT%\scripts\python\agentic_advisor.py'"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "python 'C:\BlueBolt\scripts\python\agentic_advisor.py'"
)
pause
goto menu

:openroadmap
if defined BLUEBOLT_ROOT (
    start "" "%BLUEBOLT_ROOT%\reports\Roadmap\latest.html"
) else (
    start "" "C:\BlueBolt\reports\Roadmap\latest.html"
)
goto menu

:openguide
start "" "%~dp0DEPLOYMENT-STEPS.md"
goto menu

:end
exit
