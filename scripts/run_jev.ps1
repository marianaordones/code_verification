param(
    [ValidateSet('prepare','run','evaluate')][string]$Command = 'run',
    [int]$Limit = 462,
    [string]$Model = 'jev-latest',
    [switch]$Execute
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$pythonPath = Join-Path (Get-Location) '.venv-jev/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Create .venv-jev with Python 3.11+ first. See docs/jev-localization.md.'
}
if ($Execute -and -not $env:TYPESAFE_API_KEY) {
    $secret = Read-Host 'TypeSafe API key (hidden; not saved)' -AsSecureString
    $env:TYPESAFE_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
}
$arguments = @('-m','jev_localization',$Command,'--limit',"$Limit",'--model',$Model)
if ($Execute) { $arguments += '--execute' }
& $pythonPath @arguments
if ($LASTEXITCODE -ne 0) { throw "Jev command failed with exit code $LASTEXITCODE" }
