"""Pocket Crab pairing — QR code based secure device pairing.

Uses short-lived pairing codes displayed as QR codes. The mobile app
scans the QR code, establishes an encrypted channel, and registers
as a trusted peer for scoped approvals and notifications.

Connectivity modes:
- local: Direct LAN connection (default, works on same network)
- tailscale: Tailscale mesh VPN (encrypted, works across networks, zero-config)
- auto: Prefer Tailscale if available, fallback to local
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..config import data_dir


@dataclass
class PocketPairing:
    """Represents a paired Pocket Crab device."""
    device_id: str
    device_name: str
    public_key: str           # Base64 encoded Ed25519 public key
    paired_at: float
    last_seen: float
    enabled: bool = True
    # Scoped permissions this device has
    scopes: list[str] = field(default_factory=list)
    # Encryption key for this pairing (derived from pairing secret)
    encryption_key: str = ""  # Base64 encoded


@dataclass
class PairingSession:
    """Active pairing session awaiting mobile confirmation."""
    session_id: str
    code: str                 # 6-digit pairing code
    qr_data: str              # Full QR payload (base64 JSON)
    created_at: float
    expires_at: float
    device_name: str = ""     # Optional: provided by mobile
    public_key: str = ""      # Mobile's public key (base64)
    connectivity_mode: str = "auto"  # local, tailscale, auto


# In-memory pairing sessions (single active at a time)
_active_session: Optional[PairingSession] = None


def _pairings_path() -> Path:
    return data_dir() / "pocket_pairings.json"


def _load_pairings() -> dict[str, PocketPairing]:
    path = _pairings_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        pairings = {}
        for device_id, p in data.items():
            pairings[device_id] = PocketPairing(**p)
        return pairings
    except Exception:
        return {}


def _save_pairings(pairings: dict[str, PocketPairing]) -> None:
    path = _pairings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {k: v.__dict__ for k, v in pairings.items()}
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _get_tailscale_ip() -> Optional[str]:
    """Get the Tailscale IP address if Tailscale is running."""
    try:
        result = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except Exception:
        pass
    return None


def _get_local_host() -> str:
    """Get the local host address for QR code."""
    # Try to get non-loopback IP
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"


def _get_connectivity_host(mode: str = "auto") -> str:
    """Get the host address based on connectivity mode.

    Args:
        mode: "local", "tailscale", or "auto"
    """
    if mode in ("tailscale", "auto"):
        ts_ip = _get_tailscale_ip()
        if ts_ip:
            return ts_ip
    if mode == "tailscale":
        # Tailscale requested but not available
        return "tailscale-unavailable"
    return _get_local_host()


def _get_pocket_port() -> int:
    """Get the Pocket Crab server port."""
    # Default port - configurable via config later
    return 8765


def get_connectivity_info() -> dict:
    """Get connectivity information for Pocket Crab."""
    ts_ip = _get_tailscale_ip()
    local_ip = _get_local_host()

    return {
        "tailscale_available": ts_ip is not None,
        "tailscale_ip": ts_ip,
        "local_ip": local_ip,
        "recommended_mode": "tailscale" if ts_ip else "local",
    }


def generate_pairing_qr(device_name: str = "", connectivity_mode: str = "auto") -> tuple[str, PairingSession]:
    """Generate a new pairing QR code and session.

    Returns:
        (qr_data_base64, session) - QR data for display, and session object
    """
    global _active_session

    # Generate 6-digit pairing code
    code = f"{secrets.randbelow(1000000):06d}"
    session_id = secrets.token_urlsafe(16)

    # Determine host based on connectivity mode
    host = _get_connectivity_host(connectivity_mode)

    # QR payload contains everything mobile needs to connect
    qr_payload = {
        "v": 1,                          # protocol version
        "type": "pair",
        "host": host,
        "port": _get_pocket_port(),
        "code": code,
        "session_id": session_id,
        "timestamp": time.time(),
        "connectivity_mode": connectivity_mode,
    }

    qr_json = json.dumps(qr_payload, separators=(",", ":"))
    qr_data_b64 = base64.urlsafe_b64encode(qr_json.encode()).decode()

    # Create session
    session = PairingSession(
        session_id=session_id,
        code=code,
        qr_data=qr_data_b64,
        created_at=time.time(),
        expires_at=time.time() + 300,  # 5 minutes
        device_name=device_name,
        connectivity_mode=connectivity_mode,
    )
    _active_session = session

    return qr_data_b64, session


def verify_pairing_code(code: str, session_id: str, device_public_key: str, device_name: str = "") -> Optional[PocketPairing]:
    """Verify a pairing code and create a permanent pairing.

    Called when mobile app submits the pairing code.
    """
    global _active_session

    if _active_session is None:
        return None

    if _active_session.session_id != session_id:
        return None

    if _active_session.code != code:
        return None

    if time.time() > _active_session.expires_at:
        _active_session = None
        return None

    # Create permanent pairing
    device_id = hashlib.sha256(device_public_key.encode()).hexdigest()[:16]
    pairing = PocketPairing(
        device_id=device_id,
        device_name=device_name or _active_session.device_name or f"Device {device_id[:8]}",
        public_key=device_public_key,
        paired_at=time.time(),
        last_seen=time.time(),
        enabled=True,
        scopes=["notify", "approve:low", "approve:medium"],  # Default scopes
        encryption_key=_derive_encryption_key(_active_session.code, device_public_key),
    )

    # Save pairing
    pairings = _load_pairings()
    pairings[device_id] = pairing
    _save_pairings(pairings)

    # Clear active session
    _active_session = None

    return pairing


def _derive_encryption_key(pairing_code: str, device_public_key: str) -> str:
    """Derive encryption key from pairing secret."""
    secret = f"{pairing_code}:{device_public_key}:SoftShell-Pocket-v1"
    key = hashlib.sha256(secret.encode()).digest()
    return base64.urlsafe_b64encode(key).decode()


def get_pairing(device_id: str) -> Optional[PocketPairing]:
    """Get a saved pairing by device ID."""
    pairings = _load_pairings()
    return pairings.get(device_id)


def list_pairings() -> list[PocketPairing]:
    """List all saved pairings."""
    return list(_load_pairings().values())


def remove_pairing(device_id: str) -> bool:
    """Remove a pairing."""
    pairings = _load_pairings()
    if device_id in pairings:
        del pairings[device_id]
        _save_pairings(pairings)
        return True
    return False


def update_pairing_last_seen(device_id: str) -> bool:
    """Update last_seen timestamp for a pairing."""
    pairings = _load_pairings()
    if device_id in pairings:
        pairings[device_id].last_seen = time.time()
        _save_pairings(pairings)
        return True
    return False


def update_pairing_scopes(device_id: str, scopes: list[str]) -> bool:
    """Update scopes for a pairing."""
    pairings = _load_pairings()
    if device_id in pairings:
        pairings[device_id].scopes = scopes
        _save_pairings(pairings)
        return True
    return False


def disable_pairing(device_id: str) -> bool:
    """Disable a pairing without removing it."""
    pairings = _load_pairings()
    if device_id in pairings:
        pairings[device_id].enabled = False
        _save_pairings(pairings)
        return True
    return False


def get_active_session() -> Optional[PairingSession]:
    """Get the current active pairing session."""
    global _active_session
    if _active_session and time.time() > _active_session.expires_at:
        _active_session = None
    return _active_session


def clear_active_session() -> None:
    """Clear the active pairing session."""
    global _active_session
    _active_session = None