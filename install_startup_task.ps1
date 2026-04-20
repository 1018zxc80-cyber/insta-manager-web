$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = "C:\Users\1018z\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$taskName = "InstaManagerWeb"
$arguments = "web_app.py --host 0.0.0.0 --port 8080"

if (-not (Test-Path $pythonExe)) {
    throw "Python 실행 파일을 찾을 수 없습니다: $pythonExe"
}

$action = New-ScheduledTaskAction -Execute $pythonExe -Argument $arguments -WorkingDirectory $projectRoot
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -RunLevel Highest -LogonType Interactive

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
Write-Host "작업 스케줄러에 '$taskName' 등록 완료"
Write-Host "서버 PC 재부팅 후에도 웹 앱이 자동 시작됩니다."
