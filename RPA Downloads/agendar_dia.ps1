# Cria a tarefa "AK RPA Dia Completo" (dias úteis 07:30): rpa.py -> buscar_jgk.py -> pos_download.py em fila.
# Desativa (não apaga) as três tarefas antigas, que se atropelavam no perfil do Edge.
# Para voltar ao esquema antigo:
#   Unregister-ScheduledTask -TaskName "AK RPA Dia Completo" -Confirm:$false
#   "AK RPA Base do Dia","AK RPA FVE JGK","AK RPA Pos Download" | % { Enable-ScheduledTask -TaskName $_ }
$pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = (Get-Command python).Source
$acao = New-ScheduledTaskAction -Execute $python -Argument "-B `"$pasta\rodar_dia.py`"" -WorkingDirectory $pasta
$quando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 07:30
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 10) -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
$quem = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName "AK RPA Dia Completo" -Action $acao -Trigger $quando -Settings $ajustes -Principal $quem -Description "Baixa a base do dia, busca o FVE JGK, valida, audita, distribui e gera/envia o Fluxo Supervisores" -Force
foreach ($antiga in "AK RPA Base do Dia", "AK RPA FVE JGK", "AK RPA Pos Download") {
    Disable-ScheduledTask -TaskName $antiga -ErrorAction SilentlyContinue | Out-Null
}
Get-ScheduledTask -TaskName "AK RPA*" | Select-Object TaskName, State
