@echo off
cd /d "%~dp0"
py -3 -m book_forest
if errorlevel 1 pause
