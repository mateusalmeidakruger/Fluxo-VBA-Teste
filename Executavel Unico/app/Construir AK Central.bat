@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Gerando o AK_Central.exe...
py -3.14 build.py
if errorlevel 1 (
  echo.
  echo O build falhou. Veja as mensagens acima.
) else (
  echo.
  echo Pronto. O executavel esta em ..\dist\AK_Central\AK_Central.exe
)
pause
