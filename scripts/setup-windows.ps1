#!/usr/bin/env pwsh
# SoftShell — Windows Setup Script
# Idempotently install SoftShell hooks into PowerShell profile and CMD AutoRun.
# Run with: pwsh setup-windows.ps1  OR  powershell -ExecutionPolicy Bypass -File setup-windows.ps1

param(
    [switch]$AllUsers,
    [switch]$Force,
    [string]$ShareDir = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Determine installation share directory
if (-not $ShareDir) {
    if (Test-Path "C:\Program Files\SoftShell\shell\intentshell.ps1") {
        $ShareDir = "C:\Program Files\SoftShell"
    } elseif (Test-Path "C:\Program Files\IntentShell\shell\intentshell.ps1") {
        $ShareDir = "C:\Program Files\IntentShell"
    } elseif ($env:LOCALAPPDATA -and (Test-Path "$env:LOCALAPPDATA\SoftShell\shell\intentshell.ps1")) {
        $ShareDir = "$env:LOCALAPPDATA\SoftShell"
    } else {
        # Try to find from script location
        $scriptDir = Split-Path $MyInvocation.MyCommand.Definition -Parent
        $ShareDir = Split-Path $scriptDir -Parent
    }
}

$hookPs1 = Join-Path $ShareDir "shell\intentshell.ps1"
$hookCmd = Join-Path $ShareDir "shell\intentshell.cmd"

if (-not (Test-Path $hookPs1)) {
    Write-Error "PowerShell hook not found at $hookPs1"
    exit 1
}
if (-not (Test-Path $hookCmd)) {
    Write-Error "CMD hook not found at $hookCmd"
    exit 1
}

Write-Host "SoftShell Windows Setup" -ForegroundColor Cyan
Write-Host "Share directory: $ShareDir" -ForegroundColor Gray
Write-Host ""

# ----- PowerShell Profile Installation -----
$profilePaths = @()
if ($AllUsers) {
    $profilePaths += "$PSHOME\profile.ps1"           # All users, all hosts
    $profilePaths += "$PSHOME\Microsoft.PowerShell_profile.ps1"  # All users, console host
} else {
    $profilePaths += $PROFILE.CurrentUserAllHosts    # Current user, all hosts
    $profilePaths += $PROFILE.CurrentUserCurrentHost # Current user, console host
}

$markerStart = "# SoftShell >>>"
$markerEnd = "# SoftShell <<<"
$psBlock = @"
$markerStart
# Managed by SoftShell — remove with: softshell disable (or uninstall)
if (Test-Path "$hookPs1") {
    . "$hookPs1"
}
$markerEnd
"@

foreach ($profilePath in $profilePaths) {
    if (-not (Test-Path $profilePath)) {
        $dir = Split-Path $profilePath -Parent
        if (-not (Test-Path $dir)) {
            New-Item -ItemType Directory -Path $dir -Force | Out-Null
        }
        New-Item -ItemType File -Path $profilePath -Force | Out-Null
    }

    $content = Get-Content $profilePath -Raw -ErrorAction SilentlyContinue
    if ($content -match [regex]::Escape($markerStart) -and $content -match [regex]::Escape($markerEnd)) {
        # Upgrade managed block in-place
        $newContent = $content -replace "(?s)${markerStart}.*?${markerEnd}", $psBlock.Trim()
        Set-Content -Path $profilePath -Value $newContent -Encoding UTF8
        Write-Host "  Refreshed PowerShell profile: $profilePath" -ForegroundColor Green
    } else {
        # Append new block
        Add-Content -Path $profilePath -Value ("`n" + $psBlock) -Encoding UTF8
        Write-Host "  Installed PowerShell hook into: $profilePath" -ForegroundColor Green
    }
}

# ----- CMD AutoRun Registry Installation -----
$regPath = if ($AllUsers) { "HKLM:\Software\Microsoft\Command Processor" } else { "HKCU:\Software\Microsoft\Command Processor" }
$autoRunValue = "AutoRun"
$cmdCommand = "@echo off & `"$hookCmd`""

try {
    $existing = Get-ItemProperty -Path $regPath -Name $autoRunValue -ErrorAction SilentlyContinue
    if ($existing -and $existing.$autoRunValue) {
        $current = $existing.$autoRunValue
        if ($current -notmatch [regex]::Escape($hookCmd)) {
            # Append to existing AutoRun
            $newValue = $current + " & " + $cmdCommand
            Set-ItemProperty -Path $regPath -Name $autoRunValue -Value $newValue
            Write-Host "  Appended CMD AutoRun to: $regPath" -ForegroundColor Green
        } else {
            Write-Host "  CMD AutoRun already configured: $regPath" -ForegroundColor Yellow
        }
    } else {
        New-ItemProperty -Path $regPath -Name $autoRunValue -Value $cmdCommand -PropertyType String -Force | Out-Null
        Write-Host "  Installed CMD AutoRun to: $regPath" -ForegroundColor Green
    }
} catch {
    Write-Warning "Failed to update CMD AutoRun registry (may need admin for HKLM): $_"
}

# ----- Windows Terminal Profile (optional) -----
$wtSettings = "$env:LOCALAPPDATA\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json"
if (Test-Path $wtSettings) {
    Write-Host "  Windows Terminal settings found (manual configuration recommended)" -ForegroundColor Gray
}

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Cyan
Write-Host "Restart your PowerShell/CMD sessions for changes to take effect." -ForegroundColor Gray
Write-Host "Run `softshell doctor` to verify installation." -ForegroundColor Gray