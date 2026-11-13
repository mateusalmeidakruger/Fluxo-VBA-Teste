# Cria a tarefa "AK RPA Pos Download" no Agendador do Windows: dias úteis às 07:45.
# Espera a base do dia (até 10:00), valida, audita, distribui e gera/envia o Fluxo Supervisores.
# Roda só com o Mateus logado; acorda o PC se estiver em suspensão. Para remover:
#   Unregister-ScheduledTask -TaskName "AK RPA Pos Download" -Confirm:$false
$pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = (Get-Command python).Source
$acao = New-ScheduledTaskAction -Execute $python -Argument "-B `"$pasta\pos_download.py`"" -WorkingDirectory $pasta
$quando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 07:45
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 6) -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
$quem = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName "AK RPA Pos Download" -Action $acao -Trigger $quando -Settings $ajustes -Principal $quem -Description "Valida, audita, distribui e gera/envia o Fluxo Supervisores (Front Responsivo)" -Force
