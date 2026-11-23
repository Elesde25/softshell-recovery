"""Headless tests for approved state-art selection and safe fallback paths."""
from __future__ import annotations
import json,struct,sys,zlib
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))


def png(path,color=(31,77,201)):
    def chunk(t,d): return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    w=h=32; raw=b"".join(b"\0"+bytes(color)*w for _ in range(h))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))


def test_only_importer_manifest_approved_unique_art_is_selected_and_refreshes(tmp_path,monkeypatch):
    from intentshell.desktop import artwork
    root=tmp_path/"mascots"; path=root/"sebashian"/"states"/"idle.png"
    png(path)
    monkeypatch.setattr(artwork,"artwork_search_dirs",lambda:[root])
    artwork._STATE_ART_INVENTORY_CACHE=None
    first=artwork.state_artwork_inventory(force_refresh=True)
    assert first["unapproved_state_artwork_count"]==1
    assert first["distinct_state_artwork_count"]==0
    assert artwork.resolve_mascot_state_artwork("sebashian","idle") is None
    payload={"schema_version":2,"files":[{"kind":"state","mascot":"sebashian","slot":"idle",
        "installed":str(path),"sha256":artwork.sha256_file(path)}]}
    (root/"provenance.json").write_text(json.dumps(payload))
    approved=artwork.state_artwork_inventory()
    assert approved["distinct_state_artwork_count"]==1
    assert artwork.resolve_mascot_state_artwork("sebashian","idle").path==path
    png(path,(32,88,177))
    refreshed=artwork.state_artwork_inventory()
    assert refreshed["distinct_state_artwork_count"]==0
    assert refreshed["unapproved_state_artwork_count"]==1
    payload["files"][0]["sha256"]=artwork.sha256_file(path)
    (root/"provenance.json").write_text(json.dumps(payload))
    path.write_bytes(b"broken png content longer than sixteen bytes")
    corrupted=artwork.state_artwork_inventory()
    assert corrupted["corrupt_or_unsupported_state_artwork_count"]==1


def test_invalid_or_mismatched_provenance_never_trusts_state_art(tmp_path,monkeypatch):
    from intentshell.desktop import artwork
    root=tmp_path/"mascots"; path=root/"crabigail"/"states"/"repairing.png"; png(path)
    (root/"provenance.json").write_text(json.dumps({"schema_version":2,"files":[{"kind":"state","mascot":"shellvis","slot":"repairing","installed":str(path),"sha256":artwork.sha256_file(path)}]}))
    monkeypatch.setattr(artwork,"artwork_search_dirs",lambda:[root]); artwork._STATE_ART_INVENTORY_CACHE=None
    assert artwork.resolve_mascot_state_artwork("crabigail","repairing") is None
    (root/"provenance.json").write_text("not-json")
    assert artwork.state_artwork_inventory()["distinct_state_artwork_count"]==0


def test_tk_renderer_selection_maps_all_states_and_corrupt_state_falls_back():
    from intentshell.desktop.companion_visuals import load_approved_tk_artwork
    from intentshell.desktop.artwork import EXPRESSION_STATES
    from pathlib import Path
    base=SimpleNamespace(path=Path("portrait.png"),resolved_slot="portrait")
    for state in EXPRESSION_STATES:
        bespoke=SimpleNamespace(path=Path(f"states/{state}.png"),resolved_slot=f"state:{state}")
        def resolver(_mascot,slot,state=None,strict_slot=False): return bespoke if state else base
        image,keep,provenance=load_approved_tk_artwork("sebashian",state,resolver,lambda path:path)
        assert image==f"states/{state}.png" and keep==image and provenance=="bespoke_state_art"
        def corrupt(path):
            if path.endswith("repairing.png"): raise ValueError("corrupt")
            return path
        image,_,provenance=load_approved_tk_artwork("sebashian",state,resolver,corrupt)
        if state=="repairing": assert image=="portrait.png" and provenance=="approved_base_art_with_generated_overlay"


def test_generated_12_state_fallbacks_and_reduced_motion_are_stable():
    from intentshell.desktop.companion_visuals import STATE_CUES,pose_offset,artwork_provenance
    from intentshell.desktop.artwork import EXPRESSION_STATES
    assert set(STATE_CUES)==set(EXPRESSION_STATES)
    assert artwork_provenance("full","repairing")=="approved_base_art_with_generated_overlay"
    assert all(pose_offset(state,frame,reduced_motion=True)==(0,0) for state in EXPRESSION_STATES for frame in range(4))
