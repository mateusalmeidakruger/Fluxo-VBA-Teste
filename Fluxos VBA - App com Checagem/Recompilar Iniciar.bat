@echo off
chcp 65001 >nul
REM Recompila o Iniciar.exe a partir do Fluxo_Planilhas_Web.py (caminhos do mateus.ferreira)
cd /d "%~dp0"
echo Instalando dependencias...
python -m pip install --upgrade pyinstaller flask flask-socketio pandas openpyxl pywin32
if errorlevel 1 goto erro
echo Gerando o executavel...
python -m PyInstaller --noconfirm Iniciar.spec
if errorlevel 1 goto erro
if exist "..\Iniciar.exe" copy /Y "..\Iniciar.exe" "..\Iniciar (versao antiga).exe" >nul
copy /Y "dist\Iniciar.exe" "..\Iniciar.exe" >nul
echo.
echo Pronto! O novo Iniciar.exe esta na pasta Fluxo Planilhas Satanica.
pause
exit /b 0
:erro
echo.
echo Deu erro. Confira se o Python esta instalado (comando: python --version).
pause
exit /b 1
