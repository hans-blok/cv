# Stopt alles wat op poort 8000 luistert, genereert PDF en DOCX opnieuw (build.ps1)
# en start daarna de MkDocs-preview op poort 8000.
#
# Usage: .\rebuild-serve.ps1

$ErrorActionPreference = "Stop"
$port = 8000

Write-Host "1/3 Processen op poort $port stoppen..." -ForegroundColor Cyan
$pids = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique
foreach ($procId in $pids) {
    if ($procId -gt 0) {
        Write-Host "   Stop proces $procId" -ForegroundColor Yellow
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    }
}
if (-not $pids) { Write-Host "   Niets actief op poort $port." }

Write-Host "2/3 PDF en DOCX opnieuw genereren..." -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "build.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "3/3 Pagina serveren op http://127.0.0.1:$port ..." -ForegroundColor Cyan
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $venvPython -m mkdocs serve --dev-addr "127.0.0.1:$port"
