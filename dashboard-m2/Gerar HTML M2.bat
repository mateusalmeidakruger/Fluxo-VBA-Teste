@echo off
rem Atualiza o Painel M2 com a Producao do dia: HTMLs (empresa + 1 por equipe) e planilhas Excel por coordenador
cd /d "%~dp0"
python scripts\gerar_dados.py || (echo Falha ao gerar os dados & pause & exit /b 1)
node scripts\gerar_html.mjs || (echo Falha ao gerar os HTMLs & pause & exit /b 1)
node scripts\gerar_planilhas.mjs || (echo Falha ao gerar as planilhas & pause & exit /b 1)
start "" "HTML"
start "" "Planilhas"