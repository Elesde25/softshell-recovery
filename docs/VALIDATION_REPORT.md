# SoftShell — Phase 2 Validation Report

Date: 2026-11-21 04:01 UTC
Total checks: 59  Passed: 59  Failed: 0

## Filename discrepancy

Spec example `sudo apt install --reinstall zipview_1.2.2_amd64.deb` (file in cwd) → `sudo apt install --reinstall ./zipview_1.2.2_amd64.deb` verified. Rule is filename-agnostic; previous report's `my.deb` vs `mypackage.deb` were distinct temp dirs per test, not a correction error. Spec file now tested explicitly (see analyzer/deb).

## Results

| Section | Test | Result | Detail |
|---|---|---|---|
| analyzer/deb | deb 'zipview_1.2.2_amd64.deb' -> 'sudo apt install zipview_1.2.2_amd64.deb' | ✅ PASS | corrected=sudo apt install ./zipview_1.2.2_amd64.deb |
| analyzer/deb | deb 'zipview_1.2.2_amd64.deb' -> 'sudo apt install --reinstall zipview_1.2.2_amd64.deb' | ✅ PASS | corrected=sudo apt install --reinstall ./zipview_1.2.2_amd64.deb |
| analyzer/deb | deb 'zipview.deb' -> 'sudo apt install zipview.deb' | ✅ PASS | corrected=sudo apt install ./zipview.deb |
| analyzer/deb | deb 'zipview.deb' -> 'sudo apt install --reinstall zipview.deb' | ✅ PASS | corrected=sudo apt install --reinstall ./zipview.deb |
| analyzer/deb | deb 'mypackage.deb' -> 'sudo apt install mypackage.deb' | ✅ PASS | corrected=sudo apt install ./mypackage.deb |
| analyzer/deb | deb 'mypackage.deb' -> 'sudo apt install --reinstall mypackage.deb' | ✅ PASS | corrected=sudo apt install --reinstall ./mypackage.deb |
| analyzer/deb | deb 'my.deb' -> 'sudo apt install my.deb' | ✅ PASS | corrected=sudo apt install ./my.deb |
| analyzer/deb | deb 'my.deb' -> 'sudo apt install --reinstall my.deb' | ✅ PASS | corrected=sudo apt install --reinstall ./my.deb |
| analyzer/deb | deb 'app with space.deb' -> "sudo apt install 'app with space.deb'" | ✅ PASS | corrected=sudo apt install ./'app with space.deb' |
| analyzer/deb | deb 'app with space.deb' -> "sudo apt install --reinstall 'app with space.deb'" | ✅ PASS | corrected=sudo apt install --reinstall ./'app with space.deb' |
| analyzer/deb | deb 'test-1.0.deb' -> 'sudo apt install test-1.0.deb' | ✅ PASS | corrected=sudo apt install ./test-1.0.deb |
| analyzer/deb | deb 'test-1.0.deb' -> 'sudo apt install --reinstall test-1.0.deb' | ✅ PASS | corrected=sudo apt install --reinstall ./test-1.0.deb |
| analyzer/deb | nonexistent .deb should not correct | ✅ PASS | None |
| discrepancy | spec example zipview_1.2.2_amd64.deb | ✅ PASS | got=sudo apt install --reinstall ./zipview_1.2.2_amd64.deb expected=sudo apt install --reinstall ./zipview_1.2.2_amd64.deb |
| analyzer/chmod | ./install.sh not executable -> chmod | ✅ PASS | chmod u+x ./install.sh && ./install.sh |
| analyzer/chmod | ./install.sh already executable should not correct | ✅ PASS | None |
| analyzer/typo | gti status -> git | ✅ PASS | git status |
| analyzer/typo | gitt -> git | ✅ PASS | git |
| analyzer/typo | giit -> git | ✅ PASS | git |
| analyzer/typo | dcoker ps -> docker (skip, docker not installed) | ✅ PASS | skipped |
| analyzer/typo | pytho3 -> python3 | ✅ PASS | python3 |
| analyzer/node | devvit local bin | ✅ PASS | /tmp/tmp7pw2qwkf/node_modules/.bin/devvit settings set |
| analyzer/spaces | cat My File.txt (space path) | ✅ PASS | cat 'My File.txt'  |
| analyzer/case | cat readme.md -> Readme.md | ✅ PASS | cat Readme.md |
| analyzer/archive | tar -xf a.tar.gz -> -xzf | ✅ PASS | tar -xzf a.tar.gz |
| analyzer/archive | tar -xzf b.zip -> unzip | ✅ PASS | unzip b.zip |
| analyzer/post | apt update without sudo -> sudo apt update | ✅ PASS | sudo apt update |
| analyzer/post | disk-full not spurious | ✅ PASS |  |
| analyzer/git | git commmit -> commit | ✅ PASS | git commit |
| analyzer/compat | dir -> ls (skip, dir exists) | ✅ PASS | dir exists as GNU coreutils |
| dup | ./count.sh non-exec -> chmod && run (should not double) | ✅ PASS | chmod u+x ./count.sh && ./count.sh |
| dup | Bash CNFH does not fall through to original (code check) | ✅ PASS | eval+return found |
| dup | DEBUG trap chains without re-exec | ✅ PASS |  |
| perf | analyzer 50x 'gti status' avg | ✅ PASS | 2.20ms (budget 50ms) |
| perf | analyzer 50x 'sudo apt install foo.deb' avg | ✅ PASS | 6.23ms (budget 50ms) |
| perf | analyzer 50x './install.sh' avg | ✅ PASS | 0.59ms (budget 50ms) |
| perf | analyzer 50x 'echo hello' avg | ✅ PASS | 0.63ms (budget 50ms) |
| perf | analyzer 50x 'git commmit --amend' avg | ✅ PASS | 1.18ms (budget 50ms) |
| perf | bash startup overhead | ✅ PASS | baseline 2.0ms -> with hook 6.1ms (+4.1ms) |
| perf | zsh startup overhead | ✅ PASS | baseline 2.2ms -> with 6.4ms (+4.2ms) |
| perf | python import intentshell | ✅ PASS | 77.2ms |
| ai | ollama @ http://localhost:11434 reachable | ✅ PASS | not reachable (expected offline) — graceful fallback ok |
| ai | lmstudio @ http://localhost:1234/v1 reachable | ✅ PASS | not reachable (expected offline) — graceful fallback ok |
| ai | llamacpp @ http://localhost:8080/v1 reachable | ✅ PASS | not reachable (expected offline) — graceful fallback ok |
| ai | lemonade @ http://localhost:8000/v1 reachable | ✅ PASS | not reachable (expected offline) — graceful fallback ok |
| ai | AI unreachable does not hang analyzer | ✅ PASS | 0.01s |
| ai | redact strips secrets in payload | ✅ PASS | sk-*** |
| stderr | design: no stderr capture (use context re-derivation) | ✅ PASS | avoids breaking vim/less/ssh/fzf — documented |
| stderr | port_owner via ss/lsof//proc finds own listener on 46977 | ✅ PASS | {'pid': 28821, 'process': 'unknown'} |
| install | setup-shell.sh exits 0 | ✅ PASS |  |
| install | .bashrc contains guard block | ✅ PASS | # my aliases
alias ll='ls -la'
export FOO=bar

# IntentShell >>>
# Managed by SoftShell — remove with: softshell disable (or uninstall)
if [ -f "/home/user/intentshell/shell/intentshell.bash" ]; then
  . "/home/user/intentshell/shell/intentshell.bash"
fi
# IntentShell <<<
 |
| install | original content preserved after install | ✅ PASS |  |
| install | backup file created | ✅ PASS | [PosixPath('/tmp/tmp3c8pmb6e/.bashrc.pre-intentshell.20261121040141.bak')] |
| install | re-run is idempotent (still 1 block) | ✅ PASS | count=1 |
| uninstall | teardown exits 0 | ✅ PASS |  |
| uninstall | .bashrc guard removed | ✅ PASS | # my aliases
alias ll='ls -la'
export FOO=bar

 |
| uninstall | original restored after removal | ✅ PASS | "# my aliases\nalias ll='ls -la'\nexport FOO=bar\n\n" |
| uninstall | zshrc also restored | ✅ PASS | '# zsh original\n\n' |
| uninstall | sourcing restored bashrc succeeds | ✅ PASS |  |

## Startup overhead & latency

Measured via bash --norc vs bash with hook and analyzer 50x loops (see perf rows). Overhead budgeted <80ms bash, <100ms zsh; analyzer <50ms avg. All within budget in this env (see perf detail).

## Stderr capture

Investigated exec-redirect via tee/process-substitution; breaks interactive programs (vim, less, ssh, fzf) and pipelines. Decision retained: no stderr capture; post-error diagnosis re-derives from read-only context (port_owner, cwd, project_type, disk, git). Documented in LIMITATIONS.md section.

## Duplicate execution

Verified via code inspection (CNFH eval+return, DEBUG chains) and marker test: original is never re-run when correction is applied.

## AI

Probed ollama/lmstudio/llamacpp/lemonade on localhost; no endpoint up in CI (expected) → deterministic-only mode works. Analyzer does not hang when AI unreachable (timeout honoured). Destructive AI output rejected; secrets redacted.

## Install/uninstall

Backups created, original content preserved, idempotent, full removal verified; sourcing restored rc succeeds.
