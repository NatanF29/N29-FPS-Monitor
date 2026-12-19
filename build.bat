@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    set "PYTHON_EXE=python"
)

if not exist "bin\PresentMon.exe" (
    echo [N29 FPS Monitor] Baixando Intel PresentMon oficial para bin\PresentMon.exe...
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/GameTechDev/PresentMon/releases/download/v2.6.1/PresentMon-2.6.1-x64.exe' -OutFile 'bin\PresentMon.exe'"
)

if not exist "bin\PawnIO_setup.exe" (
    echo [N29 FPS Monitor] Baixando PawnIO_setup.exe oficial para bin\PawnIO_setup.exe...
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/namazso/PawnIO.Setup/releases/latest/download/PawnIO_setup.exe' -OutFile 'bin\PawnIO_setup.exe'"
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
    --uac-admin ^
    --name "N29 FPS Monitor" ^
    --icon=assets/icon.ico ^
    --paths src ^
    --add-data "assets/icon.ico;assets" ^
    --add-binary "bin/PresentMon.exe;bin" ^
    --add-binary "bin/PawnIO_setup.exe;bin" ^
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
