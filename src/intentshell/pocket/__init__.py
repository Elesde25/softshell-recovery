"""Pocket Crab — Mobile companion for SoftShell.

Secure QR-code pairing, encrypted transport, scoped repair approvals,
multi-computer monitoring, and phone notifications.
"""
from __future__ import annotations

from .pairing import (PocketPairing, generate_pairing_qr, verify_pairing_code,
                       get_pairing, list_pairings, remove_pairing,
                       update_pairing_last_seen, update_pairing_scopes,
                       disable_pairing, get_active_session, clear_active_session,
                       get_connectivity_info)
from .server import PocketServer, create_pocket_server
from .tokens import PocketTokenManager, ApprovalToken, TokenScope, get_token_manager
from .notifications import PocketNotifier, NotificationPayload, broadcast_incident
from .pwa import PocketPWA, generate_pwa_manifest, write_pwa_assets

__all__ = [
    "PocketPairing",
    "generate_pairing_qr",
    "verify_pairing_code",
    "get_pairing",
    "list_pairings",
    "remove_pairing",
    "update_pairing_last_seen",
    "update_pairing_scopes",
    "disable_pairing",
    "get_active_session",
    "clear_active_session",
    "get_connectivity_info",
    "PocketServer",
    "create_pocket_server",
    "PocketTokenManager",
    "ApprovalToken",
    "TokenScope",
    "get_token_manager",
    "PocketNotifier",
    "NotificationPayload",
    "broadcast_incident",
    "PocketPWA",
    "generate_pwa_manifest",
    "write_pwa_assets",
]