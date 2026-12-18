# Cria a tarefa diaria "MesaTrading - exportar MT5" no Agendador de Tarefas do Windows (v1.00).
# Uso (no PowerShell, dentro desta pasta):
#   powershell -ExecutionPolicy Bypass -File .\instalar_tarefa.ps1
#   powershell -ExecutionPolicy Bypass -File .\instalar_tarefa.ps1 -Hora 06:30 -Opcoes '--pasta "G:\Meu Drive\MesaTrading"'
# Para remover: Unregister-ScheduledTask -TaskName "MesaTrading - exportar MT5"
param(
    [string]$Hora = "06:30",
    [string]$Opcoes = ""
)

$pasta = $PSScriptRoot
$bat = Join-Path $pasta "exportar_diario.bat"
if (-not (Test-Path $bat)) { Write-Error "Nao achei $bat"; exit 1 }

$argumento = "/c `"`"$bat`" $Opcoes`""
$acao = New-ScheduledTaskAction -Execute "cmd.exe" -Argument $argumento -WorkingDirectory $pasta
$gatilho = New-ScheduledTaskTrigger -Daily -At $Hora
# StartWhenAvailable: se o PC estava desligado na hora, roda assim que for ligado.
$config = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
          -ExecutionTimeLimit (New-TimeSpan -Hours 6)

Register-ScheduledTask -TaskName "MesaTrading - exportar MT5" -Action $acao -Trigger $gatilho -Settings $config `
    -Description "Exporta precos, operacoes e conta do MetaTrader 5 para a pasta MesaTrading (so leitura)." -Force | Out-Null

Write-Host "Tarefa criada: todo dia as $Hora (ou assim que o PC ligar, se estiver desligado nessa hora)."
Write-Host "Ela roda com o seu usuario e so quando voce estiver logado no Windows (o MT5 precisa da sua sessao)."
Write-Host "Para testar agora: Start-ScheduledTask -TaskName 'MesaTrading - exportar MT5'"
