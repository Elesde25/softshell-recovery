"""Pocket Crab notifications — Phone notification delivery.

Supports multiple delivery backends:
- Web Push (VAPID) for PWA
- Local desktop notifications (fallback)
- Email (optional)
- Future: FCM/APNs for native apps
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Callable

from ..config import data_dir


@dataclass
class NotificationPayload:
    """Notification payload for Pocket Crab."""
    title: str
    body: str
    severity: str = "info"          # info | warning | critical
    incident_id: str = ""           # Associated ShellWatch incident
    action: Optional[str] = None    # Action button: "approve" | "dismiss" | "view"
    action_data: dict = field(default_factory=dict)  # Data for action
    timestamp: float = field(default_factory=time.time)
    device_id: str = ""             # Target device


class PocketNotifier:
    """Manages notification delivery to paired Pocket Crab devices."""

    def __init__(self):
        self._delivery_backends: list[Callable[[str, NotificationPayload], bool]] = []
        self._push_subscriptions: dict[str, dict] = {}  # device_id -> subscription
        self._load_subscriptions()
        self._register_default_backends()

    def _subscriptions_path(self) -> Path:
        return data_dir() / "pocket_push_subscriptions.json"

    def _load_subscriptions(self) -> None:
        path = self._subscriptions_path()
        if path.exists():
            try:
                self._push_subscriptions = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                self._push_subscriptions = {}

    def _save_subscriptions(self) -> None:
        path = self._subscriptions_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self._push_subscriptions, indent=2), encoding="utf-8")

    def _register_default_backends(self) -> None:
        # Desktop notification backend (always available)
        self._delivery_backends.append(self._send_desktop_notification)

    def register_push_subscription(self, device_id: str, subscription: dict) -> None:
        """Register a Web Push subscription for a device."""
        self._push_subscriptions[device_id] = subscription
        self._save_subscriptions()

    def unregister_push_subscription(self, device_id: str) -> None:
        if device_id in self._push_subscriptions:
            del self._push_subscriptions[device_id]
            self._save_subscriptions()

    def send(self, device_id: str, notification: NotificationPayload) -> bool:
        """Send notification to a device via all available backends."""
        notification.device_id = device_id
        success = False

        for backend in self._delivery_backends:
            try:
                if backend(device_id, notification):
                    success = True
            except Exception:
                pass

        # Try Web Push if available
        if device_id in self._push_subscriptions:
            try:
                if self._send_web_push(device_id, notification):
                    success = True
            except Exception:
                pass

        return success

    def _send_desktop_notification(self, device_id: str, notification: NotificationPayload) -> bool:
        """Send via local desktop notification system (libnotify/macOS/Windows)."""
        try:
            # Use notify-send on Linux
            urgency = "normal"
            if notification.severity == "critical":
                urgency = "critical"
            elif notification.severity == "warning":
                urgency = "normal"

            cmd = [
                "notify-send",
                f"--urgency={urgency}",
                f"--app-name=SoftShell Pocket",
                notification.title,
                notification.body,
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=5)
            return result.returncode == 0
        except Exception:
            return False

    def _send_web_push(self, device_id: str, notification: NotificationPayload) -> bool:
        """Send via Web Push (VAPID)."""
        # This would use pywebpush or similar
        # Placeholder for now - requires VAPID keys and pywebpush package
        subscription = self._push_subscriptions.get(device_id)
        if not subscription:
            return False

        # Would implement actual Web Push here
        # import webpush
        # webpush.webpush(...)
        return False

    def broadcast(self, notification: NotificationPayload, filter_online: bool = True) -> int:
        """Broadcast notification to all paired devices."""
        from .pairing import list_pairings
        pairings = list_pairings()
        count = 0
        for pairing in pairings:
            if not pairing.enabled:
                continue
            if filter_online and (time.time() - pairing.last_seen) > 300:
                continue
            if self.send(pairing.device_id, notification):
                count += 1
        return count

    def broadcast_incident(self, incident: dict, filter_online: bool = True) -> int:
        """Broadcast a ShellWatch incident as a notification."""
        # Determine severity label
        severity_map = {"high": "critical", "medium": "warning", "low": "info"}
        severity = severity_map.get(incident.get("severity", "medium"), "info")
        
        notification = NotificationPayload(
            title=f"SoftShell: {incident.get('app', 'System')} alert",
            body=incident.get("evidence", "")[:200],
            severity=severity,
            incident_id=incident.get("id", ""),
            action="view",
            action_data={"incident_id": incident.get("id", "")},
        )
        return self.broadcast(notification, filter_online)


# Global notifier instance
_notifier: Optional[PocketNotifier] = None


def get_notifier() -> PocketNotifier:
    global _notifier
    if _notifier is None:
        _notifier = PocketNotifier()
    return _notifier


def set_notifier(notifier: PocketNotifier) -> None:
    global _notifier
    _notifier = notifier


def broadcast_incident(incident: dict, filter_online: bool = True) -> int:
    """Convenience function to broadcast a ShellWatch incident to all paired Pocket devices."""
    notifier = get_notifier()
    return notifier.broadcast_incident(incident, filter_online)