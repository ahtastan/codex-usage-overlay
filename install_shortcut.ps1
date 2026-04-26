$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$shortcutName = "Codex Usage.lnk"
$launcherPath = Join-Path $projectRoot "run_overlay.ps1"
$powershellPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"

if (-not (Test-Path $launcherPath)) {
    throw "Launcher not found at $launcherPath"
}

$shortcutTargets = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) $shortcutName),
    (Join-Path ([Environment]::GetFolderPath("Programs")) $shortcutName)
)

$shell = New-Object -ComObject WScript.Shell
foreach ($shortcutPath in $shortcutTargets) {
    $shortcutDirectory = Split-Path -Parent $shortcutPath
    if (-not (Test-Path $shortcutDirectory)) {
        New-Item -ItemType Directory -Path $shortcutDirectory | Out-Null
    }

    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $powershellPath
    $shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcherPath`""
    $shortcut.WorkingDirectory = $projectRoot
    $shortcut.Description = "Launch the Codex Usage overlay"
    $shortcut.IconLocation = "$env:SystemRoot\System32\shell32.dll,13"
    $shortcut.Save()
}

Write-Host "Created Desktop and Start Menu shortcuts named Codex Usage."
Write-Host "To pin it to the taskbar: open Start, search Codex Usage, right-click it, then choose Pin to taskbar."
