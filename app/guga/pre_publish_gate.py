"""Pre-publish fact gate for local Guga publish packages."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.guga.research_service import normalize_research_bundle


def evaluate_pre_publish_gate(
    *,
    research_bundle: dict[str, Any] | None,
    article_text: str = "",
    platform_draft_texts: dict[str, str] | None = None,
    pending_review_threshold: int = 0,
) -> dict[str, Any]:
    """Evaluate whether fact-review status is ready for final package approval.

    The gate does not claim to verify truth. It only checks recorded human claim
    review status and whether removed claim text still appears in local drafts.
    """

    bundle = normalize_research_bundle(research_bundle or {}) if isinstance(research_bundle, dict) else {}
    claims = [claim for claim in bundle.get("preliminary_claims", []) if isinstance(claim, dict)]
    platform_draft_texts = platform_draft_texts or {}
    all_texts = {"article": article_text or "", **{key: value or "" for key, value in platform_draft_texts.items()}}

    confirmed = [claim for claim in claims if claim.get("review_status") == "confirmed"]
    pending = [claim for claim in claims if claim.get("review_status", "pending") == "pending"]
    disputed = [claim for claim in claims if claim.get("review_status") == "disputed"]
    removed = [claim for claim in claims if claim.get("review_status") == "removed"]
    removed_present = _removed_claims_still_present(removed, all_texts)

    blocked_reasons: list[str] = []
    warning_reasons: list[str] = []
    if disputed:
        blocked_reasons.append(f"{len(disputed)} disputed claims must be resolved before publish approval.")
    if removed_present:
        blocked_reasons.append(
            f"{len(removed_present)} removed claims still appear in article or platform drafts."
        )
    if pending and len(pending) > pending_review_threshold:
        warning_reasons.append(f"{len(pending)} claims are still pending human confirmation.")
    if not claims:
        warning_reasons.append("No claims were extracted; treat this as a manual fact-review warning.")

    if blocked_reasons:
        gate_status = "blocked"
    elif warning_reasons:
        gate_status = "review"
    else:
        gate_status = "pass"

    return {
        "status": gate_status,
        "can_publish": gate_status != "blocked",
        "blocked_reasons": blocked_reasons,
        "warning_reasons": warning_reasons,
        "disputed_claims": [_claim_gate_item(claim) for claim in disputed],
        "pending_claims": [_claim_gate_item(claim) for claim in pending],
        "removed_claims_still_present": removed_present,
        "confirmed_count": len(confirmed),
        "pending_count": len(pending),
        "disputed_count": len(disputed),
        "removed_count": len(removed),
        "claims_total": len(claims),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "This gate checks recorded human-review status and draft text. "
            "It does not automatically determine factual truth."
        ),
    }


def summarize_pre_publish_gate(gate: dict[str, Any]) -> str:
    status = gate.get("status", "review")
    if status == "pass":
        return "事实闸门通过，可进入人工最终审核；这不代表事实绝对真实。"
    if status == "blocked":
        return "当前还有事实风险，不建议真实发布；请先处理有争议或已移除但仍残留的事实。"
    return "当前还有事实需要人工确认；可以继续本地审核，但真实发布前建议先处理。"


def _removed_claims_still_present(
    removed_claims: list[dict[str, Any]],
    text_by_target: dict[str, str],
) -> list[dict[str, Any]]:
    present: list[dict[str, Any]] = []
    normalized_texts = {
        target: _normalize_for_match(text)
        for target, text in text_by_target.items()
        if text
    }
    for claim in removed_claims:
        claim_text = str(claim.get("claim") or "")
        normalized_claim = _normalize_for_match(claim_text)
        if not normalized_claim or len(normalized_claim) < 8:
            continue
        targets = [
            target
            for target, normalized_text in normalized_texts.items()
            if normalized_claim in normalized_text
        ]
        if targets:
            present.append({**_claim_gate_item(claim), "present_in": targets})
    return present


def _claim_gate_item(claim: dict[str, Any]) -> dict[str, Any]:
    return {
        "claim_id": claim.get("claim_id", ""),
        "claim": claim.get("claim", ""),
        "source_ref": claim.get("source_ref", ""),
        "source_label": claim.get("source_label", ""),
        "evidence_status": claim.get("evidence_status", ""),
        "source_type": claim.get("source_type", ""),
        "credibility_level": claim.get("credibility_level", ""),
        "review_status": claim.get("review_status", "pending"),
        "review_note": claim.get("review_note", ""),
        "removed_reason": claim.get("removed_reason", ""),
        "why_needs_verification": claim.get("why_needs_verification", ""),
    }


def _normalize_for_match(value: str) -> str:
    lowered = str(value or "").lower()
    return re.sub(r"[\s\W_]+", "", lowered, flags=re.UNICODE)
