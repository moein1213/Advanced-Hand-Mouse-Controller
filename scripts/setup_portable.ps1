<#
.SYNOPSIS
    Portable setup and shortcut helper for Advanced Hand Mouse Controller.
.DESCRIPTION
    Prepares the Python 3.11 virtual environment, installs dependencies, runs offline
    preflight diagnostics, and optionally creates Desktop/Start Menu shortcuts with
    creator metadata and custom icon attribution.
    Publisher: Moein Eshaghian
    Repository: https://github.com/moein1213/Advanced-Hand-Mouse-Controller
#>
[CmdletBinding()]
param(
    [switch]$Silent,
    [switch]$SkipInstall,
    [switch]$DesktopShortcut,
    [switch]$StartMenuShortcut,
    [switch]$InstallStartup,
    [switch]$OpenSettings
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$LauncherScript = Join-Path $ProjectRoot "launcher.py"
$ListenerCmd = Join-Path $ProjectRoot "HandMouseController.cmd"
$SettingsCmd = Join-Path $ProjectRoot "HandMouseSettings.cmd"
$IconPath = Join-Path $ProjectRoot "assets\app.ico"
$Publisher = "Moein Eshaghian"
$AppName = "Advanced Hand Mouse Controller"

function Write-Info([string]$Message) {
    if (-not $Silent) {
        Write-Host "[Setup] $Message"
    }
}

if (-not (Test-Path $VenvPython)) {
    Write-Info "Creating Python 3.11 virtual environment in .venv..."
    & py -3.11 -m venv (Join-Path $ProjectRoot ".venv")
}

if (-not $SkipInstall) {
    Write-Info "Installing verified runtime requirements..."
    & $VenvPython -m pip install --upgrade pip
    & $VenvPython -m pip install -r (Join-Path $ProjectRoot "requirements.txt")
}

Write-Info "Running offline preflight diagnostics..."
& $VenvPython $LauncherScript --doctor
if ($LASTEXITCODE -ne 0) {
    throw "Preflight checks failed. Review output above before launching."
}

function New-AppShortcut([string]$ShortcutPath, [string]$TargetPath, [string]$Description) {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($ShortcutPath)
    $shortcut.TargetPath = $TargetPath
    $shortcut.WorkingDirectory = $ProjectRoot
    $shortcut.Description = "$Description ($Publisher)"
    if (Test-Path $IconPath) {
        $shortcut.IconLocation = "$IconPath,0"
    }
    $shortcut.Save()
}

if ($DesktopShortcut) {
    $desktop = [Environment]::GetFolderPath("Desktop")
    New-AppShortcut (Join-Path $desktop "$AppName.lnk") $ListenerCmd "Launch $AppName Listener"
    New-AppShortcut (Join-Path $desktop "$AppName Settings.lnk") $SettingsCmd "Open $AppName Settings"
    Write-Info "Desktop shortcuts created."
}

if ($StartMenuShortcut) {
    $startPrograms = Join-Path ([Environment]::GetFolderPath("Programs")) $AppName
    New-Item -ItemType Directory -Path $startPrograms -Force | Out-Null
    New-AppShortcut (Join-Path $startPrograms "$AppName.lnk") $ListenerCmd "Launch $AppName Listener"
    New-AppShortcut (Join-Path $startPrograms "$AppName Settings.lnk") $SettingsCmd "Open $AppName Settings"
    Write-Info "Start Menu shortcuts created."
}

if ($InstallStartup) {
    & $VenvPython $LauncherScript --install-startup
}

if ($OpenSettings) {
    Start-Process -FilePath $SettingsCmd -WorkingDirectory $ProjectRoot
}

Write-Info "Setup completed cleanly."
