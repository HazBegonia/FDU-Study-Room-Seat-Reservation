$ErrorActionPreference = 'Stop'

$runDir = Join-Path $PSScriptRoot 'run'

if (-not (Test-Path $runDir)) {
    Write-Host 'No running services found.'
    exit 0
}

Get-ChildItem -Path $runDir -Filter '*.pid' | ForEach-Object {
    $name = $_.BaseName
    $processId = [int](Get-Content $_.FullName)
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if ($process) {
        Stop-Process -Id $processId -Force
        Write-Host "[$name] stopped (pid $processId)"
    } else {
        Write-Host "[$name] not running (pid $processId)"
    }
    Remove-Item $_.FullName -Force
}
