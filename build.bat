@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    set "PYTHON_EXE=python"
)

echo [N29 FPS Monitor] Limpando builds anteriores...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "N29 FPS Monitor.spec" del /f /q "N29 FPS Monitor.spec"

echo [N29 FPS Monitor] Empacotando executavel portatil com PyInstaller...
"%PYTHON_EXE%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --noconsole ^
    --name "N29 FPS Monitor" ^
    --icon=assets/icon.ico ^
    --paths src ^
    --add-data "assets/icon.ico;assets" ^
    --collect-all HardwareMonitor ^
    --collect-all pythonnet ^
    --collect-all clr_loader ^
    --collect-all customtkinter ^
    --hidden-import pystray._win32 ^
    --hidden-import PIL._tkinter_finder ^
    --hidden-import pynvml ^
    --hidden-import keyboard ^
    src/main.py

if errorlevel 1 (
    echo [ERRO] Falha ao gerar o executavel!
    exit /b 1
)

echo.
echo [OK] Executavel gerado com sucesso:
dir "dist\N29 FPS Monitor.exe"
endlocal
