# Cria a tarefa "AK RPA FVE JGK" no Agendador do Windows: dias úteis às 07:40.
# O buscar_jgk.py confere o Outlook Web a cada 5 min até 08:30 e entrega em Central\Entrada.
# Roda só com o Mateus logado (pode estar com a tela bloqueada). Para remover:
#   Unregister-ScheduledTask -TaskName "AK RPA FVE JGK" -Confirm:$false
$pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = (Get-Command python).Source
$acao = New-ScheduledTaskAction -Execute $python -Argument "`"$pasta\buscar_jgk.py`"" -WorkingDirectory $pasta
$quando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 07:40
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
$quem = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName "AK RPA FVE JGK" -Action $acao -Trigger $quando -Settings $ajustes -Principal $quem -Description "Busca o FVE JGK (e-mail da Andressa) no Outlook Web e entrega em Central\Entrada" -Force
