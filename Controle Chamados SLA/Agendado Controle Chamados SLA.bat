@echo off
rem Execucao automatica (Agendador de Tarefas): roda sem abrir o Excel e grava log.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if not exist "saida" mkdir "saida"
echo ===== %date% %time% >> "saida\log_agendado.txt"
"C:\Users\mateus.ferreira\AppData\Local\Programs\Python\Python314\python.exe" controle_chamados_sla.py >> "saida\log_agendado.txt" 2>&1
