param(
    [ValidateSet('cpu', 'gpu', 'gpu-cu11', 'gpu-cu13')]
    [string]$Runtime = 'cpu'
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3.12 -m venv .venv
        } elseif (Get-Command python -ErrorAction SilentlyContinue) {
            & python -m venv .venv
        } else {
            throw 'Install 64-bit Python 3.12 with pip first.'
        }
        if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv. Install Python 3.12 first.' }
    }
    & '.\.venv\Scripts\python.exe' -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
    & '.\.venv\Scripts\python.exe' -m pip install ".[$Runtime]"
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check network and Python version.' }
    Write-Host 'Installed. Run start_windows.bat or .venv\Scripts\xlabel-plus.exe'
} finally {
    Pop-Location
}
