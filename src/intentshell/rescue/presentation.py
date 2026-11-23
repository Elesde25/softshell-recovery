"""GUI-independent, stable presentation projection for repair and verification outcomes."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
import json
from typing import Any, Mapping

PRESENTATION_SCHEMA_VERSION = 1

@dataclass(frozen=True)
class VerificationView:
    schema_version: int = PRESENTATION_SCHEMA_VERSION
    operation_id: str | None = None
    attempt_id: str | None = None
    plan_id: str | None = None
    repair_category: str | None = None
    execution_outcome: str = "unknown"
    verification_outcome: str = "unavailable"
    verification_method: str | None = None
    expected_condition: Any = None
    actual_observation: Any = None
    supporting_evidence: tuple[Any, ...] = ()
    confidence_limitations: tuple[str, ...] = ()
    failure_or_uncertainty: str | None = None
    recommended_next_action: str = "Review the evidence; do not repeat or modify the repair automatically."
    approval_required: bool = False

    @property
    def verified_success(self) -> bool:
        return (self.verification_outcome == "verified" and bool(self.supporting_evidence)
                and self.execution_outcome in ("executed_but_unverified", "verified_successful", "success"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def summary(self) -> str:
        if self.execution_outcome == "awaiting_approval":
            return "Awaiting approval — no repair executed."
        if self.execution_outcome == "interrupted":
            return "Interrupted — inspect durable attempt history before taking action."
        if self.execution_outcome == "partially_completed":
            return "Partially completed — inspect affected resources and evidence."
        if self.execution_outcome in ("rolled_back", "partially_rolled_back", "rollback_failed"):
            return f"{self.execution_outcome.replace('_', ' ').capitalize()} — review rollback evidence."
        if self.verified_success:
            return "Verified successful — independent evidence supports the expected condition."
        if self.verification_outcome == "failed": return "Verification failed — expected condition was not observed."
        if self.verification_outcome == "skipped": return "Verification skipped — no success claim was made."
        if self.verification_outcome == "not_applicable": return "Verification not applicable."
        if self.execution_outcome in ("executed_but_unverified", "success") and self.verification_outcome == "unavailable":
            return "Executed but unverified — independent verification unavailable; execution completion is not proof of recovery."
        if self.execution_outcome in ("executed_but_unverified", "success"):
            return "Executed but unverified — execution completion is not proof of recovery."
        if self.verification_outcome == "skipped": return "Verification skipped — no success claim was made."
        if self.verification_outcome == "not_applicable": return "Verification not applicable."
        return "Verification unavailable — recovery remains uncertain."


def _safe_next(execution: str, verification: str) -> str:
    if execution == "awaiting_approval": return "Review the plan and explicitly approve or reject it; nothing has run."
    if execution == "interrupted": return "Inspect the journal and resources; do not automatically resume or repeat operations."
    if execution in ("partially_completed", "partially_rolled_back", "rollback_failed"):
        return "Review each affected resource and the recorded rollback evidence before any approved manual action."
    if execution == "rolled_back": return "Confirm the recorded rollback state; do not infer application health from rollback completion."
    if verification == "failed": return "Inspect the failure evidence and plan a separately approved correction."
    if verification in ("unavailable", "skipped"): return "Collect a supported independent check; do not treat execution success as recovery."
    return "Review the evidence and preserve the existing approval gate."


def present_verification(*, outcome: Mapping[str, Any] | None = None,
                         check: Mapping[str, Any] | None = None,
                         operation_id: str | None = None, attempt_id: str | None = None,
                         plan_id: str | None = None, repair_category: str | None = None,
                         approval_required: bool | None = None) -> VerificationView:
    """Normalize new matrix checks, outcome contracts, and old journal records."""
    contract = dict(outcome or {})
    if "outcome_contract" in contract and isinstance(contract["outcome_contract"], Mapping):
        contract = dict(contract["outcome_contract"])
    verification = dict(contract.get("verification") or {})
    check_data = dict(check or {})
    raw_vstatus = check_data.get("status", verification.get("status", "unavailable"))
    vstatus = {"VERIFIED":"verified", "FAILED":"failed", "UNAVAILABLE":"unavailable",
               "SKIPPED":"skipped", "NOT_APPLICABLE":"not_applicable"}.get(str(raw_vstatus).upper(), str(raw_vstatus).lower())
    if vstatus not in {"verified", "failed", "unavailable", "skipped", "not_applicable"}: vstatus = "unavailable"
    exec_status = str(contract.get("status", "unknown")).lower()
    if exec_status in ("verification_verified", "verification_failed", "verification_unavailable"):
        exec_status = str((outcome or {}).get("execution_status", "executed_but_unverified")).lower()
    if contract.get("success") is True and verification.get("verified") is True:
        exec_status = "verified_successful"
    if exec_status in ("verified_successful", "verified_success") and vstatus != "verified": exec_status = "executed_but_unverified"
    evidence = check_data.get("evidence") or verification.get("evidence") or verification.get("observations") or []
    if isinstance(evidence, (str, bytes)): evidence = [evidence]
    limitations = check_data.get("confidence_limitations") or check_data.get("limitations") or verification.get("limitations") or []
    if isinstance(limitations, str): limitations = [limitations]
    error = check_data.get("failure_detail") or verification.get("error") or verification.get("failure_detail")
    expected = check_data.get("expected", verification.get("expected"))
    actual = check_data.get("actual", verification.get("actual"))
    verified_signal = bool(check_data.get("status") == "VERIFIED" or verification.get("status") == "verified" or verification.get("verified") is True)
    if verified_signal and not evidence:
        vstatus = "unavailable"
        error = error or "Positive verification status lacked supporting evidence."
    return VerificationView(
        operation_id=operation_id or contract.get("operation_id"),
        attempt_id=attempt_id or contract.get("attempt_id"), plan_id=plan_id or contract.get("plan_id"),
        repair_category=repair_category or check_data.get("type") or check_data.get("category"),
        execution_outcome=exec_status, verification_outcome=vstatus,
        verification_method=check_data.get("evidence_source") or check_data.get("method") or verification.get("method"),
        expected_condition=expected, actual_observation=actual,
        supporting_evidence=tuple(evidence), confidence_limitations=tuple(str(item) for item in limitations),
        failure_or_uncertainty=error,
        recommended_next_action=_safe_next(exec_status, vstatus),
        approval_required=(approval_required if approval_required is not None else
            (contract.get("approval") or {}).get("status") in ("pending", "requires_approval")))
