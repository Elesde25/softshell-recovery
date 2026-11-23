"""GUI-independent readiness projection for the authoritative 60 state-art slots."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from .artwork import (EXPRESSION_STATES, MASCOT_SPECS, _candidate_files_in_root,
    _asset_fingerprint, preview_artwork_directory, sha256_file, user_mascots_dir)

READINESS_SCHEMA_VERSION=1

@dataclass(frozen=True)
class ArtworkSlotReadiness:
    mascot: str
    state: str
    status: str
    generated_fallback: bool
    supplied_source: str | None = None
    source_sha256: str | None = None
    installed_path: str | None = None
    installed_sha256: str | None = None
    approval_status: str = "not_approved"
    validation_errors: tuple[str,...] = ()
    validation_result: dict[str,Any] | None = None
    provenance_version: int | None = None

    def to_dict(self): return asdict(self)

@dataclass(frozen=True)
class ArtworkReadinessReport:
    schema_version: int
    expected_slots: int
    counts: dict[str,int]
    slots: tuple[ArtworkSlotReadiness,...]
    generated_fallback_count: int
    source_validation_errors: tuple[str,...] = ()

    def to_dict(self): return {"schema_version":self.schema_version,"expected_slots":self.expected_slots,
        "counts":dict(sorted(self.counts.items())),"generated_fallback_count":self.generated_fallback_count,
        "source_validation_errors":list(self.source_validation_errors),"slots":[slot.to_dict() for slot in self.slots]}


def _provenance(root: Path) -> dict:
    path=root/"provenance.json"
    if not path.is_file() or path.is_symlink(): return {"version":None,"files":[]}
    try:
        value=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value,dict) or value.get("schema_version")!=2 or not isinstance(value.get("files"),list):
            return {"version":None,"files":[],"error":"provenance manifest malformed or unsupported"}
        return {"version":2,"files":[item for item in value["files"] if isinstance(item,dict)]}
    except Exception as exc: return {"version":None,"files":[],"error":f"provenance manifest unreadable ({type(exc).__name__})"}


def _manifest_errors() -> list[str]:
    from .artwork import packaged_assets_root
    path=packaged_assets_root()/"manifest.json"
    try:
        doc=json.loads(path.read_text(encoding="utf-8"))
        mascots=doc.get("mascots")
        states=doc.get("expression_states",{}).get("documented_states")
        expected=doc.get("expression_states_expected")
        errors=[]
        if mascots!=list(MASCOT_SPECS): errors.append("Packaged artwork manifest mascot order/identity differs from supported mascots")
        if states!=list(EXPRESSION_STATES): errors.append("Packaged artwork manifest states differ from runtime state set")
        if expected!=60 or len(mascots or [])*len(states or [])!=60:
            errors.append("Packaged artwork manifest does not declare exactly 60 mascot/state slots")
        return errors
    except Exception as exc: return [f"Packaged artwork manifest is invalid ({type(exc).__name__})"]


def build_artwork_readiness(source_dir: str | Path | None = None, *, dest_dir: str | Path | None = None) -> ArtworkReadinessReport:
    """Report each of 60 slots without modifying files, manifests, or approval state."""
    root=Path(dest_dir or user_mascots_dir()).expanduser().resolve()
    provenance=_provenance(root)
    source_report=None; source_errors=_manifest_errors()
    if source_dir is not None:
        try: source_report=preview_artwork_directory(source_dir,dest_dir=root)
        except Exception as exc: source_errors.append(f"Source preview unavailable: {type(exc).__name__}: {exc}")
    supplied={}
    if source_report:
        for mascot,states in source_report.get("state_slots",{}).items():
            for state,item in states.items(): supplied[(mascot,state)]=item
    slots=[]
    counts:dict[str,int]={}
    for mascot in MASCOT_SPECS:
        for state in EXPRESSION_STATES:
            paths=[]
            for path in _candidate_files_in_root(root,mascot,state,is_state=True):
                if (path.exists() or path.is_symlink()) and path not in paths: paths.append(path)
            path=paths[0] if paths else None
            matching=[entry for entry in provenance["files"] if entry.get("kind")=="state" and
                entry.get("mascot")==mascot and entry.get("slot")==state]
            entry=next((item for item in matching if path and Path(str(item.get("installed",""))).resolve(strict=False)==path.resolve(strict=False)),None)
            status="missing_artwork"; approval="not_approved"; installed_hash=None; installed_path=str(path) if path else None
            errors=[]; version=provenance.get("version"); validation_result=None
            if provenance.get("error"): errors.append(provenance["error"])
            if path:
                try:
                    if path.is_symlink() or root not in path.resolve(strict=True).parents: raise ValueError("installed path is a symlink or escapes artwork root")
                    digest=sha256_file(path); installed_hash=digest
                    if not entry:
                        status="installed_without_provenance"; errors.append("No matching importer provenance record")
                    elif entry.get("sha256")!=digest:
                        status="tampered_installed_artwork"; approval="integrity_failed"; errors.append("Installed SHA-256 differs from provenance")
                    else:
                        try: _asset_fingerprint(path)
                        except Exception as exc:
                            status="invalid_installed_artwork"; approval="integrity_failed"; errors.append(f"Installed image decode failed ({type(exc).__name__})")
                        else:
                            if (entry.get("approval") or {}).get("approved") is True:
                                status="approved_installed_artwork"; approval="explicit_approval_recorded"
                            else:
                                status="installed_awaiting_approval"; approval="not_approved"
                except Exception as exc:
                    status="invalid_installed_artwork"; approval="integrity_failed"; errors.append(f"Installed file unavailable or unsafe ({type(exc).__name__})")
            elif matching:
                status="missing_approved_install"; approval="integrity_failed"; errors.append("Provenance refers to an installed asset that is missing")
            source_item=supplied.get((mascot,state)); source_candidate=(source_item or {}).get("candidate")
            source_path=source_candidate.get("path") if isinstance(source_candidate,dict) else None
            source_digest=source_candidate.get("sha256") if isinstance(source_candidate,dict) else None
            if isinstance(source_candidate,dict): validation_result=dict(source_candidate)
            # Do not hide an installed integrity failure behind an unrelated source candidate.
            if not path and source_item:
                supplied_status=source_item.get("status","missing")
                if supplied_status=="valid":
                    status="awaiting_explicit_approval"; approval="not_approved"
                elif supplied_status in ("missing",): status="missing_artwork"
                else:
                    candidate=source_item.get("candidate") or {}
                    validation_result=dict(candidate) if candidate else {"status":supplied_status}
                    status=("duplicate_supplied_artwork" if supplied_status=="duplicate_artwork" else
                            "invalid_supplied_artwork")
                    errors.extend([candidate.get("error") or f"Source candidate status: {supplied_status}"])
            if path and entry:
                validation_result=entry.get("validation") if isinstance(entry.get("validation"),dict) else None
                identity=entry.get("source_identity") if isinstance(entry.get("source_identity"),dict) else {}
                source_path=source_path or identity.get("source_path") or entry.get("source")
                source_digest=source_digest or identity.get("sha256")
            slot=ArtworkSlotReadiness(mascot,state,status,status!="approved_installed_artwork",
                str(source_path) if source_path else None,source_digest,installed_path,installed_hash,approval,
                tuple(errors),validation_result,version)
            slots.append(slot); counts[status]=counts.get(status,0)+1
    return ArtworkReadinessReport(READINESS_SCHEMA_VERSION,len(MASCOT_SPECS)*len(EXPRESSION_STATES),counts,
        tuple(slots),sum(1 for item in slots if item.generated_fallback),tuple(source_errors))
