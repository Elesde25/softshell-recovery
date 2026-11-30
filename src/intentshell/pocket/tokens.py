"""Pocket Crab tokens — Scoped, short-lived approval tokens.

Tokens are issued by the Pocket server for specific approval actions.
They are bound to a device, scope, incident, and have a TTL.
Replay prevention via nonce tracking.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

from ..config import data_dir


class TokenScope(str, Enum):
    """Scopes for Pocket approval tokens."""
    # Notification only
    NOTIFY = "notify"
    # Approve low-risk repairs
    APPROVE_LOW = "approve:low"
    # Approve medium-risk repairs
    APPROVE_MEDIUM = "approve:medium"
    # Approve high-risk repairs (requires explicit user consent each time)
    APPROVE_HIGH = "approve:high"
    # ShellWatch incident acknowledgment
    ACK_INCIDENT = "ack:incident"
    # ShellWatch incident dismissal
    DISMISS_INCIDENT = "dismiss:incident"
    # Repository Rescue approval
    RESCUE_APPROVE = "rescue:approve"
    # ShellSpeak explanation request
    EXPLAIN = "explain"
    # Shell School progress query
    SCHOOL_PROGRESS = "school:progress"


@dataclass
class ApprovalToken:
    """A scoped approval token for Pocket Crab."""
    token_id: str                    # Unique token identifier
    device_id: str                   # Paired device ID
    scope: TokenScope                # What this token authorizes
    incident_id: str = ""            # Associated incident (if any)
    plan_hash: str = ""              # Hash of repair plan (for approve scopes)
    created_at: float = field(default_factory=time.time)
    expires_at: float = 0            # Expiration timestamp
    nonce: str = ""                  # One-time use nonce
    used: bool = False               # Whether token has been consumed
    metadata: dict = field(default_factory=dict)  # Extra context


class PocketTokenManager:
    """Manages scoped approval tokens for Pocket Crab."""

    TOKEN_TTL = 600  # 10 minutes default
    HIGH_RISK_TTL = 300  # 5 minutes for high-risk
    NONCE_WINDOW = 3600  # Track nonces for 1 hour

    def __init__(self, secret_key: Optional[bytes] = None):
        self.secret_key = secret_key or self._get_or_create_secret()
        self._nonce_store: dict[str, float] = {}  # nonce -> expiry
        self._token_store: dict[str, ApprovalToken] = {}  # token_id -> token
        self._db_path = data_dir() / "pocket_tokens.db"
        self._init_db()
        self._load_from_db()

    def _init_db(self) -> None:
        """Initialize SQLite database for token persistence."""
        import sqlite3
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tokens (
                    token_id TEXT PRIMARY KEY,
                    device_id TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    incident_id TEXT,
                    plan_hash TEXT,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL,
                    nonce TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0,
                    metadata TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS nonces (
                    nonce TEXT PRIMARY KEY,
                    expires_at REAL NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tokens_device ON tokens(device_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tokens_expires ON tokens(expires_at)")

    def _load_from_db(self) -> None:
        """Load tokens and nonces from database."""
        import sqlite3
        now = time.time()
        with sqlite3.connect(self._db_path) as conn:
            conn.row_factory = sqlite3.Row
            # Load nonces
            for row in conn.execute("SELECT nonce, expires_at FROM nonces WHERE expires_at > ?", (now,)):
                self._nonce_store[row['nonce']] = row['expires_at']
            # Load tokens
            for row in conn.execute("SELECT * FROM tokens WHERE expires_at > ?", (now,)):
                token = ApprovalToken(
                    token_id=row['token_id'],
                    device_id=row['device_id'],
                    scope=TokenScope(row['scope']),
                    incident_id=row['incident_id'] or '',
                    plan_hash=row['plan_hash'] or '',
                    created_at=row['created_at'],
                    expires_at=row['expires_at'],
                    nonce=row['nonce'],
                    used=bool(row['used']),
                    metadata=json.loads(row['metadata']) if row['metadata'] else {},
                )
                self._token_store[token.token_id] = token
                if not token.used:
                    self._nonce_store[token.nonce] = token.expires_at

    def _save_token(self, token: ApprovalToken) -> None:
        """Save token to database."""
        import sqlite3
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO tokens
                (token_id, device_id, scope, incident_id, plan_hash,
                 created_at, expires_at, nonce, used, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                token.token_id, token.device_id, token.scope.value,
                token.incident_id, token.plan_hash,
                token.created_at, token.expires_at,
                token.nonce, int(token.used),
                json.dumps(token.metadata),
            ))

    def _save_nonce(self, nonce: str, expires_at: float) -> None:
        """Save nonce to database."""
        import sqlite3
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO nonces (nonce, expires_at) VALUES (?, ?)",
                (nonce, expires_at),
            )

    def _delete_token(self, token_id: str) -> None:
        """Delete token from database."""
        import sqlite3
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("DELETE FROM tokens WHERE token_id = ?", (token_id,))

    def _delete_nonce(self, nonce: str) -> None:
        """Delete nonce from database."""
        import sqlite3
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("DELETE FROM nonces WHERE nonce = ?", (nonce,))

    def _get_or_create_secret(self) -> bytes:
        """Get or create the token signing secret."""
        secret_path = data_dir() / "pocket_token_secret"
        if secret_path.exists():
            return secret_path.read_bytes()
        secret = secrets.token_bytes(32)
        secret_path.parent.mkdir(parents=True, exist_ok=True)
        secret_path.write_bytes(secret)
        secret_path.chmod(0o600)
        return secret

    def _sign(self, payload: bytes) -> str:
        """Sign payload with HMAC-SHA256."""
        sig = hmac.new(self.secret_key, payload, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(sig).decode().rstrip("=")

    def _verify(self, payload: bytes, signature: str) -> bool:
        """Verify HMAC signature."""
        expected = self._sign(payload)
        return hmac.compare_digest(expected, signature)

    def _cleanup_expired(self) -> None:
        """Remove expired nonces and tokens."""
        now = time.time()
        # Clean nonces
        expired_nonces = [n for n, exp in self._nonce_store.items() if exp < now]
        for n in expired_nonces:
            del self._nonce_store[n]
        # Clean tokens
        expired_tokens = [t for t, tok in self._token_store.items() if tok.expires_at < now]
        for t in expired_tokens:
            del self._token_store[t]

    def issue_token(
        self,
        device_id: str,
        scope: TokenScope,
        incident_id: str = "",
        plan_hash: str = "",
        ttl: Optional[int] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[str, ApprovalToken]:
        """Issue a new approval token.

        Returns:
            (token_string, token_object) - The encoded token and its parsed form
        """
        self._cleanup_expired()

        token_id = secrets.token_urlsafe(16)
        nonce = secrets.token_urlsafe(16)
        now = time.time()

        if ttl is None:
            if scope == TokenScope.APPROVE_HIGH:
                ttl = self.HIGH_RISK_TTL
            else:
                ttl = self.TOKEN_TTL

        token = ApprovalToken(
            token_id=token_id,
            device_id=device_id,
            scope=scope,
            incident_id=incident_id,
            plan_hash=plan_hash,
            created_at=now,
            expires_at=now + ttl,
            nonce=nonce,
            used=False,
            metadata=metadata or {},
        )

        # Encode token
        payload = {
            "tid": token_id,
            "did": device_id,
            "scp": scope.value,
            "inc": incident_id,
            "ph": plan_hash,
            "iat": int(now),
            "exp": int(token.expires_at),
            "nce": nonce,
            "meta": metadata or {},
        }
        payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
        signature = self._sign(payload_bytes)
        token_string = base64.urlsafe_b64encode(payload_bytes).decode() + "." + signature

        # Store for verification
        token = ApprovalToken(
            token_id=token_id,
            device_id=device_id,
            scope=scope,
            incident_id=incident_id,
            plan_hash=plan_hash,
            created_at=now,
            expires_at=now + ttl,
            nonce=nonce,
            used=False,
            metadata=metadata or {},
        )
        self._token_store[token_id] = token
        self._nonce_store[nonce] = token.expires_at
        self._save_token(token)
        self._save_nonce(nonce, token.expires_at)

        return token_string, token

    def verify_token(self, token_string: str) -> Optional[ApprovalToken]:
        """Verify and consume a token.

        Returns the token if valid and not used, None otherwise.
        """
        self._cleanup_expired()

        try:
            # Split token and signature
            if "." not in token_string:
                return None
            payload_b64, signature = token_string.rsplit(".", 1)
            payload_bytes = base64.urlsafe_b64decode(payload_b64 + "==")
            payload = json.loads(payload_bytes)

            # Verify signature
            if not self._verify(payload_bytes, signature):
                return None

            token_id = payload.get("tid")
            if not token_id or token_id not in self._token_store:
                return None

            token = self._token_store[token_id]

            # Check expiration
            if time.time() > token.expires_at:
                return None

            # Check nonce (replay prevention)
            nonce = payload.get("nce")
            if nonce not in self._nonce_store:
                return None  # Already used or expired

            # Check scope matches
            if token.scope.value != payload.get("scp"):
                return None

            # Check device matches
            if token.device_id != payload.get("did"):
                return None

            # Mark nonce as used
            del self._nonce_store[nonce]
            self._delete_nonce(nonce)
            token.used = True
            self._save_token(token)

            return token

        except Exception:
            return None

    def peek_token(self, token_string: str) -> Optional[ApprovalToken]:
        """Verify token without consuming (for preview)."""
        self._cleanup_expired()

        try:
            if "." not in token_string:
                return None
            payload_b64, signature = token_string.rsplit(".", 1)
            payload_bytes = base64.urlsafe_b64decode(payload_b64 + "==")
            payload = json.loads(payload_bytes)

            if not self._verify(payload_bytes, signature):
                return None

            token_id = payload.get("tid")
            if not token_id or token_id not in self._token_store:
                return None

            token = self._token_store[token_id]

            if time.time() > token.expires_at:
                return None

            return token

        except Exception:
            return None

    def revoke_token(self, token_id: str) -> bool:
        """Revoke a token by ID."""
        if token_id in self._token_store:
            token = self._token_store[token_id]
            # Remove nonce to prevent replay
            if token.nonce in self._nonce_store:
                del self._nonce_store[token.nonce]
                self._delete_nonce(token.nonce)
            del self._token_store[token_id]
            self._delete_token(token_id)
            return True
        return False

    def revoke_all_for_device(self, device_id: str) -> int:
        """Revoke all tokens for a device. Returns count."""
        revoked = 0
        to_revoke = [tid for tid, tok in self._token_store.items() if tok.device_id == device_id]
        for tid in to_revoke:
            self.revoke_token(tid)
            revoked += 1
        return revoked

    def list_active_tokens(self, device_id: Optional[str] = None) -> list[ApprovalToken]:
        """List active (non-expired, unused) tokens."""
        self._cleanup_expired()
        now = time.time()
        tokens = []
        for token in self._token_store.values():
            if token.used or token.expires_at < now:
                continue
            if device_id and token.device_id != device_id:
                continue
            tokens.append(token)
        return tokens


# Global token manager instance
_token_manager: Optional[PocketTokenManager] = None


def get_token_manager() -> PocketTokenManager:
    global _token_manager
    if _token_manager is None:
        _token_manager = PocketTokenManager()
    return _token_manager


def set_token_manager(manager: PocketTokenManager) -> None:
    global _token_manager
    _token_manager = manager