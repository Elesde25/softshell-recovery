"""SoftShell personality engine — rendering layer only.

All technical decisions (analyzer, risk, approval, execution) are independent.
Personality only affects how messages are phrased.
"""
from .engine import PersonalityEngine, get_engine

__all__ = ["PersonalityEngine", "get_engine"]
