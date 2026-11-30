"""Pocket Crab server — PWA backend API for mobile companion.

Provides HTTP endpoints for:
- Device pairing (QR code verification)
- Scoped approval token issuance/verification
- ShellWatch incident notifications
- ShellSpeak explanations
- Shell School progress
- Multi-computer status monitoring
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional, Callable, Any
from urllib.parse import urlparse, parse_qs

from .pairing import (
    PocketPairing,
    generate_pairing_qr,
    verify_pairing_code,
    get_pairing,
    list_pairings,
    remove_pairing,
    update_pairing_last_seen,
    update_pairing_scopes,
    disable_pairing,
    get_active_session,
    clear_active_session,
    _get_connectivity_host,
    _get_tailscale_ip,
)
from .tokens import (
    PocketTokenManager,
    ApprovalToken,
    TokenScope,
    get_token_manager,
)
from .notifications import PocketNotifier, NotificationPayload


class PocketRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler for Pocket Crab API."""

    # Dependencies injected via class attributes
    pocket_server: "PocketServer" = None  # type: ignore

    def _send_json(self, status: int, data: dict) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        self.wfile.write(json.dumps(data, separators=(",", ":")).encode())

    def _send_error(self, status: int, message: str, details: str = "") -> None:
        self._send_json(status, {"error": message, "details": details})

    def _require_auth(self) -> Optional[str]:
        """Extract and validate device ID from Authorization header.
        Returns device_id if valid, None otherwise.
        """
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None
        token = auth[7:]
        # Verify token and get device_id
        tm = get_token_manager()
        verified = tm.verify_token(token)
        if not verified:
            return None
        return verified.device_id

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "pocket-crab", "version": "1.0"})

        elif path == "/api/pairing/status":
            session = get_active_session()
            if session:
                self._send_json(200, {
                    "active": True,
                    "code": session.code,
                    "expires_at": session.expires_at,
                    "qr_data": session.qr_data,
                })
            else:
                self._send_json(200, {"active": False})

        elif path == "/api/pairing/list":
            pairings = list_pairings()
            self._send_json(200, {
                "devices": [
                    {
                        "device_id": p.device_id,
                        "device_name": p.device_name,
                        "paired_at": p.paired_at,
                        "last_seen": p.last_seen,
                        "enabled": p.enabled,
                        "scopes": p.scopes,
                    }
                    for p in pairings
                ]
            })

        elif path == "/api/status":
            # Multi-computer status summary
            server = self.pocket_server
            status = server.get_status_summary() if server else {}
            self._send_json(200, status)

        elif path == "/api/incidents":
            # ShellWatch incidents
            server = self.pocket_server
            incidents = server.get_incidents() if server else []
            self._send_json(200, {"incidents": incidents})

        elif path == "/api/shellspeak":
            # ShellSpeak explanation
            query = parse_qs(parsed.query)
            cmd = query.get("command", [""])[0]
            if cmd:
                from ..shellspeak import explain_for_cli
                explanation = explain_for_cli(cmd)
                self._send_json(200, {"command": cmd, "explanation": explanation})
            else:
                self._send_error(400, "Missing 'command' parameter")

        elif path == "/api/school/progress":
            # Shell School progress
            server = self.pocket_server
            progress = server.get_school_progress() if server else {}
            self._send_json(200, progress)

        else:
            self._send_error(404, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        # Read request body
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length else "{}"
        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            self._send_error(400, "Invalid JSON")
            return

        if path == "/api/pairing/verify":
            # Verify pairing code from mobile app
            code = data.get("code", "")
            session_id = data.get("session_id", "")
            device_public_key = data.get("public_key", "")
            device_name = data.get("device_name", "")

            pairing = verify_pairing_code(code, session_id, device_public_key, device_name)
            if pairing:
                self._send_json(200, {
                    "success": True,
                    "device_id": pairing.device_id,
                    "device_name": pairing.device_name,
                    "encryption_key": pairing.encryption_key,
                    "scopes": pairing.scopes,
                })
            else:
                self._send_error(400, "Invalid or expired pairing code")

        elif path == "/api/pairing/initiate":
            # Initiate new pairing (from desktop CLI)
            device_name = data.get("device_name", "")
            qr_data, session = generate_pairing_qr(device_name)
            self._send_json(200, {
                "qr_data": qr_data,
                "code": session.code,
                "expires_at": session.expires_at,
            })

        elif path == "/api/tokens/issue":
            # Issue approval token (requires auth)
            device_id = self._require_auth()
            if not device_id:
                self._send_error(401, "Invalid or expired token")
                return

            scope_str = data.get("scope", "")
            try:
                scope = TokenScope(scope_str)
            except ValueError:
                self._send_error(400, f"Invalid scope: {scope_str}")
                return

            tm = get_token_manager()
            incident_id = data.get("incident_id", "")
            plan_hash = data.get("plan_hash", "")
            ttl = data.get("ttl")
            metadata = data.get("metadata", {})

            token_str, token = tm.issue_token(
                device_id=device_id,
                scope=scope,
                incident_id=incident_id,
                plan_hash=plan_hash,
                ttl=ttl,
                metadata=metadata,
            )
            self._send_json(200, {
                "token": token_str,
                "token_id": token.token_id,
                "expires_at": token.expires_at,
                "scope": token.scope.value,
            })

        elif path == "/api/tokens/verify":
            # Verify and consume a token
            token_str = data.get("token", "")
            if not token_str:
                self._send_error(400, "Missing token")
                return

            tm = get_token_manager()
            token = tm.verify_token(token_str)
            if token:
                self._send_json(200, {
                    "valid": True,
                    "token_id": token.token_id,
                    "scope": token.scope.value,
                    "device_id": token.device_id,
                    "incident_id": token.incident_id,
                    "plan_hash": token.plan_hash,
                    "metadata": token.metadata,
                })
            else:
                self._send_json(400, {"valid": False, "error": "Invalid or expired token"})

        elif path == "/api/tokens/revoke":
            # Revoke a token
            device_id = self._require_auth()
            if not device_id:
                self._send_error(401, "Invalid or expired token")
                return

            token_id = data.get("token_id", "")
            if not token_id:
                self._send_error(400, "Missing token_id")
                return

            tm = get_token_manager()
            # Verify token belongs to this device
            # (In practice, we'd check ownership)
            success = tm.revoke_token(token_id)
            self._send_json(200, {"success": success})

        elif path == "/api/notifications/send":
            # Send notification to device (from ShellWatch, etc.)
            device_id = data.get("device_id", "")
            if not device_id:
                self._send_error(400, "Missing device_id")
                return

            notifier = self.pocket_server.notifier if self.pocket_server else None
            if not notifier:
                self._send_error(503, "Notifier not available")
                return

            notification = NotificationPayload(
                title=data.get("title", "SoftShell"),
                body=data.get("body", ""),
                severity=data.get("severity", "info"),
                incident_id=data.get("incident_id", ""),
                action=data.get("action"),
                action_data=data.get("action_data", {}),
            )

            success = notifier.send(device_id, notification)
            self._send_json(200, {"success": success})

        elif path == "/api/device/heartbeat":
            # Device heartbeat - update last_seen
            device_id = self._require_auth()
            if not device_id:
                self._send_error(401, "Invalid or expired token")
                return

            update_pairing_last_seen(device_id)
            pairing = get_pairing(device_id)
            if pairing:
                self._send_json(200, {"enabled": pairing.enabled, "scopes": pairing.scopes})
            else:
                self._send_error(404, "Device not found")

        else:
            self._send_error(404, "Not found")


class PocketServer:
    """Pocket Crab HTTP server for mobile companion API."""

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 8765,
        connectivity_mode: str = "auto",
        shellwatch_bridge: Optional[Callable] = None,
        rescue_bridge: Optional[Callable] = None,
        schoolspeak_bridge: Optional[Callable] = None,
    ):
        # Always bind to 0.0.0.0 to accept connections from all interfaces
        # The connectivity_mode affects the advertised host in QR codes and API
        self.host = host
        self.port = port
        self.connectivity_mode = connectivity_mode
        self.shellwatch_bridge = shellwatch_bridge
        self.rescue_bridge = rescue_bridge
        self.schoolspeak_bridge = schoolspeak_bridge
        self.notifier = PocketNotifier()
        self._server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

        # Inject self into handler
        PocketRequestHandler.pocket_server = self

    def start(self) -> None:
        """Start the server in a background thread."""
        if self._running:
            return

        self._server = HTTPServer((self.host, self.port), PocketRequestHandler)
        self._thread = threading.Thread(target=self._run, daemon=True, name="pocket-server")
        self._running = True
        self._thread.start()

    def _run(self) -> None:
        try:
            self._server.serve_forever()
        except Exception:
            pass
        finally:
            self._running = False

    def stop(self) -> None:
        """Stop the server."""
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        self._running = False

    def get_status_summary(self) -> dict[str, Any]:
        """Get multi-computer status summary."""
        # This would integrate with ShellWatch, Rescue, etc.
        pairings = list_pairings()
        return {
            "paired_devices": len(pairings),
            "devices": [
                {
                    "device_id": p.device_id,
                    "device_name": p.device_name,
                    "last_seen": p.last_seen,
                    "enabled": p.enabled,
                    "online": (time.time() - p.last_seen) < 300,  # 5 min
                }
                for p in pairings
            ],
            "shellwatch": self._get_shellwatch_status(),
            "rescue": self._get_rescue_status(),
        }

    def _get_shellwatch_status(self) -> dict:
        if self.shellwatch_bridge:
            try:
                return self.shellwatch_bridge("status")
            except Exception:
                pass
        return {"active": False, "incidents": 0}

    def _get_rescue_status(self) -> dict:
        if self.rescue_bridge:
            try:
                return self.rescue_bridge("status")
            except Exception:
                pass
        return {"active": False}

    def get_incidents(self) -> list[dict]:
        """Get current ShellWatch incidents."""
        if self.shellwatch_bridge:
            try:
                return self.shellwatch_bridge("incidents")
            except Exception:
                pass
        return []

    def get_school_progress(self) -> dict:
        """Get Shell School progress for all paired devices."""
        # Placeholder - would query learning DB
        return {
            "tracks_completed": 0,
            "lessons_completed": 0,
            "achievements": [],
            "current_streak": 0,
        }


def create_pocket_server(
    host: str = "0.0.0.0",
    port: int = 8765,
    connectivity_mode: str = "auto",
    **bridges
) -> PocketServer:
    """Factory function to create PocketServer."""
    return PocketServer(host=host, port=port, connectivity_mode=connectivity_mode, **bridges)