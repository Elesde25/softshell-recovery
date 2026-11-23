from __future__ import annotations
import json
import struct
import sys
import zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def png(path: Path):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    width=height=64
    raw=b"".join(b"\0"+bytes((10,20,30))*width for _ in range(height))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))


def test_reports_all_slots_without_treating_overlays_as_approved(tmp_path):
    from intentshell.desktop.artwork_readiness import build_artwork_readiness
    root=tmp_path/"assets"
    report=build_artwork_readiness(dest_dir=root)
    assert report.expected_slots==60 and len(report.slots)==60
    assert report.counts=={"missing_artwork":60}
    assert report.generated_fallback_count==60
    assert all(slot.generated_fallback for slot in report.slots)


def test_explicit_import_provenance_controls_approval_and_integrity(tmp_path,monkeypatch):
    from intentshell.desktop import artwork
    from intentshell.desktop.artwork_readiness import build_artwork_readiness
    source=tmp_path/"source"; dest=tmp_path/"dest"
    png(source/"sebashian"/"states"/"idle.png")
    monkeypatch.setattr(artwork,"artwork_search_dirs",lambda:[])
    assert artwork.install_artwork_directory(source,dest,confirm=True)["imported"]
    report=build_artwork_readiness(dest_dir=dest)
    slot=next(s for s in report.slots if s.mascot=="sebashian" and s.state=="idle")
    assert slot.status=="approved_installed_artwork" and not slot.generated_fallback
    assert slot.source_sha256==slot.installed_sha256
    (dest/"sebashian"/"states"/"idle.png").write_bytes(b"tampered")
    slot=next(s for s in build_artwork_readiness(dest_dir=dest).slots if s.mascot=="sebashian" and s.state=="idle")
    assert slot.status=="tampered_installed_artwork" and slot.generated_fallback


def test_legacy_provenance_does_not_invent_explicit_approval(tmp_path):
    from intentshell.desktop.artwork_readiness import build_artwork_readiness
    from intentshell.desktop.artwork import sha256_file
    root=tmp_path/"assets"; path=root/"sebashian"/"states"/"idle.png"; png(path)
    (root/"provenance.json").write_text(json.dumps({"schema_version":2,"files":[{"kind":"state","mascot":"sebashian","slot":"idle","installed":str(path),"sha256":sha256_file(path)}]}))
    slot=next(s for s in build_artwork_readiness(dest_dir=root).slots if s.mascot=="sebashian" and s.state=="idle")
    assert slot.status=="installed_awaiting_approval" and slot.approval_status=="not_approved"
