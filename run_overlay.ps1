$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$venvPath = Join-Path $projectRoot ".venv"
$pythonExe = Join-Path $venvPath "Scripts\python.exe"
$requirementsPath = Join-Path $projectRoot "requirements.txt"
$mainScript = Join-Path $projectRoot "main.py"

function New-ProjectVenv {
    $pyLauncher = Get-Command "py" -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        & py -3 -m venv $venvPath
        return
    }

    $pythonCommand = Get-Command "python" -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        & $pythonCommand.Source -m venv $venvPath
        return
    }

    throw "Python 3 was not found. Install Python 3.11+ and rerun this script."
}

if (-not (Test-Path $pythonExe)) {
    New-ProjectVenv
}

if (-not (Test-Path $requirementsPath)) {
    throw "requirements.txt not found at $requirementsPath"
}

& $pythonExe -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('PySide6') else 1)"
if ($LASTEXITCODE -ne 0) {
    & $pythonExe -m pip install -r $requirementsPath
}

Push-Location $projectRoot
try {
    & $pythonExe $mainScript @args
}
finally {
    Pop-Location
}
