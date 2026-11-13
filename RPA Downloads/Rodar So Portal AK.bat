@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem Baixa SO o Portal AK (Producao, Usuarios_Atual, Pendentes, Parcial2, Producao do Mes)
rem e entrega na Central\Entrada. Nao roda Santander, JGK, validador, distribuidor nem fluxos.

rem Trava: se a tarefa agendada estiver rodando, ela esta usando o perfil do Edge.
powershell -NoProfile -Command "if ((Get-ScheduledTask -TaskName 'AK RPA Dia Completo' -ErrorAction SilentlyContinue).State -eq 'Running') { exit 1 }"
if errorlevel 1 (
    echo A tarefa "AK RPA Dia Completo" esta rodando agora e usa o mesmo perfil do Edge.
    echo Espere ela terminar ou pare a tarefa antes de rodar este script.
    pause
    exit /b 1
)

echo Rodando o robo so do Portal AK (entrega na Entrada)...
echo.
python rpa.py portal_ak
set RC=%errorlevel%
echo.
if %RC%==0 (echo SUCESSO.) else (echo FALHOU com codigo %RC%. Veja a pasta logs.)
pause
exit /b %RC%
