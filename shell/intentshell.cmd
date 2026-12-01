@echo off
REM SoftShell — CMD Integration (Windows Command Prompt)
REM Add this to your CMD auto-run (Registry: HKCU\Software\Microsoft\Command Processor\AutoRun)
REM or call it from your batch files. This file is intentionally idempotent.

if defined __SOFTSHELL_CMD_LOADED goto :EOF
set __SOFTSHELL_CMD_LOADED=1

REM Capture installation root at source time.
set "__SOFTSHELL_HOOK_FILE=%~f0"
if defined __SOFTSHELL_HOOK_FILE (
    for %%I in ("%__SOFTSHELL_HOOK_FILE%") do set "__SOFTSHELL_SHARE_DIR=%%~dpI.."
) else (
    set __SOFTSHELL_SHARE_DIR=
)

set __SOFTSHELL_PY_CHECKED=0
set __SOFTSHELL_PY_OK=0
set __SOFTSHELL_PY_BIN=
set __SOFTSHELL_PY_SRC=
set __SOFTSHELL_CACHED_OVERRIDE=
set __SOFTSHELL_WARNED_UNAVAILABLE=0

REM Validate a candidate python binary.
:__softshell_validate_candidate
setlocal
set "cand_py=%~1"
set "cand_src=%~2"
if not defined cand_py exit /b 1
if not exist "%cand_py%" exit /b 1

if defined cand_src (
    set "PYTHONPATH=%cand_src%"
    "%cand_py%" -c "import os, sys, intentshell; ok = sys.version_info >= (3, 9) and os.path.realpath(intentshell.__file__).startswith(os.path.realpath(os.environ['PYTHONPATH']) + os.sep); raise SystemExit(0 if ok else 1)" >nul 2>&1
) else (
    "%cand_py%" -c "import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
)
if errorlevel 1 exit /b 1

endlocal & set "__SOFTSHELL_PY_BIN=%cand_py%" & set "__SOFTSHELL_PY_SRC=%cand_src%" & set "__SOFTSHELL_PY_OK=1"
exit /b 0

REM Resolve and cache the canonical Python interpreter + source path.
:__softshell_ensure_runtime
setlocal
set "cur_override=%SOFTSHELL_PYTHON%"
if not defined cur_override set "cur_override=%INTENTSHELL_PYTHON%"
if "%__SOFTSHELL_PY_CHECKED%"=="1" if "%cur_override%"=="%__SOFTSHELL_CACHED_OVERRIDE%" (
    if "%__SOFTSHELL_PY_OK%"=="1" if exist "%__SOFTSHELL_PY_BIN%" exit /b 0
    if "%__SOFTSHELL_PY_OK%"=="0" exit /b 1
)

set __SOFTSHELL_PY_CHECKED=1
set __SOFTSHELL_PY_OK=0
set __SOFTSHELL_PY_BIN=
set __SOFTSHELL_PY_SRC=
set __SOFTSHELL_CACHED_OVERRIDE=%cur_override%

REM Locate standalone src directory.
set "active_src="
set "is_deb=0"
if defined __SOFTSHELL_SHARE_DIR if exist "%__SOFTSHELL_SHARE_DIR%\src\intentshell\__init__.py" set "active_src=%__SOFTSHELL_SHARE_DIR%\src"
if not defined active_src if exist "C:\Program Files\SoftShell\src\intentshell\__init__.py" set "active_src=C:\Program Files\SoftShell\src"
if not defined active_src if exist "C:\Program Files\IntentShell\src\intentshell\__init__.py" set "active_src=C:\Program Files\IntentShell\src"
if not defined active_src if defined LOCALAPPDATA if exist "%LOCALAPPDATA%\SoftShell\src\intentshell\__init__.py" set "active_src=%LOCALAPPDATA%\SoftShell\src"

if defined active_src if "%active_src:Program Files=%" NEQ "%active_src%" set "is_deb=1"

REM 1. Explicit user/admin override.
if defined cur_override (
    call :__softshell_validate_candidate "%cur_override%" "%active_src%"
    if errorlevel 1 (
        echo [SoftShell] SOFTSHELL_PYTHON=%cur_override% failed validation >&2
        exit /b 1
    ) else (
        exit /b 0
    )
)

REM 2. Dedicated SoftShell virtualenvs.
for %%V in (
    "%__SOFTSHELL_SHARE_DIR%\venv\Scripts\python.exe"
    "C:\Program Files\SoftShell\venv\Scripts\python.exe"
    "C:\Program Files\IntentShell\venv\Scripts\python.exe"
    "%LOCALAPPDATA%\SoftShell\venv\Scripts\python.exe"
    "%APPDATA%\SoftShell\venv\Scripts\python.exe"
) do (
    if exist "%%V" (
        call :__softshell_validate_candidate "%%V" "%active_src%"
        if not errorlevel 1 exit /b 0
    )
)

REM 3. Recorded interpreter from install or repo-local venv.
if defined __SOFTSHELL_SHARE_DIR if exist "%__SOFTSHELL_SHARE_DIR%\.python_interpreter" (
    set /p rec_py= < "%__SOFTSHELL_SHARE_DIR%\.python_interpreter"
    if defined rec_py (
        call :__softshell_validate_candidate "%rec_py%" "%active_src%"
        if not errorlevel 1 exit /b 0
    )
)
if defined __SOFTSHELL_SHARE_DIR (
    for %%V in ("%__SOFTSHELL_SHARE_DIR%\.venv\Scripts\python.exe" "%__SOFTSHELL_SHARE_DIR%\venv\Scripts\python.exe") do (
        if exist "%%V" (
            call :__softshell_validate_candidate "%%V" "%active_src%"
            if not errorlevel 1 exit /b 0
        )
    )
)

REM 4. Active virtualenv where SoftShell was explicitly installed.
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" (
    call :__softshell_validate_candidate "%VIRTUAL_ENV%\Scripts\python.exe" ""
    if not errorlevel 1 exit /b 0
)
if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\python.exe" (
    call :__softshell_validate_candidate "%CONDA_PREFIX%\python.exe" ""
    if not errorlevel 1 exit /b 0
)

REM 5. System Python locations.
for %%V in (
    "C:\Python313\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
    "C:\Python310\python.exe"
    "C:\Python39\python.exe"
    "python.exe"
    "python3.exe"
) do (
    call :__softshell_validate_candidate "%%V" "%active_src%"
    if not errorlevel 1 exit /b 0
)

call :__softshell_warn_unavailable "no compatible Python >= 3.9 interpreter could import SoftShell"
exit /b 1

:__softshell_warn_unavailable
setlocal
set "detail=%~1"
if "%__SOFTSHELL_WARNED_UNAVAILABLE%"=="0" (
    set __SOFTSHELL_WARNED_UNAVAILABLE=1
    echo [SoftShell] Hooks paused (%detail%). Normal terminal commands are unaffected. Run `softshell doctor` for details. >&2
)
endlocal
exit /b 0

REM Execute SoftShell Python with scoped PYTHONPATH.
:__softshell_run_py
call :__softshell_ensure_runtime
if errorlevel 1 exit /b 127
setlocal
if defined __SOFTSHELL_PY_SRC (
    set "OLD_PYTHONPATH=%PYTHONPATH%"
    set "PYTHONPATH=__SOFTSHELL_PY_SRC%;%PYTHONPATH%"
)
"%__SOFTSHELL_PY_BIN%" %*
set "exitCode=%ERRORLEVEL%"
if defined OLD_PYTHONPATH (set "PYTHONPATH=%OLD_PYTHONPATH%") else (set "PYTHONPATH=")
endlocal & exit /b %exitCode%

REM Backwards-compatible helper returning the resolved Python binary path.
:__intentshell_python
call :__softshell_ensure_runtime
if errorlevel 1 exit /b 1
echo %__SOFTSHELL_PY_BIN%
exit /b 0

REM Short-circuit when disabled.
:__intentshell_is_disabled
if defined INTENTSHELL_DISABLE if not "%INTENTSHELL_DISABLE%"=="0" exit /b 0
set "DISABLED_PATH=%XDG_CONFIG_HOME%"
if not defined DISABLED_PATH set "DISABLED_PATH=%APPDATA%\intentshell"
if exist "%DISABLED_PATH%\disabled" exit /b 0
exit /b 1

REM Check for temporary user workarounds.
:__softshell_check_migration_notice
if not defined PROMPT exit /b 0
if "%SOFTSHELL_SILENCE_MIGRATION%"=="1" exit /b 0
if defined __SOFTSHELL_MIGRATION_NOTIFIED exit /b 0
set __SOFTSHELL_MIGRATION_NOTIFIED=1

set "found_hint="
if exist "C:\Program Files\SoftShell\src\intentshell\__init__.py" (
    for %%W in (
        "%USERPROFILE%\.local\bin\softshell.exe"
        "%USERPROFILE%\.local\bin\intent.exe"
        "%USERPROFILE%\bin\softshell.exe"
        "%USERPROFILE%\bin\intent.exe"
    ) do (
        if exist "%%W" (
            set /p head= < "%%W"
            if "%head:SoftShell launcher=%"=="%head%" (
                set "found_hint=%%W"
                goto :check_done
            )
        )
    )
)
:check_done
if not defined found_hint (
    REM Check for custom __intentshell_python override in AutoRun or batch files
    REM This is a best-effort check since CMD has limited introspection
)

if defined found_hint (
    echo [SoftShell] Note: temporary workaround detected at %found_hint%. Built-in interpreter resolution is now active - run `softshell doctor` for safe cleanup steps. >&2
)
exit /b 0

call :__softshell_check_migration_notice

REM ---------------------------------------------------------------------------
REM CMD has no pre-execution hook. We provide doskey macros for common corrections.
REM Users can also run `intent analyze --mode pre --shell cmd -- <command>` manually.
REM ---------------------------------------------------------------------------

REM Define doskey macros for common command corrections (loaded once).
if not defined __SOFTSHELL_DOSKEY_LOADED (
    doskey ls=dir /b $*
    doskey ll=dir $*
    doskey ..=cd ..
    doskey ...=cd ..\..
    doskey grep=findstr $*
    doskey which=where $*
    doskey python=python.exe $*
    doskey python3=python.exe $*
    set __SOFTSHELL_DOSKEY_LOADED=1
)

REM Post-error handling: check %ERRORLEVEL% after each command.
REM This is limited in CMD - we can only suggest corrections after failure.
REM The user can run `intent analyze --mode post --rc %ERRORLEVEL% --shell cmd -- <failed_command>` manually.
REM For automatic suggestions, we'd need a more complex prompt hook which CMD doesn't support well.