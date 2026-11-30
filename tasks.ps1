#requires -Version 5.1
<#
.SYNOPSIS
  Task runner for the Mutual Fund FAQ assistant (Windows-first).

.EXAMPLE
  .\tasks.ps1 test
  .\tasks.ps1 ingest
  .\tasks.ps1 serve
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('test', 'lint', 'ingest', 'load', 'chunk', 'embed', 'serve', 'web', 'eval', 'health')]
    [string]$Task
)

$ErrorActionPreference = 'Stop'
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "venv not found at $py. Create it with: py -3.12 -m venv .venv" }

switch ($Task) {
    'test'   { & $py -m pytest -q }
    'lint'   { & $py -m ruff check .; & $py -m ruff format --check . }
    'ingest' { & $py -m ingest.pipeline --stage all --offline }
    'load'   { & $py -m ingest.loader --offline --verify }
    'chunk'  { & $py -m ingest.chunker --stats }
    'embed'  { & $py -m ingest.embedder --rebuild }
    'serve'  { & $py -m uvicorn api.main:app --reload --port 8000 }
    'web'    { Push-Location web; npm.cmd run dev; Pop-Location }
    'eval'   { & $py -m eval.run_eval }
    'health' { (Invoke-WebRequest -UseBasicParsing http://localhost:8000/api/health).Content }
}
