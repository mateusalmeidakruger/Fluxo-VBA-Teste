@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Testando o robo do Portal AK (os arquivos ficam em temp_downloads, a Entrada NAO e tocada)...
echo.
python rpa.py portal_ak --sem-entregar
echo.
echo Arquivos baixados:
dir /b temp_downloads
echo.
pause
