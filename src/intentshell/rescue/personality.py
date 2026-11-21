"""Personality event adapter for Rescue."""
from __future__ import annotations
from ..config import load_config
from ..personality.engine import get_engine

def rescue_quip(event: str, context: dict | None = None) -> str:
    """Get mascot quip for rescue event. event: rescue_scan, rescue_plan, rescue_install, rescue_build, rescue_verify"""
    try:
        cfg = load_config()
        eng = get_engine(cfg)
        return eng.quip(event, context=context)
    except Exception:
        return ""
