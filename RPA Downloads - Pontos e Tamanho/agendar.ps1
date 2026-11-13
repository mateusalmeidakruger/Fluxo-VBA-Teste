# Cria a tarefa "AK RPA Base do Dia" no Agendador do Windows: dias úteis às 07:30.
# Roda só com o Mateus logado (o navegador precisa de tela). Para remover:
#   Unregister-ScheduledTask -TaskName "AK RPA Base do Dia" -Confirm:$false
$pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = (Get-Command python).Source
$acao = New-ScheduledTaskAction -Execute $python -Argument "`"$pasta\rpa.py`"" -WorkingDirectory $pasta
$quando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 07:30
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
$quem = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName "AK RPA Base do Dia" -Action $acao -Trigger $quando -Settings $ajustes -Principal $quem -Description "Baixa Portal AK + FVE AK (Santander) para Central\Entrada" -Force
