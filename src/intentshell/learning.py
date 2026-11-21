"""Local learning system (SQLite).

Remembers approved corrections, generalizes them into conservative
templates, tracks success/failure, and stores user preferences.  Learned
rules are inspected/managed via `intent rules`.  Generalization is
deliberately narrow: only "shape" changes (adding ./, sudo, quoting,
same-extension file swaps) become templates; everything else is stored
as an exact pair.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from pathlib import Path

from .config import data_dir

__all__ = [
    "LearningStore", "db_path", "generalize", "pending_path",
    "write_pending", "read_pending", "clear_pending",
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS corrections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    shell TEXT,
    mode TEXT,
    original TEXT NOT NULL,
    corrected TEXT NOT NULL,
    category TEXT,
    rule_id TEXT,
    confidence REAL,
    risk TEXT,
    action TEXT,            -- auto | approved | suggested | rejected | observed
    success INTEGER         -- NULL unknown, 1 ok, 0 failed
);
CREATE TABLE IF NOT EXISTS learned_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    pattern TEXT NOT NULL,      -- template with {arg} placeholders
    replacement TEXT NOT NULL,  -- template with {arg} placeholders
    category TEXT,
    successes INTEGER NOT NULL DEFAULT 0,
    failures INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    note TEXT
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE INDEX IF NOT EXISTS idx_corrections_ts ON corrections(ts);
CREATE INDEX IF NOT EXISTS idx_corrections_corrected ON corrections(corrected);
"""


def db_path() -> Path:
    return data_dir() / "learning.db"


def pending_path() -> Path:
    return data_dir() / "pending.json"


def write_pending(correction_id: int, corrected: str) -> None:
    try:
        p = pending_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "id": correction_id, "corrected": corrected,
            "ts": time.time(),
        }), encoding="utf-8")
    except Exception:
        pass


def read_pending() -> dict | None:
    try:
        p = pending_path()
        if not p.exists():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        if time.time() - float(data.get("ts", 0)) > 3600:
            clear_pending()
            return None
        return data
    except Exception:
        return None


def clear_pending() -> None:
    try:
        pending_path().unlink()
    except OSError:
        pass


# --------------------------------------------------------------------------
# Template generalization
# --------------------------------------------------------------------------

_KNOWN_EXTS = (".sh", ".bash", ".zsh", ".py", ".pl", ".rb", ".js", ".deb",
               ".zip", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz", ".tar",
               ".gz", ".bz2", ".xz", ".7z", ".jar", ".whl", ".txt", ".md",
               ".json", ".toml", ".yaml", ".yml", ".cfg", ".ini", ".conf",
               ".log", ".sql", ".csv", ".html", ".css", ".xml", ".exe")


def _ext_of(token: str) -> str | None:
    low = token.lower()
    for ext in _KNOWN_EXTS:
        if low.endswith(ext):
            return ext
    return None


def _tokenize_simple(line: str) -> list[str]:
    try:
        import shlex
        return shlex.split(line, posix=True)
    except ValueError:
        return line.split()


def generalize(original: str, corrected: str) -> tuple[str, str] | None:
    """Turn an approved (original, corrected) pair into a template pair.

    Only conservative shapes are generalized:
      * adding a "./" prefix to a token
      * adding a "sudo" prefix
      * quoting a token that gained quotes
      * swapping one token for a same-extension token
    Returns (pattern, replacement) with {arg} placeholders, or None.
    """
    o = _tokenize_simple(original)
    c = _tokenize_simple(corrected)
    if not o or not c:
        return None

    # Shape 1: corrected == original with one extra leading token (sudo)
    if len(c) == len(o) + 1 and c[1:] == o and c[0] in ("sudo", "doas"):
        return ("{cmd}", f"{c[0]} {{cmd}}")
    # Shape 2: corrected == original with one extra token inserted at pos k
    if len(c) == len(o) + 1:
        for k in range(len(c)):
            if c[:k] + c[k + 1:] == o:
                inserted = c[k]
                if inserted in ("sudo", "doas", "-y", "-f", "-p", "--yes"):
                    pat = " ".join(o[:k] + ["{arg}"] + o[k:])
                    rep = " ".join(c[:k] + ["{arg}"] + c[k + 1:])
                    return (pat, rep)
                break
    # Shape 3: same length, exactly one token differs
    if len(c) == len(o):
        diffs = [i for i in range(len(o)) if o[i] != c[i]]
        if len(diffs) == 1:
            i = diffs[0]
            ot, ct = o[i], c[i]
            # ./ prefix added
            if ct == "./" + ot:
                pat = " ".join(o[:i] + ["{arg}"] + o[i + 1:])
                rep = " ".join(c[:i] + ["./{arg}"] + c[i + 1:])
                return (pat, rep)
            # same-extension swap (e.g. typo'd filename)
            eo, ec = _ext_of(ot), _ext_of(ct)
            if eo and eo == ec:
                pat = " ".join(o[:i] + ["{arg}"] + o[i + 1:])
                rep = " ".join(c[:i] + ["{arg}"] + c[i + 1:])
                return (pat, rep)
            # quoting added (token gained spaces -> quoted in corrected raw)
            if " " in ct and ot not in ct:
                pat = " ".join(o[:i] + ["{arg}"] + o[i + 1:])
                rep = " ".join(c[:i] + ["{arg}"] + c[i + 1:])
                return (pat, rep)
    return None


def _template_to_regex(pattern: str) -> re.Pattern:
    parts = pattern.split("{arg}")
    regex = r"^" + r"(.+?)".join(re.escape(p) for p in parts) + r"$"
    return re.compile(regex, re.DOTALL)


class LearningStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else db_path()
        self._conn: sqlite3.Connection | None = None

    def _connect(self) -> sqlite3.Connection:
        if self._conn is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.path), timeout=5)
            self._conn.row_factory = sqlite3.Row
            self._conn.executescript(_SCHEMA)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    # -- corrections -------------------------------------------------------
    def record_correction(self, *, original, corrected, category=None,
                          rule_id=None, confidence=None, risk=None,
                          action=None, shell=None, mode=None,
                          success=None) -> int | None:
        try:
            conn = self._connect()
            cur = conn.execute(
                "INSERT INTO corrections (ts, shell, mode, original, corrected,"
                " category, rule_id, confidence, risk, action, success)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (time.strftime("%Y-%m-%dT%H:%M:%S%z"), shell, mode, original,
                 corrected, category, rule_id, confidence, risk, action,
                 success),
            )
            conn.commit()
            return cur.lastrowid
        except Exception:
            return None

    def mark_success(self, correction_id: int, success: bool) -> None:
        try:
            conn = self._connect()
            conn.execute("UPDATE corrections SET success=? WHERE id=?",
                         (1 if success else 0, correction_id))
            conn.commit()
        except Exception:
            pass

    def history(self, limit: int = 50) -> list[dict]:
        try:
            conn = self._connect()
            rows = conn.execute(
                "SELECT * FROM corrections ORDER BY id DESC LIMIT ?",
                (limit,)).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def stats(self) -> dict:
        try:
            conn = self._connect()
            total = conn.execute("SELECT COUNT(*) c FROM corrections").fetchone()["c"]
            ok = conn.execute(
                "SELECT COUNT(*) c FROM corrections WHERE success=1").fetchone()["c"]
            bad = conn.execute(
                "SELECT COUNT(*) c FROM corrections WHERE success=0").fetchone()["c"]
            auto = conn.execute(
                "SELECT COUNT(*) c FROM corrections WHERE action='auto'").fetchone()["c"]
            rules = conn.execute(
                "SELECT COUNT(*) c FROM learned_rules WHERE enabled=1").fetchone()["c"]
            return {"total": total, "success": ok, "failed": bad,
                    "auto_applied": auto, "learned_rules": rules}
        except Exception:
            return {"total": 0, "success": 0, "failed": 0,
                    "auto_applied": 0, "learned_rules": 0}

    def last_correction(self) -> dict | None:
        rows = self.history(1)
        return rows[0] if rows else None

    # -- learned rules -------------------------------------------------------
    def add_learned_rule(self, pattern: str, replacement: str,
                         category: str | None = None, note: str = "") -> int | None:
        try:
            conn = self._connect()
            cur = conn.execute(
                "INSERT INTO learned_rules (ts, pattern, replacement, category, note)"
                " VALUES (?,?,?,?,?)",
                (time.strftime("%Y-%m-%dT%H:%M:%S%z"), pattern, replacement,
                 category, note),
            )
            conn.commit()
            return cur.lastrowid
        except Exception:
            return None

    def learned_rules(self, enabled_only: bool = False) -> list[dict]:
        try:
            conn = self._connect()
            q = "SELECT * FROM learned_rules"
            if enabled_only:
                q += " WHERE enabled=1"
            q += " ORDER BY id"
            return [dict(r) for r in conn.execute(q).fetchall()]
        except Exception:
            return []

    def set_rule_enabled(self, rule_id: int, enabled: bool) -> bool:
        try:
            conn = self._connect()
            cur = conn.execute("UPDATE learned_rules SET enabled=? WHERE id=?",
                               (1 if enabled else 0, rule_id))
            conn.commit()
            return cur.rowcount > 0
        except Exception:
            return False

    def delete_rule(self, rule_id: int) -> bool:
        try:
            conn = self._connect()
            cur = conn.execute("DELETE FROM learned_rules WHERE id=?", (rule_id,))
            conn.commit()
            return cur.rowcount > 0
        except Exception:
            return False

    def bump_rule(self, rule_id: int, success: bool) -> None:
        try:
            conn = self._connect()
            col = "successes" if success else "failures"
            conn.execute(f"UPDATE learned_rules SET {col}={col}+1 WHERE id=?",
                         (rule_id,))
            # auto-disable rules that keep failing
            conn.execute(
                "UPDATE learned_rules SET enabled=0 WHERE id=? AND failures>=3"
                " AND successes=0", (rule_id,))
            conn.commit()
        except Exception:
            pass

    def match_learned(self, line: str) -> tuple[str, dict] | None:
        """Return (corrected_line, rule_row) if a learned rule matches."""
        for rule in self.learned_rules(enabled_only=True):
            try:
                m = _template_to_regex(rule["pattern"]).match(line.strip())
            except re.error:
                continue
            if not m:
                continue
            args = m.groups()
            corrected = rule["replacement"]
            for a in args:
                corrected = corrected.replace("{arg}", a, 1)
            if corrected.strip() != line.strip():
                return corrected, rule
        return None

    def learn_from_approval(self, original: str, corrected: str,
                            category: str | None = None) -> int | None:
        """Generalize an approved correction into a learned rule (if safe)."""
        tmpl = generalize(original, corrected)
        if tmpl is None:
            # store exact pair (matches only this exact line)
            return self.add_learned_rule(original, corrected, category,
                                         note="exact pair")
        pattern, replacement = tmpl
        # avoid duplicates
        for rule in self.learned_rules():
            if rule["pattern"] == pattern and rule["replacement"] == replacement:
                return rule["id"]
        return self.add_learned_rule(pattern, replacement, category,
                                     note="generalized template")

    # -- preferences ---------------------------------------------------------
    def set_pref(self, key: str, value: str) -> None:
        try:
            conn = self._connect()
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)",
                         (key, value))
            conn.commit()
        except Exception:
            pass

    def get_pref(self, key: str, default: str | None = None) -> str | None:
        try:
            conn = self._connect()
            row = conn.execute("SELECT value FROM meta WHERE key=?",
                               (key,)).fetchone()
            return row["value"] if row else default
        except Exception:
            return default
