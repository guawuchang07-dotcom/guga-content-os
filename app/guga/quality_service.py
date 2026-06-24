"""Rules-first quality gates for Guga AI Lab drafts."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.guga.account_loader import GugaAccountRules
from app.guga.artifacts import GugaArtifactStore
from app.guga.research_service import build_fact_review_summary, normalize_research_bundle


STATUS_BLOCKED = "BLOCKED"
STATUS_NEEDS_FIX = "NEEDS_FIX"
STATUS_PASS_WITH_HUMAN_REVIEW = "PASS_WITH_HUMAN_REVIEW"


@dataclass
class QualityResult:
    status: str
    summary: dict[str, Any]
    report_markdown: str


class GugaQualityService:
    """Checks style, structure, and risk markers. It does not prove facts."""

    def __init__(self, rules: GugaAccountRules, *, artifact_store: GugaArtifactStore | None = None):
        self.rules = rules
        self.store = artifact_store or GugaArtifactStore()
        self.banned = rules.banned_lexicon
        self.voice = rules.voice_profile

    def check_article(
        self,
        *,
        article: str,
        selected_topic: dict[str, Any],
        claims_to_verify: list[dict[str, Any]] | None = None,
        research_bundle_ref: str = "",
    ) -> QualityResult:
        claims_to_verify = claims_to_verify or []
        strict_hits = self._term_hits(article, self.banned.get("strict_ban", {}).get("terms", []))
        warn_hits = self._term_hits(article, self.banned.get("warn", {}).get("terms", []))
        pattern_hits = self._pattern_hits(article)
        readability = self._readability(article)
        hook_pass = self._hook_pass(article)
        cta_pass = self._cta_pass(article)
        has_research_bundle = bool(research_bundle_ref)
        research_bundle = self._load_research_bundle(research_bundle_ref)
        fact_check_summary = self._fact_check_summary(research_bundle, research_bundle_ref)
        research_needs_verification = int(fact_check_summary.get("needs_verification_count") or 0)
        fetch_failure_count = int(fact_check_summary.get("fetch_failure_count") or 0)
        disputed_count = int(fact_check_summary.get("disputed_count") or 0)

        strict_blocking = len(strict_hits) >= 3 or any(hit["severity"] == "strict_ban" for hit in pattern_hits)
        needs_fix = any(
            [
                strict_hits,
                len(warn_hits) >= 5,
                readability["long_sentence_ratio"] > readability["long_sentence_ratio_limit"],
                readability["dense_paragraphs"],
                not hook_pass,
                not cta_pass,
                not has_research_bundle,
                research_needs_verification,
                fetch_failure_count,
                disputed_count,
            ]
        )
        if strict_blocking:
            status = STATUS_BLOCKED
        elif needs_fix:
            status = STATUS_NEEDS_FIX
        else:
            status = STATUS_PASS_WITH_HUMAN_REVIEW

        summary = {
            "status": status,
            "strict_hits": strict_hits,
            "warn_hits": warn_hits,
            "pattern_hits": pattern_hits,
            "readability": readability,
            "hook_pass": hook_pass,
            "cta_pass": cta_pass,
            "has_research_bundle": has_research_bundle,
            "writer_claims_to_verify_count": len(claims_to_verify),
            "claims_to_verify_count": len(claims_to_verify) + research_needs_verification,
            "fact_check_summary": fact_check_summary,
        }
        report = self._build_report(
            selected_topic=selected_topic,
            summary=summary,
            claims_to_verify=claims_to_verify,
            fact_check_summary=fact_check_summary,
        )
        return QualityResult(status=status, summary=summary, report_markdown=report)

    def write_report(
        self,
        *,
        task_id: str,
        result: QualityResult,
        selected_topic: dict[str, Any],
    ) -> str:
        artifact = self.store.write_markdown(
            task_id=task_id,
            kind="quality_report",
            content=result.report_markdown,
            version=1,
            metadata={
                "status": result.status,
                "selected_topic_id": selected_topic.get("id"),
            },
        )
        return artifact.ref

    def _term_hits(self, text: str, terms: list[str]) -> list[dict[str, Any]]:
        hits = []
        for term in terms:
            count = text.count(term)
            if count:
                hits.append({"term": term, "count": count})
        return hits

    def _pattern_hits(self, text: str) -> list[dict[str, Any]]:
        hits = []
        for rule in self.banned.get("pattern_rules", []):
            pattern = rule.get("pattern", "")
            try:
                regex = re.compile(pattern)
            except re.error:
                continue
            matches = regex.findall(text)
            threshold = int(rule.get("threshold") or 1)
            if len(matches) >= threshold:
                hits.append(
                    {
                        "id": rule.get("id", ""),
                        "count": len(matches),
                        "severity": rule.get("severity", "warn"),
                        "action": rule.get("action", ""),
                    }
                )
        return hits

    def _readability(self, text: str) -> dict[str, Any]:
        sentence_rules = self.voice.get("sentence_rules", {})
        hard_max = int(sentence_rules.get("hard_max_chinese_chars") or 35)
        ratio_limit = float(sentence_rules.get("long_sentence_ratio_limit") or 0.1)
        paragraph_max_sentences = int(sentence_rules.get("paragraph_max_sentences") or 3)

        sentences = self._split_sentences(text)
        long_sentences = [
            {"text": sentence, "chinese_chars": self._count_chinese_chars(sentence)}
            for sentence in sentences
            if self._count_chinese_chars(sentence) > hard_max
        ]
        paragraphs = [
            paragraph.strip()
            for paragraph in re.split(r"\n\s*\n", text)
            if paragraph.strip() and not paragraph.strip().startswith("#")
        ]
        dense = []
        for index, paragraph in enumerate(paragraphs, start=1):
            count = len(self._split_sentences(paragraph))
            if count > paragraph_max_sentences:
                dense.append({"index": index, "sentence_count": count, "preview": paragraph[:80]})
        long_ratio = len(long_sentences) / len(sentences) if sentences else 0
        return {
            "sentences_checked": len(sentences),
            "hard_max_chinese_chars": hard_max,
            "long_sentences": long_sentences[:8],
            "long_sentence_count": len(long_sentences),
            "long_sentence_ratio": round(long_ratio, 3),
            "long_sentence_ratio_limit": ratio_limit,
            "dense_paragraphs": dense[:5],
            "dense_paragraph_count": len(dense),
        }

    def _hook_pass(self, text: str) -> bool:
        first_sentences = " ".join(self._split_sentences(text)[:3])
        return bool(re.search(r"先说结论|结果|踩坑|实测|跑|别急|真正|我拿", first_sentences))

    def _cta_pass(self, text: str) -> bool:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        ending = " ".join(paragraphs[-3:])
        return bool(re.search(r"你|评论|下一篇|试|告诉|建议|别把|如果", ending))

    def _split_sentences(self, text: str) -> list[str]:
        clean = re.sub(r"```[\s\S]*?```", "", text)
        return [item.strip() for item in re.split(r"[。！？!?]\s*|\n+", clean) if item.strip()]

    def _count_chinese_chars(self, text: str) -> int:
        return len(re.findall(r"[\u3400-\u9fff]", text))

    def _load_research_bundle(self, ref: str) -> dict[str, Any]:
        if not ref:
            return {}
        try:
            data = self.store.read_json(ref)
            if isinstance(data, dict):
                return normalize_research_bundle(data)
            return data if isinstance(data, dict) else {}
        except Exception:
            try:
                raw_text = self.store.read_text(ref)
                data = json.loads(raw_text)
                return normalize_research_bundle(data) if isinstance(data, dict) else {}
            except Exception as exc:
                return {"load_error": str(exc)}

    def _fact_check_summary(self, research_bundle: dict[str, Any], research_bundle_ref: str) -> dict[str, Any]:
        if not research_bundle_ref:
            return {
                "available": False,
                "research_bundle_ref": "",
                "summary_text": "No research bundle was attached, so facts still need human review.",
                "needs_verification_count": 0,
                "fetch_failure_count": 0,
                "user_supported_count": 0,
                "source_fetched_count": 0,
                "claims_total": 0,
                "needs_verification_claims": [],
                "claims_only_supported_by_user_input": [],
                "fetch_failures": [],
                "pending_count": 0,
                "confirmed_count": 0,
                "disputed_count": 0,
                "removed_count": 0,
                "high_risk_sources_count": 0,
                "source_type_counts": {},
            }
        if research_bundle.get("load_error"):
            return {
                "available": False,
                "research_bundle_ref": research_bundle_ref,
                "summary_text": "Research bundle exists but could not be parsed.",
                "load_error": research_bundle.get("load_error"),
                "needs_verification_count": 0,
                "fetch_failure_count": 0,
                "user_supported_count": 0,
                "source_fetched_count": 0,
                "claims_total": 0,
                "needs_verification_claims": [],
                "claims_only_supported_by_user_input": [],
                "fetch_failures": [],
                "pending_count": 0,
                "confirmed_count": 0,
                "disputed_count": 0,
                "removed_count": 0,
                "high_risk_sources_count": 0,
                "source_type_counts": {},
            }

        research_bundle = normalize_research_bundle(research_bundle)
        review_summary = build_fact_review_summary(research_bundle)
        source_summary = research_bundle.get("source_summary") or {}
        needs_count = int(review_summary.get("needs_verification_count") or 0)
        failure_count = int(review_summary.get("fetch_failure_count") or 0)
        summary_text = review_summary.get("summary_text") or "Human review is still recommended."

        return {
            "available": True,
            "research_bundle_ref": research_bundle_ref,
            "summary_text": summary_text,
            "source_summary": source_summary,
            "claims_total": review_summary.get("claims_total", 0),
            "needs_verification_count": needs_count,
            "fetch_failure_count": failure_count,
            "user_supported_count": review_summary.get("user_supported_count", 0),
            "source_fetched_count": review_summary.get("source_fetched_count", 0),
            "pending_count": review_summary.get("pending_count", 0),
            "confirmed_count": review_summary.get("confirmed_count", 0),
            "disputed_count": review_summary.get("disputed_count", 0),
            "removed_count": review_summary.get("removed_count", 0),
            "active_claims_count": review_summary.get("active_claims_count", 0),
            "high_risk_sources_count": review_summary.get("high_risk_sources_count", 0),
            "source_type_counts": review_summary.get("source_type_counts", {}),
            "needs_verification_claims": review_summary.get("needs_verification_claims", []),
            "confirmed_claims": review_summary.get("confirmed_claims", []),
            "disputed_claims": review_summary.get("disputed_claims", []),
            "removed_claims": review_summary.get("removed_claims", []),
            "claims_only_supported_by_user_input": review_summary.get("claims_only_supported_by_user_input", []),
            "fetch_failures": review_summary.get("fetch_failures", []),
            "high_risk_sources": review_summary.get("high_risk_sources", []),
            "publish_review_guidance": review_summary.get("publish_review_guidance", ""),
            "can_enter_publish_review": review_summary.get("can_enter_publish_review", True),
            "note": review_summary.get("note", ""),
        }

    def _build_report(
        self,
        *,
        selected_topic: dict[str, Any],
        summary: dict[str, Any],
        claims_to_verify: list[dict[str, Any]],
        fact_check_summary: dict[str, Any],
    ) -> str:
        lines = [
            "# Auto Quality Report",
            "",
            "## Summary",
            "",
            f"- Topic: {selected_topic.get('title', 'unknown')}",
            f"- Pillar: {selected_topic.get('pillar_name', selected_topic.get('pillar_id', 'unknown'))}",
            f"- Truth Label: {selected_topic.get('truth_label', 'unknown')}",
            f"- Status: {summary['status']}",
            "",
            "## Gate Results",
            "",
            f"- Gate 1 Research Bundle: {'PRESENT' if summary['has_research_bundle'] else 'MISSING'}",
            f"- Gate 2 Voice: {'NEEDS_REVIEW' if summary['strict_hits'] or summary['warn_hits'] else 'PASS'}",
            f"- Gate 3 Structure: {'PASS' if summary['hook_pass'] and summary['cta_pass'] else 'NEEDS_FIX'}",
            "- Gate 4 Fact Correctness: HUMAN_REVIEW_REQUIRED",
            "",
            "## Voice Scan",
            "",
            f"- Strict banned hits: {len(summary['strict_hits'])}",
            f"- Warning hits: {len(summary['warn_hits'])}",
            f"- Pattern hits: {len(summary['pattern_hits'])}",
            "",
            "## Readability",
            "",
            f"- Sentences checked: {summary['readability']['sentences_checked']}",
            f"- Long sentence ratio: {summary['readability']['long_sentence_ratio']}",
            f"- Dense paragraphs: {summary['readability']['dense_paragraph_count']}",
            "",
            "## Fact Risk Summary",
            "",
            f"- Research bundle: {'PRESENT' if summary['has_research_bundle'] else 'MISSING'}",
            f"- Extracted claims: {fact_check_summary.get('claims_total', 0)}",
            f"- Needs verification: {fact_check_summary.get('needs_verification_count', 0)}",
            f"- Only supported by user input: {fact_check_summary.get('user_supported_count', 0)}",
            f"- URL fetch failures: {fact_check_summary.get('fetch_failure_count', 0)}",
            f"- Confirmed claims: {fact_check_summary.get('confirmed_count', 0)}",
            f"- Pending claims: {fact_check_summary.get('pending_count', 0)}",
            f"- Disputed claims: {fact_check_summary.get('disputed_count', 0)}",
            f"- Removed claims: {fact_check_summary.get('removed_count', 0)}",
            f"- High-risk sources: {fact_check_summary.get('high_risk_sources_count', 0)}",
            f"- Note: {fact_check_summary.get('summary_text', 'Human review required.')}",
            f"- Publish guidance: {fact_check_summary.get('publish_review_guidance', 'Human review required.')}",
            "",
            "## Claim Status Governance",
            "",
            f"- Pending: {fact_check_summary.get('pending_count', 0)}",
            f"- Confirmed: {fact_check_summary.get('confirmed_count', 0)}",
            f"- Disputed: {fact_check_summary.get('disputed_count', 0)}",
            f"- Removed: {fact_check_summary.get('removed_count', 0)}",
            "- Human confirmation records review state; it is not an absolute proof of truth.",
            "",
            "## Source Credibility",
            "",
            f"- Source type counts: {json.dumps(fact_check_summary.get('source_type_counts', {}), ensure_ascii=False)}",
            f"- High-risk source count: {fact_check_summary.get('high_risk_sources_count', 0)}",
            "- Official or fetched sources are stronger review evidence, but still need context checks.",
            "",
            "## Publish Readiness",
            "",
            f"- Can enter publish review: {fact_check_summary.get('can_enter_publish_review', True)}",
            f"- Guidance: {fact_check_summary.get('publish_review_guidance', 'Human review required.')}",
            "",
            "## Items Needing Human Review",
            "",
        ]
        if claims_to_verify:
            for claim in claims_to_verify:
                lines.append(f"- {claim.get('claim') or claim}")
        for claim in fact_check_summary.get("needs_verification_claims", [])[:10]:
            if isinstance(claim, dict):
                lines.append(f"- {claim.get('claim')} ({claim.get('evidence_status')})")
            else:
                lines.append(f"- {claim}")
        if not claims_to_verify and not fact_check_summary.get("needs_verification_claims"):
            lines.append("- No claims_to_verify were provided. Human review still required.")
        if fact_check_summary.get("fetch_failures"):
            lines.extend(["", "## URL Fetch Failures", ""])
            for failure in fact_check_summary.get("fetch_failures", [])[:8]:
                lines.append(f"- {failure.get('url')}: {failure.get('reason')}")
        lines.extend(
            [
                "",
                "## Automation Note",
                "",
                "- This report checks style, structure, file presence, and risk markers.",
                "- It does not prove factual correctness.",
            ]
        )
        return "\n".join(lines) + "\n"
