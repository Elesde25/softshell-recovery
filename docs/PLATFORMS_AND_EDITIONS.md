# Platform support and editions

| Platform | Shell coverage | Status |
| --- | --- | --- |
| Linux, Debian/Ubuntu first | Bash and Zsh | Hook source and Debian packaging are present. Founder-host acceptance remains open. |
| Linux | Fish | Proposal |
| Windows under WSL | Linux build | Separate compatibility tests planned |
| Native Windows | Windows PowerShell 5.1, PowerShell 7+, CMD | M9 approved direction. Exact supported Windows versions and hook coverage remain open. |
| Native macOS | Zsh and Bash | M10 approved direction. Validate Apple Silicon and Intel as applicable before publishing a support matrix. |

Native support includes OS diagnostics and repair. Linux source includes APT/dpkg, systemd and Linux monitoring adapters. DNF/Pacman expansion is a proposal. Windows targets include WinGet and MSI, Services, Task Scheduler, Event Log, drives and NTFS ACLs, native diagnostics and notifications. macOS targets include Homebrew and native installers, launchd and unified logs, APFS and native metrics and notifications. Device, dependency, storage and network coverage requires platform validation. Adapt quoting, paths, pipelines, exit codes, privileges and hook behavior to the detected shell and OS. Use explicit invocation when a shell lacks suitable hooks.

## Shared core and presentation

The snapshot contains a Python CLI, Bash and Zsh adapters, Repository Rescue and ShellWatch modules, optional AI providers, and Qt/Tk desktop paths. Some runtime output still uses personality and presentation modules. The packaging manifest includes character artwork. Standalone Plain and Headless packaging and parity tests are future work.

Keep shell detection separate from OS detection. Share intent, diagnostics, repair plans, risk, approvals, execution, audit and learning across editions. Put package, filesystem, service/log, hardware, network and desktop operations in OS adapters. Use structured results to render concise neutral text, JSON or Crab Crew dialogue. Describe the correction, reason, real execution and verification outcome, and any approval or follow-up. Preserve safety, privacy, settings and audit history across distributions. Inspect and explain first, scope consent to the actual change, and verify after execution. Respect UAC, SIP and protected settings. Firmware flashing and automatic privilege escalation are outside this scope.

- **Crab Crew** is the full character experience.
- **Plain** is approved in principle for separate packaging after development. It should keep equivalent technical and educational capabilities, with a minimalist GUI if useful. It must install and run without mascot or entertainment dependencies. The current Professional personality remains part of Crab Crew.
- **Headless** is proposed. If approved, validate CLI/service operation without a display or TTY, machine-readable output, exit status and stdout/stderr.

Use one core and one version. M11 acceptance requires real installs, upgrades and uninstalls, interactive shell coverage, tested OS adapters and native integrations, and equivalent technical and security regressions for Crab Crew and Plain. Include Headless only if approved. Exact OS versions, edition names, installer choices and distribution terms remain open.

Sources. [Cross-Platform Support](https://app.notion.com/p/41e87759731b8195b9aeefd563af6aa3), [SoftShell Editions](https://app.notion.com/p/41e87759731b814abbabe4e3480f5633), [packaging manifest](../pyproject.toml), [current desktop architecture](M6_ARCHITECTURE.md).
