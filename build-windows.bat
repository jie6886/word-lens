@echo off
rem Build a standalone Windows folder (dist\WordLens\WordLens.exe) with PyInstaller
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller PyQt6 readmdict python-lzo
python -m PyInstaller --noconfirm --clean --windowed --name WordLens ^
    --hidden-import readmdict --hidden-import lzo ^
    app.py
echo.
echo Done: dist\WordLens\WordLens.exe
echo (data\ will be created next to WordLens.exe on first run)
pause
