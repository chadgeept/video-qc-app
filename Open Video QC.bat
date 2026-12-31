@echo off
rem Double-click this file to open Video QC.
set "APP=%USERPROFILE%\venvs\video-qc\Scripts\video-qc.exe"
if exist "%APP%" (
    start "" "%APP%"
) else (
    echo Video QC is not installed yet. Follow the setup steps in README.md first.
    pause
)
