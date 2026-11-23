"""Headless safety and preview regressions for Job 17 artwork imports."""
from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def png(path: Path, color=(220, 30, 40)):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    width = height = 64
    raw = b"".join(b"\0" + bytes(color) * width for _ in range(height))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def test_preview_reports_all_60_missing_and_is_read_only(tmp_path, monkeypatch):
    from intentshell.desktop import artwork
    src, dest = tmp_path / "src", tmp_path / "dest"
    src.mkdir()
    monkeypatch.setattr(artwork, "artwork_search_dirs", lambda: [])
    result = artwork.preview_artwork_directory(src, dest_dir=dest)
    assert result["state_slots_expected"] == 60
    assert result["missing_state_slots"] == 60
    assert result["preview_is_read_only"] is True
    assert not dest.exists()


def test_validation_detects_valid_duplicate_corrupt_unsupported_and_missing(tmp_path, monkeypatch):
    from intentshell.desktop import artwork
    src = tmp_path / "src"
    png(src / "sebashian" / "states" / "idle.png", (10, 20, 30))
    png(src / "sebashian" / "states" / "noticing.png", (10, 20, 30))
    (src / "sebashian" / "states" / "investigating.png").write_bytes(b"broken")
    (src / "sebashian" / "states" / "waiting_approval.gif").write_bytes(b"gif")
    monkeypatch.setattr(artwork, "artwork_search_dirs", lambda: [])
    result = artwork.validate_artwork_directory(src, dest_dir=tmp_path / "dest")
    slots = result["state_slots"]["sebashian"]
    assert slots["idle"]["status"] == "valid"
    assert slots["noticing"]["status"] == "duplicate_artwork"
    assert slots["investigating"]["status"] == "invalid_content"
    assert slots["waiting_approval"]["status"] == "unsupported_format"
    assert slots["repairing"]["status"] == "missing"
    assert result["missing_state_slots"] == 56


def test_confirm_required_source_preserved_and_atomic_manifest(tmp_path, monkeypatch):
    from intentshell.desktop import artwork
    src, dest = tmp_path / "src", tmp_path / "dest"
    source = src / "sebashian" / "states" / "idle.png"
    png(source)
    original = source.read_bytes()
    monkeypatch.setattr(artwork, "artwork_search_dirs", lambda: [])
    preview = artwork.install_artwork_directory(src, dest)
    assert not preview["imported"] and not dest.exists()
    installed = artwork.install_artwork_directory(src, dest, confirm=True)
    assert installed["imported"] and installed["imported_count"] == 1
    assert source.read_bytes() == original
    assert (dest / "sebashian" / "states" / "idle.png").read_bytes() == original
    manifest = json.loads((dest / "provenance.json").read_text())
    assert len(manifest["files"]) == 1


def test_interrupted_import_rolls_back_created_files_and_manifest(tmp_path, monkeypatch):
    from intentshell.desktop import artwork
    src, dest = tmp_path / "src", tmp_path / "dest"
    png(src / "sebashian" / "states" / "idle.png")
    png(src / "crabigail" / "states" / "idle.png", (1, 2, 3))
    dest.mkdir()
    (dest / "provenance.json").write_text('{"schema_version": 2, "files": []}')
    before = (dest / "provenance.json").read_bytes()
    monkeypatch.setattr(artwork, "artwork_search_dirs", lambda: [])
    real_link = artwork.os.link
    calls = 0
    def fail_second(src_path, dest_path):
        nonlocal calls
        calls += 1
        if calls == 2: raise OSError("simulated interruption")
        return real_link(src_path, dest_path)
    monkeypatch.setattr(artwork.os, "link", fail_second)
    result = artwork.install_artwork_directory(src, dest, confirm=True)
    assert not result["imported"]
    assert (dest / "provenance.json").read_bytes() == before
    assert not list(dest.rglob("*.png"))


def test_duplicate_of_existing_art_rejected(tmp_path, monkeypatch):
    from intentshell.desktop import artwork
    src, existing = tmp_path / "src", tmp_path / "approved"
    png(src / "sebashian" / "states" / "idle.png")
    png(existing / "sebashian" / "portrait.png")
    monkeypatch.setattr(artwork, "artwork_search_dirs", lambda: [existing])
    result = artwork.validate_artwork_directory(src, dest_dir=tmp_path / "dest")
    assert result["state_slots"]["sebashian"]["idle"]["status"] == "duplicate_artwork"
