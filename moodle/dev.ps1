param(
    [Parameter(Position = 0)]
    [ValidateSet('up', 'llm', 'status', 'sync', 'cron', 'stop', 'help')]
    [string]$Command = 'help',

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ExtraArgs
)

$ErrorActionPreference = 'Stop'

$candidates = @(
    (Join-Path $env:ProgramFiles 'Git\bin\bash.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Git\bin\bash.exe')
)
$git = Get-Command git.exe -ErrorAction SilentlyContinue
if ($git) {
    $gitroot = Split-Path (Split-Path $git.Source -Parent) -Parent
    $candidates += Join-Path $gitroot 'bin\bash.exe'
}

$gitbash = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $gitbash) {
    throw 'Git Bash was not found. Install Git for Windows or set its bin\bash.exe path.'
}

$gitroot = Split-Path (Split-Path $gitbash -Parent) -Parent
$env:PATH = (Join-Path $gitroot 'bin') + ';' + (Join-Path $gitroot 'usr\bin') + ';' + $env:PATH
$repository = Split-Path $PSScriptRoot -Parent

Push-Location $repository
try {
    & $gitbash 'moodle/dev.sh' $Command @ExtraArgs
    $exitcode = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($exitcode -ne 0) {
    exit $exitcode
}
