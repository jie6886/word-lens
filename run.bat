@echo off
rem Launch Word Lens on Windows without a console window
where pythonw >nul 2>nul
if errorlevel 1 goto use_python
start "" pythonw "%~dp0app.py"
goto :eof

:use_python
start "" python "%~dp0app.py"
