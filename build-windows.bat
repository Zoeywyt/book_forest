@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --paths . --name BookForest book_forest\__main__.py
if errorlevel 1 goto failed
echo EXE: %CD%\dist\BookForest.exe
pause
exit /b 0
:failed
echo Build failed.
pause
exit /b 1
