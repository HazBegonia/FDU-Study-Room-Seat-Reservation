<#
.SYNOPSIS
  启动校园资源服务平台的 D、M1、M2、M3 四个后端服务。

.DESCRIPTION
  依次启动 d-common、m1-seat-booking、m2-room-booking、m3-repair。
  日志写入 deploy/dev/logs/，PID 写入 deploy/dev/run/。
  前端需要另外执行：cd web; npm run dev

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File deploy/dev/start-all.ps1
#>

$ErrorActionPreference = 'Stop'

$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$python = Join-Path $root '.venv\Scripts\python.exe'
$logDir = Join-Path $PSScriptRoot 'logs'
$runDir = Join-Path $PSScriptRoot 'run'

if (-not (Test-Path $python)) {
    throw "Python venv not found: $python"
}

New-Item -ItemType Directory -Force -Path $logDir, $runDir | Out-Null

$envNames = @(
    'D_DATABASE_URL', 'D_NOTIFICATION_CHANNEL',
    'D_ENABLE_SCHEDULER', 'D_SCHEDULER_INTERVAL_SECONDS',
    'M1_DATABASE_URL', 'M1_D_BASE_URL', 'M1_D_SERVICE_TOKEN', 'M1_ENABLE_SCHEDULER',
    'M2_DATABASE_URL', 'M2_D_BASE_URL', 'M2_D_SERVICE_TOKEN',
    'M2_M1_BASE_URL', 'M2_M1_SERVICE_TOKEN',
    'M2_ENABLE_SCHEDULER', 'M2_SCHEDULER_INTERVAL_SECONDS',
    'M3_DATABASE_URL', 'M3_D_BASE_URL', 'M3_D_SERVICE_TOKEN',
    'M3_M1_BASE_URL', 'M3_M1_SERVICE_TOKEN',
    'M3_ENABLE_SCHEDULER', 'M3_SCHEDULER_INTERVAL_SECONDS'
)

function Clear-AppEnv {
    foreach ($name in $envNames) {
        Remove-Item -Path "env:$name" -ErrorAction SilentlyContinue
    }
}

function Start-App {
    param(
        [string]$Name,
        [string]$ServiceDir,
        [hashtable]$EnvVars,
        [int]$Port
    )

    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        Write-Host "[$Name] port $Port already in use (pid $($listener.OwningProcess)), skip"
        return
    }

    Clear-AppEnv
    foreach ($key in $EnvVars.Keys) {
        Set-Item -Path "env:$key" -Value $EnvVars[$key]
    }

    $outLog = Join-Path $logDir "$Name.log"
    $errLog = Join-Path $logDir "$Name.err.log"
    $process = Start-Process `
        -FilePath $python `
        -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$Port") `
        -WorkingDirectory $ServiceDir `
        -RedirectStandardOutput $outLog `
        -RedirectStandardError $errLog `
        -WindowStyle Hidden `
        -PassThru

    Set-Content -Path (Join-Path $runDir "$Name.pid") -Value $process.Id
    Write-Host "[$Name] started pid=$($process.Id), log=$outLog"
}

function Wait-Healthy {
    param([string]$Name, [int]$Port)

    for ($i = 0; $i -lt 40; $i++) {
        $status = & curl.exe -s -o NUL -w "%{http_code}" "http://127.0.0.1:$Port/health" 2>$null
        if ($status -eq '200') {
            $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($listener) {
                Set-Content -Path (Join-Path $runDir "$Name.pid") -Value $listener.OwningProcess
            }
            Write-Host "[$Name] healthy on port $Port"
            return $true
        }
        Start-Sleep -Milliseconds 500
    }
    Write-Warning "[$Name] not healthy on port $Port; check $logDir\$Name.err.log"
    return $false
}

Start-App -Name 'd-common' -ServiceDir (Join-Path $root 'services\d-common') -Port 8000 -EnvVars @{
    D_DATABASE_URL = 'mysql+pymysql://d_user:d_pass@127.0.0.1:3306/campus_d?charset=utf8mb4'
    D_NOTIFICATION_CHANNEL = 'console'
    D_ENABLE_SCHEDULER = 'true'
    D_SCHEDULER_INTERVAL_SECONDS = '5'
}
Wait-Healthy -Name 'd-common' -Port 8000 | Out-Null

Start-App -Name 'm1-seat-booking' -ServiceDir (Join-Path $root 'services\m1-seat-booking') -Port 8001 -EnvVars @{
    M1_DATABASE_URL = 'mysql+pymysql://m1_user:m1_pass@127.0.0.1:3306/campus_m1?charset=utf8mb4'
    M1_D_BASE_URL = 'http://127.0.0.1:8000'
    M1_D_SERVICE_TOKEN = 'dev-m1-token'
    M1_ENABLE_SCHEDULER = 'true'
}
Wait-Healthy -Name 'm1-seat-booking' -Port 8001 | Out-Null

Start-App -Name 'm2-room-booking' -ServiceDir (Join-Path $root 'services\m2-room-booking') -Port 8002 -EnvVars @{
    M2_DATABASE_URL = 'mysql+pymysql://m2_user:m2_pass@127.0.0.1:3306/campus_m2?charset=utf8mb4'
    M2_D_BASE_URL = 'http://127.0.0.1:8000'
    M2_D_SERVICE_TOKEN = 'dev-m2-token'
    M2_M1_BASE_URL = 'http://127.0.0.1:8001'
    M2_M1_SERVICE_TOKEN = 'dev-m2-token'
    M2_ENABLE_SCHEDULER = 'true'
    M2_SCHEDULER_INTERVAL_SECONDS = '60'
}
Wait-Healthy -Name 'm2-room-booking' -Port 8002 | Out-Null

Start-App -Name 'm3-repair' -ServiceDir (Join-Path $root 'services\m3-repair') -Port 8003 -EnvVars @{
    M3_DATABASE_URL = 'mysql+pymysql://m3_user:m3_pass@127.0.0.1:3306/campus_m3?charset=utf8mb4'
    M3_D_BASE_URL = 'http://127.0.0.1:8000'
    M3_D_SERVICE_TOKEN = 'dev-m3-token'
    M3_M1_BASE_URL = 'http://127.0.0.1:8001'
    M3_M1_SERVICE_TOKEN = 'dev-m3-token'
    M3_ENABLE_SCHEDULER = 'true'
    M3_SCHEDULER_INTERVAL_SECONDS = '60'
}
Wait-Healthy -Name 'm3-repair' -Port 8003 | Out-Null

Write-Host ''
Write-Host 'Backend services started.'
Write-Host 'Frontend: cd web; npm run dev'
Write-Host 'Logs: deploy/dev/logs'
Write-Host 'Stop: powershell -ExecutionPolicy Bypass -File deploy/dev/stop-all.ps1'
