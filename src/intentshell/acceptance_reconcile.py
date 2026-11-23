"""Offline, read-only reconciliation of native M6 preflight and review evidence.

Input files are never modified. Optional output is hash-addressed and never replaces
an earlier reconciliation. A PASS is accepted only from requirement-specific evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
import stat
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

STATUSES={"PASS","FAIL","BLOCKED","NOT TESTED"}
TARGET="Ubuntu 26.10"
# Native acceptance contract mirrors docs/M6_ACCEPTANCE_MATRIX.md. Automated/harness
# probes can establish a blocker/failure, but prerequisite PASS never proves behavior.
REQUIREMENTS={
 "M6-01":{"label":"Qt Command Center startup","checks":["qt"],"kind":"interactive_gui"},
 "M6-02":{"label":"Tk fallback startup","checks":["tk"],"kind":"interactive_gui"},
 "M6-03":{"label":"Readability, scaling, focus and controls","checks":[],"kind":"visual_inspection"},
 "M6-04":{"label":"Companion states and mascot switching","checks":["companion_lifecycle"],"kind":"visual_inspection"},
 "M6-05":{"label":"Approved base artwork and readiness/preview","checks":["artwork_inventory"],"kind":"visual_inspection","approval":True},
 "M6-06":{"label":"Procedural fallback and reduced motion","checks":[],"kind":"visual_inspection"},
 "M6-07":{"label":"Notification center/history/actions","checks":[],"kind":"interactive_gui"},
 "M6-08":{"label":"Native notification/tray/fallback","checks":["notifications","tray"],"kind":"notification_review"},
 "M6-09":{"label":"ShellWatch monitoring and incident navigation","checks":["shellwatch"],"kind":"shellwatch_review"},
 "M6-10":{"label":"Rescue plan/history/review","checks":["repository_rescue"],"kind":"rescue_readonly_review"},
 "M6-11":{"label":"Rescue execution/verification/rollback contracts","checks":[],"kind":"authorized_execution_review"},
 "M6-12":{"label":"GPU identity and physical telemetry accuracy","checks":["gpu_telemetry"],"kind":"physical_gpu"},
 "M6-13":{"label":"Application shutdown/resource cleanup","checks":["application_shutdown"],"kind":"shutdown_review"},
 "M6-14":{"label":"CLI/GUI result consistency","checks":[],"kind":"cross_surface_review"},
 "M6-15":{"label":"Ubuntu 26.10 runtime/dependency readiness","checks":["ubuntu_target"],"kind":"native_preflight"},
 "M6-16":{"label":"Shell hooks and host integration","checks":[],"kind":"hook_review"},
 "M6-17":{"label":"M6 founder approval and release readiness","checks":[],"kind":"founder_approval","approval":True},
}


def _sha(data: bytes)->str:return hashlib.sha256(data).hexdigest()

MAX_JSON_BYTES=10*1024*1024
MAX_MANIFEST_BYTES=10*1024*1024
MAX_ATTACHMENT_BYTES=50*1024*1024
MAX_TOTAL_MANIFEST_BYTES=256*1024*1024

def _read_stable(path:Path,limit:int)->bytes:
    """Bound reads and reject symlink swaps/non-regular files using no-follow fd checks."""
    flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_CLOEXEC",0)
    fd=os.open(path,flags)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size>limit:raise ValueError("input_exceeds_size_limit_or_not_regular")
        chunks=[];remaining=limit+1
        while remaining:
            chunk=os.read(fd,min(1024*1024,remaining))
            if not chunk:break
            chunks.append(chunk);remaining-=len(chunk)
        raw=b"".join(chunks);after=os.fstat(fd)
        if len(raw)>limit:raise ValueError("input_exceeds_size_limit")
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) or len(raw)!=after.st_size:
            raise ValueError("input_changed_during_read")
        return raw
    finally:os.close(fd)

def _path_digest(path:Path)->str:
    try:return _sha(_read_stable(path,MAX_JSON_BYTES))
    except (OSError,ValueError):return "unavailable"

def _parse_time(value: Any)->datetime:
    if not isinstance(value,str) or not value.strip(): raise ValueError("timestamp_missing_or_invalid")
    try: parsed=datetime.fromisoformat(value.strip().replace("Z","+00:00"))
    except ValueError as exc: raise ValueError("timestamp_missing_or_invalid") from exc
    if parsed.tzinfo is None: raise ValueError("timestamp_timezone_missing")
    return parsed.astimezone(timezone.utc)


def _load_json(path: Path)->tuple[dict[str,Any],bytes]:
    try: raw=_read_stable(path,MAX_JSON_BYTES)
    except OSError as exc: raise ValueError("input_unreadable") from exc
    try: doc=json.loads(raw)
    except (UnicodeDecodeError,json.JSONDecodeError) as exc: raise ValueError("malformed_json") from exc
    if not isinstance(doc,dict): raise ValueError("json_root_must_be_object")
    return doc,raw


def _environment(doc: dict[str,Any])->dict[str,str]:
    host=doc.get("host")
    if not isinstance(host,dict): raise ValueError("host_identity_missing")
    distro=host.get("distribution")
    if not isinstance(distro,dict): raise ValueError("host_distribution_missing")
    fields={"os":str(distro.get("id","")).strip().lower(),"version":str(distro.get("version_id","")).strip(),
            "machine":str(host.get("machine","")).strip().lower(),"python":str(host.get("python","")).strip()}
    token=re.compile(r"^[a-zA-Z0-9._+:-]{1,40}$")
    if any(not fields[k] or not token.fullmatch(fields[k]) for k in ("os","version","machine","python")):
        raise ValueError("host_identity_incomplete_or_unsafe")
    return fields


def _ubuntu26(env: dict[str,str])->bool:return env.get("os")=="ubuntu" and env.get("version")=="26.10"

def _has_physical_gpu_inventory(report:dict[str,Any])->bool:
    try:
        inventory=report.get("checks",{}).get("gpu_telemetry",{}).get("inventory",{})
        return int(inventory.get("amd_device_count",0))>0
    except (AttributeError,TypeError,ValueError):return False


def _harness_candidate(doc: dict[str,Any], req_id: str)->tuple[str|None,str|None]:
    checks=doc.get("checks",{})
    if not isinstance(checks,dict):return None,"checks_invalid"
    entry=REQUIREMENTS[req_id]
    observed=[]
    for check in entry["checks"]:
        result=checks.get(check)
        if isinstance(result,dict):
            status=result.get("status")
            if status in STATUSES: observed.append(status)
    if req_id=="M6-05":
        art=checks.get("artwork_inventory")
        if isinstance(art,dict):
            try:
                actual=int(art["packaged_base_png_count"]);expected=int(art["expected_base_png_count"])
            except (KeyError,TypeError,ValueError):return None,"artwork_inventory_invalid"
            if expected>0 and actual<expected:return "FAIL","packaged_base_art_incomplete"
    if req_id=="M6-12":
        gpu=checks.get("gpu_telemetry")
        inventory=gpu.get("inventory",{}) if isinstance(gpu,dict) else {}
        interfaces=gpu.get("interfaces",{}) if isinstance(gpu,dict) else {}
        if isinstance(inventory,dict) and inventory.get("device_count")==0:
            return "BLOCKED","no_physical_gpu_in_report"
        if isinstance(interfaces,dict) and interfaces and all(isinstance(v,dict) and v.get("status")=="missing_dependency" for v in interfaces.values()):
            return "BLOCKED","gpu_interfaces_missing"
    if req_id=="M6-15":
        result=checks.get("ubuntu_target")
        if isinstance(result,dict) and result.get("status")=="BLOCKED":return "BLOCKED","target_host_mismatch"
        if isinstance(result,dict) and result.get("status")=="FAIL":return "FAIL","native_preflight_failed"
        return None,"preflight_does_not_prove_native_acceptance"
    # BLOCKED/FAIL evidence may be reported by probes. PASS is only a prerequisite.
    if "FAIL" in observed:return "FAIL","harness_check_failed"
    if "BLOCKED" in observed:return "BLOCKED","harness_prerequisite_blocked"
    return None,"harness_prerequisite_not_acceptance"


def _safe_ref(base: Path, item: Any)->tuple[bool,str|None]:
    if not isinstance(item,dict):return False,None
    rel=item.get("path");expected=item.get("sha256")
    if not isinstance(rel,str) or not rel or Path(rel).is_absolute() or "\\" in rel or ".." in Path(rel).parts:return False,None
    if not isinstance(expected,str) or not re.fullmatch(r"[0-9a-fA-F]{64}",expected):return False,None
    candidate=base/rel
    try:
        root=base.resolve(strict=True);cursor=base
        for part in Path(rel).parts:
            if part in {"","."}:continue
            cursor=cursor/part
            if cursor.is_symlink():return False,None
        resolved=candidate.resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file():return False,None
        raw=_read_stable(resolved,MAX_ATTACHMENT_BYTES)
    except (OSError,RuntimeError,ValueError):return False,None
    actual=_sha(raw)
    return actual.lower()==expected.lower(),actual



def _safe_manifest_path(base:Path, rel:str)->Path|None:
    if not rel or Path(rel).is_absolute() or "\\" in rel or ".." in Path(rel).parts:return None
    try:
        root=base.resolve(strict=True);cursor=base
        for part in Path(rel).parts:
            if part in {"","."}:continue
            cursor=cursor/part
            if cursor.is_symlink():return None
        resolved=(base/rel).resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file():return None
        if resolved.stat().st_size>MAX_ATTACHMENT_BYTES:return None
        return resolved
    except (OSError,RuntimeError):return None


def _validate_manifests(paths:list[Path])->tuple[dict[str,str],list[dict[str,Any]],list[dict[str,str]]]:
    """Verify GNU sha256sum-style manifests; never execute listed files."""
    index:dict[str,str]={};summaries=[];issues=[];seen_manifests=set();conflicted=set();normalized_paths={};total_bytes=0
    for path in paths:
        if path.is_symlink() or not path.is_file():
            issues.append({"code":"manifest_symlink_or_not_file","source_digest":_path_digest(path)});continue
        try:raw=_read_stable(path,MAX_MANIFEST_BYTES)
        except (OSError,ValueError) as exc:
            issues.append({"code":"manifest_unreadable_or_oversized","source_digest":"unavailable"});continue
        total_bytes+=len(raw)
        digest=_sha(raw)
        if total_bytes>MAX_TOTAL_MANIFEST_BYTES:
            issues.append({"code":"manifest_total_size_limit_exceeded","source_digest":digest});break
        if digest in seen_manifests:
            issues.append({"code":"duplicate_manifest","source_digest":digest});continue
        seen_manifests.add(digest)
        try:lines=raw.decode("utf-8").splitlines()
        except UnicodeDecodeError:
            issues.append({"code":"manifest_not_utf8","source_digest":digest});continue
        verified=0;failed=0;listed=set();base=path.parent
        for line in lines:
            match=re.fullmatch(r"([0-9a-fA-F]{64})  (.+)",line)
            if not match:
                failed+=1;issues.append({"code":"manifest_line_malformed","source_digest":digest});continue
            expected,rel=match.groups()
            if unicodedata.normalize("NFC",rel)!=rel or any(ord(ch)<32 for ch in rel):
                failed+=1;issues.append({"code":"manifest_path_noncanonical","source_digest":digest});continue
            resolved=_safe_manifest_path(base,rel)
            if resolved is None:
                failed+=1;issues.append({"code":"manifest_path_missing_or_unsafe","source_digest":digest});continue
            key=str(resolved)
            collision_key=str(base.resolve())+"/"+unicodedata.normalize("NFC",rel).casefold()
            previous_path=normalized_paths.get(collision_key)
            if previous_path is not None and previous_path!=key:
                failed+=1;issues.append({"code":"manifest_filename_normalization_collision","source_digest":digest});continue
            normalized_paths[collision_key]=key
            if key in listed:
                failed+=1;issues.append({"code":"duplicate_manifest_entry","source_digest":digest});continue
            listed.add(key)
            try:actual=_sha(_read_stable(resolved,MAX_ATTACHMENT_BYTES))
            except (OSError,ValueError):
                failed+=1;issues.append({"code":"manifest_file_unreadable","source_digest":digest});continue
            if actual.lower()!=expected.lower():
                failed+=1;issues.append({"code":"manifest_checksum_mismatch","source_digest":digest});continue
            if key in conflicted:
                failed+=1;issues.append({"code":"conflicting_manifests_for_same_file","source_digest":digest});continue
            if key in index and index[key].lower()!=actual.lower():
                failed+=1;index.pop(key,None);conflicted.add(key);issues.append({"code":"conflicting_manifests_for_same_file","source_digest":digest});continue
            index[key]=actual;verified+=1
        summaries.append({"sha256":digest,"entries_verified":verified,"entries_failed":failed,"status":"PASS" if lines and failed==0 else "FAIL"})
    return index,summaries,issues

def _validate_sidecars(paths:list[Path],max_age_days:int,now:datetime,manifest_index:dict[str,str],
                       reviewed_sidecar_digests:set[str])->tuple[dict[str,list[dict[str,Any]]],list[dict[str,str]],list[dict[str,str]]]:
    by_req={key:[] for key in REQUIREMENTS}; digests=[];issues=[];seen=set()
    for path in paths:
        try:doc,raw=_load_json(path)
        except ValueError as exc:
            issues.append({"code":str(exc),"source_digest":_path_digest(path)});continue
        digest=_sha(raw);digests.append({"digest":digest,"kind":"evidence_sidecar",
            "manifest_verified":manifest_index.get(str(path.resolve(strict=True)))==digest,
            "manual_review_recorded":digest.lower() in reviewed_sidecar_digests})
        if digest in seen:
            issues.append({"code":"duplicate_evidence_sidecar","source_digest":digest});continue
        seen.add(digest)
        try: sidecar_path=str(path.resolve(strict=True))
        except OSError: sidecar_path=""
        if manifest_index.get(sidecar_path)!=digest:
            issues.append({"code":"sidecar_missing_or_mismatched_in_manifest","source_digest":digest});continue
        if doc.get("schema_version")!=1 or not isinstance(doc.get("evidence"),list):
            issues.append({"code":"evidence_schema_invalid","source_digest":digest});continue
        for record in doc["evidence"]:
            if not isinstance(record,dict) or record.get("requirement_id") not in REQUIREMENTS:
                issues.append({"code":"unknown_requirement_or_record_invalid","source_digest":digest});continue
            rid=record["requirement_id"]; status=record.get("status")
            if status not in STATUSES:
                issues.append({"code":"evidence_status_invalid","requirement_id":rid,"source_digest":digest});continue
            try: observed=_parse_time(record.get("observed_at"))
            except ValueError as exc:
                issues.append({"code":str(exc),"requirement_id":rid,"source_digest":digest});continue
            if observed>now+timedelta(minutes=5):
                issues.append({"code":"evidence_timestamp_in_future","requirement_id":rid,"source_digest":digest});continue
            if now-observed>timedelta(days=max_age_days):
                issues.append({"code":"evidence_stale","requirement_id":rid,"source_digest":digest});continue
            env=record.get("environment")
            if not isinstance(env,dict) or not all(isinstance(env.get(k),str) and env.get(k).strip() for k in ("os","version","machine")):
                issues.append({"code":"evidence_environment_incomplete","requirement_id":rid,"source_digest":digest});continue
            normalized={"os":env["os"].strip().lower(),"version":env["version"].strip(),"machine":env["machine"].strip().lower()}
            if any(not re.fullmatch(r"[a-zA-Z0-9._+:-]{1,40}",normalized[k]) for k in normalized):
                issues.append({"code":"evidence_environment_unsafe","requirement_id":rid,"source_digest":digest});continue
            kind=record.get("kind")
            if kind!=REQUIREMENTS[rid]["kind"]:
                issues.append({"code":"evidence_kind_mismatch","requirement_id":rid,"source_digest":digest});continue
            if rid=="M6-12":
                hardware=record.get("hardware")
                required=("pci_bdf","model","provider","provider_version","collected_at","comparison_reference")
                if (record.get("origin")!="native_hardware_observation" or not isinstance(hardware,dict)
                    or any(not isinstance(hardware.get(key),str) or not hardware.get(key).strip() for key in required)
                    or not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}[.][0-7]",str(hardware.get("pci_bdf","")))):
                    issues.append({"code":"physical_gpu_observation_incomplete","requirement_id":rid,"source_digest":digest});continue
                try: gpu_collected=_parse_time(hardware["collected_at"])
                except ValueError:
                    issues.append({"code":"physical_gpu_timestamp_invalid","requirement_id":rid,"source_digest":digest});continue
                if gpu_collected>now+timedelta(minutes=5) or now-gpu_collected>timedelta(days=max_age_days):
                    issues.append({"code":"physical_gpu_observation_stale_or_future","requirement_id":rid,"source_digest":digest});continue
            refs=record.get("references",[])
            if not isinstance(refs,list):
                issues.append({"code":"evidence_references_invalid","requirement_id":rid,"source_digest":digest});continue
            valid_refs=[]
            for ref in refs:
                valid,actual=_safe_ref(path.parent,ref)
                resolved_ref=str((path.parent/ref["path"]).resolve(strict=True)) if valid else ""
                if valid and manifest_index.get(resolved_ref)==actual:valid_refs.append(actual)
                elif valid:issues.append({"code":"evidence_reference_not_verified_by_manifest","requirement_id":rid,"source_digest":digest})
                else:issues.append({"code":"evidence_reference_missing_or_checksum_mismatch","requirement_id":rid,"source_digest":digest})
            if status in {"PASS","FAIL","BLOCKED"} and not valid_refs:
                issues.append({"code":"evidence_reference_required","requirement_id":rid,"source_digest":digest});continue
            if rid=="M6-12" and isinstance(record.get("hardware"),dict):
                comparison=record["hardware"].get("comparison_reference")
                if not isinstance(comparison,str) or comparison.lower() not in {ref.lower() for ref in valid_refs}:
                    issues.append({"code":"physical_gpu_comparison_reference_required","requirement_id":rid,"source_digest":digest});continue
            approval=record.get("approval")
            if REQUIREMENTS[rid].get("approval") and status=="PASS":
                if (not isinstance(approval,dict) or set(approval)!={"decision","references"}
                    or approval.get("decision")!="approve"):
                    issues.append({"code":"explicit_approval_required","requirement_id":rid,"source_digest":digest});continue
                approval_refs=approval.get("references",[])
                if not isinstance(approval_refs,list) or not approval_refs:
                    issues.append({"code":"approval_evidence_required","requirement_id":rid,"source_digest":digest});continue
                approval_ok=False
                for ref in approval_refs:
                    valid,actual=_safe_ref(path.parent,ref)
                    resolved_ref=str((path.parent/ref["path"]).resolve(strict=True)) if valid else ""
                    if valid and manifest_index.get(resolved_ref)==actual:valid_refs.append(actual);approval_ok=True
                    elif valid:issues.append({"code":"approval_reference_not_verified_by_manifest","requirement_id":rid,"source_digest":digest})
                    else:issues.append({"code":"approval_reference_missing_or_checksum_mismatch","requirement_id":rid,"source_digest":digest})
                if not approval_ok:
                    issues.append({"code":"approval_evidence_unverified","requirement_id":rid,"source_digest":digest});continue
            by_req[rid].append({"status":status,"observed_at":observed,"environment":normalized,"kind":kind,
                "ref_hashes":sorted(set(valid_refs)),"source_digest":digest,"host_ok":_ubuntu26(normalized),
                "manual_review_recorded":digest.lower() in reviewed_sidecar_digests})
    return by_req,digests,issues


def reconcile(reports:list[Path], evidence_files:list[Path]|None=None, *, manifests:list[Path]|None=None,
              reviewed_sidecar_digests:set[str]|None=None,max_age_days:int=365,
              now:datetime|None=None)->dict[str,Any]:
    if not reports:raise ValueError("at_least_one_harness_report_required")
    if max_age_days<1:raise ValueError("max_age_days_must_be_positive")
    now=(now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    manifest_index,manifest_summaries,manifest_issues=_validate_manifests(manifests or [])
    report_records=[];issues=list(manifest_issues)
    for path in reports:
        try:doc,raw=_load_json(path)
        except ValueError as exc:
            issues.append({"code":str(exc),"source_digest":_path_digest(path)});continue
        digest=_sha(raw)
        try:
            if doc.get("classification")!="preflight_only_not_native_acceptance":raise ValueError("report_classification_invalid")
            generated=_parse_time(doc.get("generated_at"));env=_environment(doc)
            if generated>now+timedelta(minutes=5):raise ValueError("report_timestamp_in_future")
            if not isinstance(doc.get("checks"),dict):raise ValueError("report_checks_missing")
            if not isinstance(doc.get("capabilities"),dict):raise ValueError("report_capabilities_missing")
            if not isinstance(doc.get("manual_acceptance"),list):raise ValueError("manual_acceptance_missing")
            for name,check in doc["checks"].items():
                if not isinstance(check,dict) or check.get("status") not in STATUSES:raise ValueError("report_check_entry_invalid")
            for section in ("cli_routes","test_runs"):
                entries=doc.get(section,[])
                if not isinstance(entries,list):raise ValueError(f"report_{section}_invalid")
                for entry in entries:
                    if not isinstance(entry,dict):raise ValueError(f"report_{section}_entry_invalid")
                    for field in ("started_at","finished_at"):
                        if field in entry:_parse_time(entry[field])
            for item in doc["manual_acceptance"]:
                if not isinstance(item,dict) or item.get("status") not in STATUSES:raise ValueError("manual_acceptance_entry_invalid")
                ref=item.get("evidence_reference")
                if item["status"] in {"PASS","FAIL","BLOCKED"} and ref is None:
                    issues.append({"code":"manual_acceptance_evidence_reference_required","source_digest":digest})
                elif ref is not None:
                    if isinstance(ref,dict):
                        ok,_=_safe_ref(path.parent,ref)
                        if not ok:issues.append({"code":"manual_evidence_reference_missing_or_checksum_mismatch","source_digest":digest})
                    elif isinstance(ref,str):
                        issues.append({"code":"legacy_manual_reference_unverified","source_digest":digest})
                    else:raise ValueError("evidence_reference_invalid")
            age=now-generated
            try:report_path=str(path.resolve(strict=True))
            except OSError:report_path=""
            report_manifest_verified=manifest_index.get(report_path)==digest
            if manifests and not report_manifest_verified:issues.append({"code":"harness_report_missing_or_mismatched_in_manifest","source_digest":digest})
            report_records.append({"doc":doc,"digest":digest,"generated":generated,"env":env,
                                   "stale":age>timedelta(days=max_age_days),"manifest_verified":report_manifest_verified})
            if age>timedelta(days=max_age_days):issues.append({"code":"harness_report_stale","source_digest":digest})
        except ValueError as exc:issues.append({"code":str(exc),"source_digest":digest})
    reviewed={str(value).lower() for value in (reviewed_sidecar_digests or set()) if re.fullmatch(r"[0-9a-fA-F]{64}",str(value))}
    sidecars,sidecar_digests,sidecar_issues=_validate_sidecars(evidence_files or [],max_age_days,now,manifest_index,reviewed);issues.extend(sidecar_issues)
    if evidence_files and not manifests:issues.append({"code":"evidence_manifest_required_for_sidecar_intake"})
    entries=[]
    fresh_reports=[r for r in report_records if not r["stale"]]
    for rid,meta in REQUIREMENTS.items():
        candidates=[];diagnostics=[]
        for report in report_records:
            art=report["doc"].get("checks",{}).get("artwork_inventory",{})
            if isinstance(art,dict):
                if rid=="M6-04":
                    try:
                        actual=int(art.get("custom_state_png_count",0));expected=int(art.get("expected_custom_state_slots",60))
                        if actual<expected:diagnostics.append(f"bespoke_state_artwork_gap_{actual}_of_{expected}")
                    except (TypeError,ValueError):diagnostics.append("artwork_inventory_invalid")
                if rid=="M6-05" and art.get("visual_approval")=="NOT TESTED":diagnostics.append("visual_artwork_approval_not_tested")
        for report in report_records:
            if report["stale"]:diagnostics.append("stale_harness_report");continue
            candidate,reason=_harness_candidate(report["doc"],rid)
            if not _ubuntu26(report["env"]):diagnostics.append("harness_report_wrong_host_not_acceptance_evidence")
            if candidate:
                if candidate=="PASS":candidate=None
                elif candidate in {"FAIL","BLOCKED"}:candidates.append({"status":candidate,"observed":report["generated"],"digest":report["digest"],"source":"harness","reason":reason,"host_ok":_ubuntu26(report["env"])})
            diagnostics.append(reason)
        for ev in sidecars.get(rid,[]):
            if meta["kind"]=="physical_gpu" and ev["kind"]!="physical_gpu":continue
            if rid=="M6-12":
                has_native_inventory=any(_ubuntu26(r["env"]) and _has_physical_gpu_inventory(r["doc"]) for r in fresh_reports)
                if not has_native_inventory:
                    diagnostics.append("native_harness_report_with_physical_gpu_required");continue
            if not ev["host_ok"]:
                diagnostics.append("wrong_host_cannot_satisfy_ubuntu_acceptance");continue
            # Physical GPU acceptance cannot use fixture/automated-test artifacts.
            if rid=="M6-12" and ev["kind"]!="physical_gpu":
                diagnostics.append("fixture_or_nonphysical_gpu_evidence_rejected");continue
            if not ev.get("manual_review_recorded"):
                diagnostics.append("manual_review_pending");continue
            candidates.append({"status":ev["status"],"observed":ev["observed_at"],"digest":ev["source_digest"],
                "source":"manual_evidence","reason":"hashes_verified_manual_review_recorded_not_authenticated","host_ok":ev["host_ok"],
                "reference_sha256":ev["ref_hashes"],"approval":REQUIREMENTS[rid].get("approval",False)})
        # A later report with a fresh, non-blocked prerequisite probe clears only an
        # earlier harness blocker/failure. It cannot create PASS for the requirement.
        kept=[]
        for candidate in candidates:
            superseded=False
            if candidate["source"]=="harness":
                for newer in report_records:
                    if newer["stale"] or newer["generated"]<=candidate["observed"]:continue
                    current,_reason=_harness_candidate(newer["doc"],rid)
                    checks=newer["doc"].get("checks",{})
                    has_probe=any(name in checks for name in REQUIREMENTS[rid]["checks"])
                    if rid=="M6-15":has_probe="ubuntu_target" in checks
                    if rid=="M6-12":has_probe="gpu_telemetry" in checks
                    if rid=="M6-05":has_probe="artwork_inventory" in checks
                    if current is None and has_probe:
                        superseded=True;diagnostics.append("older_harness_blocker_superseded_by_newer_probe_not_acceptance");break
            if not superseded:kept.append(candidate)
        candidates=kept
        # Wrong-host reports may establish explicit blockers/failures, but can never
        # establish PASS. Absence of target-host evidence remains NOT TESTED.
        # Resolve chronological evidence. Same-time conflicting outcomes are not accepted.
        candidates.sort(key=lambda c:c["observed"])
        conflicts=[]
        for i,a in enumerate(candidates):
            for b in candidates[i+1:]:
                if a["status"]!=b["status"] and a["observed"]==b["observed"]:conflicts.extend((a,b))
        if conflicts:
            status="NOT TESTED";diagnostics.append("contradictory_evidence_same_timestamp")
        elif candidates:
            latest=candidates[-1];status=latest["status"]
            if len({c["status"] for c in candidates})>1:diagnostics.append("historical_result_changed_newer_evidence_selected")
        else:
            status="NOT TESTED"
        accepted_manual=any(c["source"]=="manual_evidence" for c in candidates)
        integrity="MANIFEST_AND_REFERENCES_VERIFIED" if accepted_manual else ("REPORT_MANIFEST_VERIFIED" if any(r["manifest_verified"] for r in fresh_reports) else "HASH_COMPUTED_NO_EXTERNAL_MANIFEST")
        provenance={"file_integrity":integrity,"host_identity_reported":True if report_records else False,
            "host_identity_independently_verified":False,"evidence_source":"SELF_REPORTED_UNAUTHENTICATED" if candidates or report_records else "UNKNOWN",
            "manual_review":"RECORDED_NOT_AUTHENTICATED" if accepted_manual else "PENDING",
            "conflicting_or_incomplete":bool(conflicts or diagnostics or not candidates)}
        entries.append({"requirement_id":rid,"requirement":meta["label"],"status":status,
            "evidence_count":len(candidates),"evidence":[{"source":c["source"],"status":c["status"],"observed_at":c["observed"].isoformat(),"source_sha256":c["digest"],"reference_sha256":c.get("reference_sha256",[]),"reason":c["reason"]} for c in candidates],
            "provenance":provenance,"diagnostics":sorted(set(diagnostics)),"remaining_action":"See docs/M6_ACCEPTANCE_MATRIX.md; capture requirement-specific native evidence." if status!="PASS" else None})
    counts={s:sum(e["status"]==s for e in entries) for s in sorted(STATUSES)}
    return {"schema_version":1,"tool":"intentshell.acceptance_reconcile","generated_at":now.isoformat(),
        "classification":"evidence_reconciliation_not_native_validation","target":"Ubuntu 26.10",
        "source_reports":[{"sha256":r["digest"],"generated_at":r["generated"].isoformat(),"host_identity_reported":r["env"],
            "host_identity_independently_verified":False,"file_integrity":"MANIFEST_VERIFIED" if r["manifest_verified"] else "HASH_COMPUTED_NO_EXTERNAL_MANIFEST","stale":r["stale"]} for r in report_records],
        "evidence_manifests":manifest_summaries,"evidence_sidecars":sidecar_digests,"requirements":entries,"counts":counts,"issues":issues,
        "policy":{"max_age_days":max_age_days,"fixture_tests_never_satisfy_physical_gpu":True,
            "automated_prerequisite_pass_never_satisfies_manual_acceptance":True,"approvals_require_hashed_reference":True,
            "approval_signatures_cryptographically_verified":False,"host_identity_independently_verified":False,
            "manual_evidence_requires_explicit_reviewed_sidecar_digest":True,"historical_reports_overwritten":False}}


def render_markdown(result:dict[str,Any])->str:
    lines=["# M6 Acceptance Evidence Reconciliation","",f"Generated: {result['generated_at']}",
        f"Classification: **{result['classification']}**",f"Target: {result['target']}","",
        "| Requirement | Result | File integrity | Host identity | Manual review | Diagnostics |","|---|---|---|---|---|---|"]
    for entry in result["requirements"]:
        provenance=entry["provenance"]
        host="reported; independent verification: "+str(provenance["host_identity_independently_verified"]).lower()
        lines.append(f"| {entry['requirement_id']} — {entry['requirement']} | **{entry['status']}** | {provenance['file_integrity']} | {host} | {provenance['manual_review']} | {', '.join(entry['diagnostics']) or '—'} |")
    lines.extend(["", "## Totals", ""]+[f"- {key}: {value}" for key,value in result["counts"].items()])
    lines.extend(["", "## Issues", ""])
    if result["issues"]:
        lines.extend(f"- {item['code']}"+(f" ({item.get('requirement_id')})" if item.get("requirement_id") else "") for item in result["issues"])
    else:lines.append("- None detected in input structure; absence of issues is not acceptance.")
    lines.extend(["", "Missing evidence never implies PASS. Signatures are not cryptographically validated by this tool.",""])
    return "\n".join(lines)


def _write_once(path:Path, content:bytes)->None:
    path.parent.mkdir(parents=True,exist_ok=True)
    try:
        with path.open("xb") as stream:stream.write(content);stream.flush();os.fsync(stream.fileno())
    except FileExistsError:
        if path.read_bytes()!=content:raise FileExistsError(f"refusing to overwrite different historical result: {path}")


def main(argv:list[str]|None=None)->int:
    parser=argparse.ArgumentParser(description="Read-only, offline M6 acceptance evidence reconciliation")
    parser.add_argument("--report",type=Path,action="append",required=True,help="Harness JSON report; repeat to include history")
    parser.add_argument("--evidence",type=Path,action="append",default=[],help="Evidence sidecar JSON; repeatable")
    parser.add_argument("--manifest",type=Path,action="append",default=[],help="SHA256SUMS-style package manifest; required to validate sidecar evidence; repeatable")
    parser.add_argument("--review-sidecar-sha256",action="append",default=[],help="Explicitly record manual review of this exact sidecar digest; does not authenticate reviewer")
    parser.add_argument("--max-age-days",type=int,default=365)
    parser.add_argument("--out-dir",type=Path,help="Optional hash-addressed output directory; existing reports are never replaced")
    args=parser.parse_args(argv)
    try:result=reconcile(args.report,args.evidence,manifests=args.manifest,
        reviewed_sidecar_digests=set(args.review_sidecar_sha256),max_age_days=args.max_age_days)
    except ValueError as exc:
        print(json.dumps({"error":str(exc),"classification":"input_rejected"},sort_keys=True),file=sys.stderr);return 2
    json_bytes=(json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()
    markdown=render_markdown(result).encode()
    if args.out_dir:
        digest=_sha(json_bytes)[:20];_write_once(args.out_dir/f"m6-reconciliation-{digest}.json",json_bytes)
        _write_once(args.out_dir/f"m6-reconciliation-{digest}.md",markdown)
    print(markdown.decode(),end="")
    print(json.dumps(result,sort_keys=True),file=sys.stderr)
    return 0

if __name__=="__main__":raise SystemExit(main())
