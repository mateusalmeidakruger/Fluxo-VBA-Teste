@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
python controle_chamados_sla.py %*
if errorlevel 1 (pause & exit /b 1)
for /f "delims=" %%f in ('dir /b /o-d "saida\Chamados_SLA_*.xlsx"') do (start "" "saida\%%f" & goto :fim)
:fim
