"""SoftShell Repository Rescue — No repository left behind.

Modular components:
  scanner      - repository discovery
  manifests    - manifest parsers
  inspector    - environment inspection
  analyzer     - dependency analysis
  planner      - recovery planning
  executor     - execution controller + journal
  verifier     - launch verification
  journal      - repair journal persistence
  recipe       - recipe exporter
  personality  - personality event adapter
"""

__version__ = "0.4.0"

from .scanner import scan, ScanResult
from .planner import plan, RecoveryPlan
from .executor import execute

__all__ = ["scan", "plan", "execute", "ScanResult", "RecoveryPlan"]
