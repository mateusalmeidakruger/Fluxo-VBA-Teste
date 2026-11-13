@echo off
rem Atualiza os dados de M2 com a Producao do dia e abre o painel
cd /d "%~dp0"
python scripts\gerar_dados.py || (echo Falha ao gerar os dados & pause & exit /b 1)
if not exist ".next\BUILD_ID" node node_modules\next\dist\bin\next build
start "" http://localhost:3210
node node_modules\next\dist\bin\next start -p 3210