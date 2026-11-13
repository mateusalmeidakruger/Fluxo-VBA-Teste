# Horário ativo do Windows Update: 06:00 às 12:00 (o Windows não reinicia para atualizar nesse período).
# Protege a fila do RPA (07:30 até ~11:00). Precisa rodar como administrador.
$chave = 'HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings'
Set-ItemProperty $chave -Name SmartActiveHoursState -Value 0 -Type DWord      # desliga o ajuste automático
Set-ItemProperty $chave -Name ActiveHoursStart -Value 6 -Type DWord
Set-ItemProperty $chave -Name ActiveHoursEnd -Value 12 -Type DWord
Set-ItemProperty $chave -Name UserChoiceActiveHoursStart -Value 6 -Type DWord
Set-ItemProperty $chave -Name UserChoiceActiveHoursEnd -Value 12 -Type DWord
Get-ItemProperty $chave | Select-Object SmartActiveHoursState, ActiveHoursStart, ActiveHoursEnd | Format-List
Read-Host 'Pronto. Enter para fechar'
