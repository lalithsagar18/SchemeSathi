@echo off
rem Starts SchemeSathi on this computer and opens it in Chrome, where voice works.
rem Needs Python 3.12 or newer. To stop it, close the small "SchemeSathi server" window.
cd /d "%~dp0"
start "SchemeSathi server" /min python run.py
ping -n 3 127.0.0.1 >nul
start "" chrome "http://localhost:8765"
