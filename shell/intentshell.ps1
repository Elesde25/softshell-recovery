# SoftShell — PowerShell Integration (PowerShell 5.1+ / PowerShell 7+)
# Source this from your PowerShell profile: . "path/to/intentshell.ps1"
# This file is intentionally idempotent (sourcing twice is safe).

if ($global:__SOFTSHELL_PS_LOADED) { return }
$global:__SOFTSHELL_PS_LOADED = $true

# Capture installation root at source time (zero subprocesses).
$global:__SOFTSHELL_HOOK_FILE = $MyInvocation.MyCommand.Definition
if ($global:__SOFTSHELL_HOOK_FILE) {
    $global:__SOFTSHELL_SHARE_DIR = (Split-Path (Split-Path $global:__SOFTSHELL_HOOK_FILE -Parent) -Parent)
} else {
    $global:__SOFTSHELL_SHARE_DIR = ""
}

$global:__SOFTSHELL_PY_CHECKED = $false
$global:__SOFTSHELL_PY_OK = $false
$global:__SOFTSHELL_PY_BIN = ""
$global:__SOFTSHELL_PY_SRC = ""
$global:__SOFTSHELL_CACHED_OVERRIDE = ""
$global:__SOFTSHELL_WARNED_UNAVAILABLE = $false

# Validate a candidate (python_binary, optional_src_dir) pair before selecting it.
function __softshell_validate_candidate {
    param([string]$cand_py, [string]$cand_src = "")

    if (-not $cand_py) { return $false }
    if ($cand_py -notmatch '[\\/]') {
        $cand_py = (Get-Command $cand_py -ErrorAction SilentlyContinue).Source
        if (-not $cand_py) { return $false }
    }
    if (-not (Test-Path $cand_py -PathType Leaf)) { return $false }

    $pyTest = if ($cand_src) {
        & $cand_py -c 'import os, sys, intentshell; ok = sys.version_info >= (3, 9) and os.path.realpath(intentshell.__file__).startswith(os.path.realpath(os.environ["PYTHONPATH"]) + os.sep); raise SystemExit(0 if ok else 1)' 2>$null
    } else {
        & $cand_py -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' 2>$null
    }
    if ($LASTEXITCODE -ne 0) { return $false }

    $global:__SOFTSHELL_PY_BIN = $cand_py
    $global:__SOFTSHELL_PY_SRC = $cand_src
    $global:__SOFTSHELL_PY_OK = $true
    return $true
}

# Resolve and cache the canonical Python interpreter + source path for this installation.
function __softshell_ensure_runtime {
    $cur_override = $env:SOFTSHELL_PYTHON ?? $env:INTENTSHELL_PYTHON ?? ""
    if ($global:__SOFTSHELL_PY_CHECKED -and $cur_override -eq $global:__SOFTSHELL_CACHED_OVERRIDE) {
        if ($global:__SOFTSHELL_PY_OK -and (Test-Path $global:__SOFTSHELL_PY_BIN)) { return $true }
        if (-not $global:__SOFTSHELL_PY_OK) { return $false }
    }

    $global:__SOFTSHELL_PY_CHECKED = $true
    $global:__SOFTSHELL_PY_OK = $false
    $global:__SOFTSHELL_PY_BIN = ""
    $global:__SOFTSHELL_PY_SRC = ""
    $global:__SOFTSHELL_CACHED_OVERRIDE = $cur_override

    # Locate standalone `src/` directory if present.
    $active_src = ""
    $is_deb = $false
    if ($global:__SOFTSHELL_SHARE_DIR -and (Test-Path "$global:__SOFTSHELL_SHARE_DIR\src\intentshell\__init__.py")) {
        $active_src = "$global:__SOFTSHELL_SHARE_DIR\src"
    } elseif (Test-Path "C:\Program Files\SoftShell\src\intentshell\__init__.py") {
        $active_src = "C:\Program Files\SoftShell\src"
    } elseif (Test-Path "C:\Program Files\IntentShell\src\intentshell\__init__.py") {
        $active_src = "C:\Program Files\IntentShell\src"
    } elseif ($env:LOCALAPPDATA -and (Test-Path "$env:LOCALAPPDATA\SoftShell\src\intentshell\__init__.py")) {
        $active_src = "$env:LOCALAPPDATA\SoftShell\src"
    }

    if ($active_src -match 'Program Files') { $is_deb = $true }

    # 1. Explicit user/admin override: never silently fall back if invalid.
    if ($cur_override) {
        if (__softshell_validate_candidate $cur_override $active_src) { return $true }
        Write-Warning "[SoftShell] SOFTSHELL_PYTHON=$cur_override failed validation"
        return $false
    }

    # 2. Dedicated SoftShell virtualenvs.
    $venv_paths = @(
        if ($global:__SOFTSHELL_SHARE_DIR) { "$global:__SOFTSHELL_SHARE_DIR\venv\Scripts\python.exe" },
        "C:\Program Files\SoftShell\venv\Scripts\python.exe",
        "C:\Program Files\IntentShell\venv\Scripts\python.exe",
        if ($env:LOCALAPPDATA) { "$env:LOCALAPPDATA\SoftShell\venv\Scripts\python.exe" },
        if ($env:APPDATA) { "$env:APPDATA\SoftShell\venv\Scripts\python.exe" }
    )
    foreach ($vpy in $venv_paths) {
        if ($vpy -and (Test-Path $vpy -PathType Leaf) -and (__softshell_validate_candidate $vpy $active_src)) {
            return $true
        }
    }

    # 3. Recorded interpreter from install or repo-local venv.
    if ($global:__SOFTSHELL_SHARE_DIR -and (Test-Path "$global:__SOFTSHELL_SHARE_DIR\.python_interpreter")) {
        $rec_py = Get-Content "$global:__SOFTSHELL_SHARE_DIR\.python_interpreter" -Raw -ErrorAction SilentlyContinue
        if ($rec_py -and (__softshell_validate_candidate $rec_py.Trim() $active_src)) { return $true }
    }
    if ($global:__SOFTSHELL_SHARE_DIR) {
        foreach ($vpy in "$global:__SOFTSHELL_SHARE_DIR\.venv\Scripts\python.exe", "$global:__SOFTSHELL_SHARE_DIR\venv\Scripts\python.exe") {
            if (Test-Path $vpy -PathType Leaf -and (__softshell_validate_candidate $vpy $active_src)) { return $true }
        }
    }

    # 4. Active virtualenv where SoftShell was explicitly installed.
    if ($env:VIRTUAL_ENV -and (Test-Path "$env:VIRTUAL_ENV\Scripts\python.exe" -PathType Leaf)) {
        if (__softshell_validate_candidate "$env:VIRTUAL_ENV\Scripts\python.exe" "") { return $true }
    }
    if ($env:CONDA_PREFIX -and (Test-Path "$env:CONDA_PREFIX\python.exe" -PathType Leaf)) {
        if (__softshell_validate_candidate "$env:CONDA_PREFIX\python.exe" "") { return $true }
    }

    # 5. System Python locations (prefer validated system Python over PATH shims).
    foreach ($cpy in "C:\Python313\python.exe", "C:\Python312\python.exe", "C:\Python311\python.exe", "C:\Python310\python.exe", "C:\Python39\python.exe", "python.exe", "python3.exe") {
        if (__softshell_validate_candidate $cpy $active_src) { return $true }
    }

    __softshell_warn_unavailable "no compatible Python >= 3.9 interpreter could import SoftShell"
    return $false
}

function __softshell_warn_unavailable {
    param([string]$detail)
    if (-not $global:__SOFTSHELL_WARNED_UNAVAILABLE -and $Host.UI.RawUI) {
        $global:__SOFTSHELL_WARNED_UNAVAILABLE = $true
        Write-Host "`e[2m[SoftShell] Hooks paused ($detail). Normal terminal commands are unaffected. Run \`softshell doctor\` for details.`e[0m" -ForegroundColor Gray
    }
}

# Execute SoftShell Python with scoped PYTHONPATH (never pollutes interactive user PYTHONPATH).
function __softshell_run_py {
    if (-not (__softshell_ensure_runtime)) { return 127 }
    $envSave = $env:PYTHONPATH
    if ($global:__SOFTSHELL_PY_SRC) {
        $env:PYTHONPATH = "$global:__SOFTSHELL_PY_SRC" + ($envSave ? ";$envSave" : "")
    }
    $result = & $global:__SOFTSHELL_PY_BIN @args
    $exitCode = $LASTEXITCODE
    if ($envSave) { $env:PYTHONPATH = $envSave } else { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue }
    exit $exitCode
}

# Backwards-compatible helper returning the resolved Python binary path.
function __intentshell_python {
    if (-not (__softshell_ensure_runtime)) { return 1 }
    $global:__SOFTSHELL_PY_BIN
}

# Short-circuit when disabled.
function __intentshell_is_disabled {
    if ($env:INTENTSHELL_DISABLE -and $env:INTENTSHELL_DISABLE -ne "0") { return $true }
    $disabledPath = Join-Path ($env:XDG_CONFIG_HOME ?? "$env:APPDATA\intentshell") "disabled"
    if (Test-Path $disabledPath) { return $true }
    return $false
}

# Check for temporary user workarounds (runs once in interactive shells).
function __softshell_check_migration_notice {
    if (-not $Host.UI.RawUI) { return }
    if ($env:SOFTSHELL_SILENCE_MIGRATION -eq "1") { return }
    if ($global:__SOFTSHELL_MIGRATION_NOTIFIED) { return }
    $global:__SOFTSHELL_MIGRATION_NOTIFIED = $true

    $found_hint = ""
    $possiblePaths = @(
        "C:\Program Files\SoftShell\src\intentshell\__init__.py",
        "C:\Program Files\IntentShell\src\intentshell\__init__.py"
    )
    foreach ($p in $possiblePaths) {
        if (Test-Path $p) {
            $userWrappers = @(
                "$env:USERPROFILE\.local\bin\softshell.exe",
                "$env:USERPROFILE\.local\bin\intent.exe",
                "$env:USERPROFILE\bin\softshell.exe",
                "$env:USERPROFILE\bin\intent.exe"
            )
            foreach ($uw in $userWrappers) {
                if (Test-Path $uw) {
                    $head = Get-Content $uw -TotalCount 1 -ErrorAction SilentlyContinue
                    if ($head -notmatch "SoftShell launcher") {
                        $found_hint = $uw
                        break
                    }
                }
            }
        }
    }

    if (-not $found_hint) {
        $profilePath = $PROFILE
        if (Test-Path $profilePath) {
            $inBlock = $false
            Get-Content $profilePath -ErrorAction SilentlyContinue | ForEach-Object {
                $line = $_
                if ($line -eq "# SoftShell >>>") { $inBlock = $true; return }
                if ($line -eq "# SoftShell <<<") { $inBlock = $false; return }
                if ($line -match '__intentshell_python') {
                    if (-not $inBlock -and $line -notmatch '^\s*#') {
                        $found_hint = "$profilePath (__intentshell_python override)"
                    }
                }
            }
        }
    }

    if ($found_hint) {
        Write-Host "`e[2m[SoftShell] Note: temporary workaround detected at $found_hint. Built-in interpreter resolution is now active — run \`softshell doctor\` for safe cleanup steps.`e[0m" -ForegroundColor Gray
    }
}
__softshell_check_migration_notice

# ---------------------------------------------------------------------------
# Pre-execution analysis hook
# ---------------------------------------------------------------------------

$global:__intentshell_cmdline = ""
$global:__intentshell_last_exit = 0

function __intentshell_analyze {
    param([string]$mode, [int]$rc, [string]$shell_name)
    if (__intentshell_is_disabled) { return }

    $env:INTENTSHELL_CMDLINE = $global:__intentshell_cmdline
    $output = __softshell_run_py -m intentshell analyze --mode $mode --rc $rc --shell $shell_name -- $global:__intentshell_cmdline 2>&1
    $exitCode = $LASTEXITCODE

    if ($exitCode -eq 0 -and $output) {
        # JSON output on stdout = correction available
        return $output
    }
    return $null
}

function __intentshell_handle_correction {
    param([string]$json, [string]$mode, [int]$rc)
    if (-not $json) { return 1 }

    # Parse JSON fields in one Python call.
    $parsed = __softshell_run_py -c '
import json, os, sys
d = json.loads("""$json""")
for k, default in (
    ("corrected", ""), ("explanation", ""), ("risk_label", ""), ("category", ""),
    ("action", "suggest"), ("reason", ""), ("quip", ""), ("mascot", "")
):
    sys.stdout.write(str(d.get(k, default) or "") + "\0")
' 2>$null
    if (-not $parsed) { return 1 }

    $fields = $parsed -split "`0"
    $corrected = $fields[0]
    $explanation = $fields[1]
    $risk_label = $fields[2]
    $category = $fields[3]
    $action = $fields[4]
    $reason = $fields[5]
    $quip = $fields[6]
    $mascot = $fields[7]

    # Display correction
    Write-Host ""
    Write-Host "`e[33m$mascot`e[0m `e[36m$explanation`e[0m" -NoNewline
    if ($quip) { Write-Host " — `e[2m$quip`e[0m" } else { Write-Host "" }
    Write-Host "`e[33mSuggested:`e[0m $corrected"
    Write-Host "`e[2m(Risk: $risk_label | Category: $category | Action: $action)`e[0m"
    Write-Host ""

    if ($action -eq "auto") {
        $global:__intentshell_cmdline = $corrected
        return 2  # auto-executed
    }

    # Prompt for user choice
    $choice = Read-Host "`e[32mExecute corrected command? [Y/n/e] `e[0m"
    switch ($choice.ToLower()) {
        "y" { $global:__intentshell_cmdline = $corrected; return 0 }
        "e" { return 3 }  # edit
        default { return 1 }  # ignore
    }
}

# PowerShell pre-execution hook via Debugger or function wrapper
if ($Host.Name -eq "ConsoleHost" -or $Host.Name -eq "Visual Studio Code Host") {
    # Use Set-PSDebug for command interception (works in 5.1+)
    # Alternative: wrap Invoke-Expression, but that's invasive.
    # Best approach: Use a custom prompt function that checks the last command.
    # For true pre-execution, we use the Debugger event.
    try {
        Set-PSDebug -Trace 0
    } catch {}

    # Register for command preparation event (PowerShell 5.1+)
    if ([System.Management.Automation.PSVersionTable]::PSVersion.Major -ge 5) {
        Register-EngineEvent -SourceIdentifier "PowerShell.CommandPreparing" -Action {
            $global:__intentshell_cmdline = $Event.SourceEventArgs.Command
            $result = __intentshell_analyze "pre" 0 "powershell"
            if ($result) {
                $handleResult = __intentshell_handle_correction $result "pre" 0
                switch ($handleResult) {
                    0 { $Event.SourceEventArgs.Command = $global:__intentshell_cmdline }
                    2 { $Event.SourceEventArgs.Command = $global:__intentshell_cmdline }
                    3 { $Event.SourceEventArgs.Command = Read-Host "`e[32mEdit command: `e[0m" }
                }
            }
        } | Out-Null
    }
}

# Post-error handling via trap or $LASTEXITCODE check in prompt
function prompt {
    $lastExit = $LASTEXITCODE
    if ($lastExit -ne 0 -and -not (__intentshell_is_disabled)) {
        $global:__intentshell_last_exit = $lastExit
        $result = __intentshell_analyze "post" $lastExit "powershell"
        if ($result) {
            $handleResult = __intentshell_handle_correction $result "post" $lastExit
            if ($handleResult -eq 0 -or $handleResult -eq 2) {
                # Re-execute corrected command
                & $global:__intentshell_cmdline
            }
        }
    }
    # Default prompt
    "PS $($ExecutionContext.SessionState.Path.CurrentLocation)$('>' * ($nestedPromptLevel + 1)) "
}

# Export functions for module use
Export-ModuleMember -Function __intentshell_python, __intentshell_analyze, __intentshell_is_disabled