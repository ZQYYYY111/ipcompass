$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$Port = if ($env:IPCOMPASS_PORT) { [int]$env:IPCOMPASS_PORT } else { 8765 }

if (-not (Test-Path -LiteralPath $VenvPython)) {
    python -m venv (Join-Path $ProjectRoot '.venv')
    & $VenvPython -m pip install -e "${ProjectRoot}[dev]"
}

& $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port $Port --reload
