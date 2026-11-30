"""OS Adapters — Platform-specific functionality for SoftShell.

Separates core repair facts, execution, policy from OS integrations.
Provides portable structured diagnostic/repair events with neutral output renderer.
"""
from __future__ import annotations

from .base import (OSAdapter, OSCapabilities, PackageManager, ServiceManager,
                       PackageManagerType, ServiceManagerType)
from .linux import LinuxAdapter
from .windows import WindowsAdapter
from .macos import MacOSAdapter

__all__ = [
    "OSAdapter",
    "OSCapabilities", 
    "PackageManager",
    "ServiceManager",
    "PackageManagerType",
    "ServiceManagerType",
    "LinuxAdapter",
    "WindowsAdapter",
    "MacOSAdapter",
    "get_adapter",
    "get_platform_name",
]

import platform
import sys

_ADAPTER_CACHE: OSAdapter | None = None


def get_adapter() -> OSAdapter:
    """Get the appropriate OS adapter for the current platform."""
    global _ADAPTER_CACHE
    if _ADAPTER_CACHE is not None:
        return _ADAPTER_CACHE

    system = platform.system().lower()
    if system == "linux":
        _ADAPTER_CACHE = LinuxAdapter()
    elif system == "windows":
        _ADAPTER_CACHE = WindowsAdapter()
    elif system == "darwin":
        _ADAPTER_CACHE = MacOSAdapter()
    else:
        # Fallback to Linux adapter
        _ADAPTER_CACHE = LinuxAdapter()

    return _ADAPTER_CACHE


def get_platform_name() -> str:
    """Get normalized platform name."""
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    return system