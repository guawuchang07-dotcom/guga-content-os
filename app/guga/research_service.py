"""Local research bundle builder for Guga content tasks.

The service intentionally avoids paid model calls. It extracts URLs and pasted
source text from user input, fetches only ordinary HTTP(S) pages with tight
limits, then produces a structured bundle that downstream quality gates can
inspect.
"""
from __future__ import annotations

import html
import hashlib
import ipaddress
import re
import socket
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import urlparse


Fetcher = Callable[..., dict[str, Any]]
CLAIM_REVIEW_STATUSES = {"pending", "confirmed", "disputed", "removed"}

URL_RE = re.compile(r"https?://[^\s<>'\"）)】\]]+", re.IGNORECASE)
SOURCE_MARKER_RE = re.compile(
    r"(根据以下资料|原文如下|来源[:：]|资料[:：]|参考[:：]|source[:：])",
    re.IGNORECASE,
)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])\s*|\n+")
NUMBER_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*(?:%|倍|万|亿|元|美元|人民币|MB|GB|秒|分钟|小时|天|年|次)|"
    r"\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2})?|"
    r"[一二三四五六七八九十百千万亿]+(?:倍|万|亿|成))"
)
DATE_RE = re.compile(r"\b(?:20\d{2}|19\d{2})\b|今天|昨天|明天|今年|去年|本周|上周|本月|上月")
MODEL_OR_COMPANY_RE = re.compile(
    r"\b(?:OpenAI|Anthropic|Google|Microsoft|Meta|NVIDIA|Claude|Sonnet|Gemini|"
    r"GPT-?[\w.]*|GPT Image ?2|LCONAI|DeepSeek|Qwen|Kimi|Sora|Runway|Midjourney|Grok)\b|"
    r"小红书|抖音|微信|公众号|X/Twitter",
    re.IGNORECASE,
)
JUDGEMENT_RE = re.compile(
    r"第一|最好|最佳|最便宜|最强|唯一|必须|提升|下降|降低|增长|超过|领先|取代|淘汰|证明|显示|一定|必然|不会|全自动"
)
CONCLUSION_RE = re.compile(r"结论|核心观点|真正|意味着|说明|我认为|我识别到|关键是|难点是")


def _sanitize_knowledge_hit(hit: dict[str, Any]) -> dict[str, Any]:
    """白名单清洗单条 knowledge hit，防止前端传入奇怪字段污染 bundle。"""
    if not isinstance(hit, dict):
        return {}
    allowed = {
        "document_id": str,
        "document_title": str,
        "chunk_id": str,
        "chunk_text": str,
        "score": float,
        "matched_terms": list,
        "reason": str,
        "document_category": str,
        "document_tags": list,
    }
    cleaned: dict[str, Any] = {}
    for key, cast in allowed.items():
        if key not in hit:
            continue
        val = hit[key]
        if key in ("matched_terms", "document_tags"):
            cleaned[key] = [str(t) for t in (val if isinstance(val, list) else [])]
        elif key == "score":
            try:
                cleaned[key] = float(val)
            except (TypeError, ValueError):
                cleaned[key] = 0.0
        else:
            cleaned[key] = str(val) if val is not None else ""
    # 补默认值
    cleaned.setdefault("matched_terms", [])
    cleaned.setdefault("document_tags", [])
    cleaned.setdefault("score", 0.0)
    cleaned.setdefault("document_category", "未分类")
    cleaned.setdefault("reason", "")
    cleaned.setdefault("selected_by_user", True)
    cleaned.setdefault("source_type", "private_knowledge")
    return cleaned


def build_research_bundle(
    topic_input: str,
    *,
    selected_topic: dict[str, Any] | None = None,
    timeout_seconds: float = 6.0,
    max_response_bytes: int = 120_000,
    fetcher: Fetcher | None = None,
    knowledge_retrieval: Any | None = None,
    use_knowledge: bool | None = None,
    selected_knowledge_hits: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a structured research bundle from user-provided material.

    When ``knowledge_retrieval`` is provided, the bundle also includes
    ``knowledge_hits`` from the local private knowledge base (task package 2).

    Task package 10 — user selection support:
    - ``selected_knowledge_hits``: when provided (even if empty list), only
      these user-confirmed hits are used; automatic retrieval is skipped.
    - ``use_knowledge=False``: explicitly disables knowledge hits; the bundle
      will contain ``knowledge_hits=[]``.
    - When neither is provided, falls back to the original auto-retrieve logic
      (backward compatible).
    """

    text = topic_input or ""
    selected_topic = selected_topic or {}
    urls = extract_urls(text)
    pasted_segments = extract_pasted_source_segments(text)
    fetcher = fetcher or fetch_url_source

    url_sources: list[dict[str, Any]] = []
    fetch_failures: list[dict[str, Any]] = []
    for index, url in enumerate(urls, start=1):
        source_ref = f"url:{index}"
        source, failure = _fetch_url_for_bundle(
            url,
            source_ref=source_ref,
            timeout_seconds=timeout_seconds,
            max_response_bytes=max_response_bytes,
            fetcher=fetcher,
        )
        if source:
            url_sources.append(source)
        if failure:
            fetch_failures.append(failure)

    preliminary_claims: list[dict[str, Any]] = []
    for source in url_sources:
        source_text = "\n".join(
            item
            for item in [
                source.get("title", ""),
                source.get("description", ""),
                source.get("text_excerpt", ""),
            ]
            if item
        )
        preliminary_claims.extend(
            extract_claims(
                source_text,
                source_ref=source["source_ref"],
                source_label=source.get("title") or source.get("url") or source["source_ref"],
                evidence_status="source_fetched",
            )
        )

    for segment in pasted_segments:
        preliminary_claims.extend(
            extract_claims(
                segment.get("text", ""),
                source_ref=segment["source_ref"],
                source_label=segment.get("source_label", segment["source_ref"]),
                evidence_status="supported_by_input",
            )
        )

    if not preliminary_claims:
        preliminary_claims.extend(
            extract_claims(
                _remove_urls(text),
                source_ref="input:raw",
                source_label="用户输入",
                evidence_status="supported_by_input",
                limit=8,
            )
        )

    preliminary_claims = _dedupe_claims(preliminary_claims)
    failed_claims = _claims_from_failed_urls(text, fetch_failures)
    preliminary_claims = _dedupe_claims([*preliminary_claims, *failed_claims])

    needs_verification_claims = [
        claim
        for claim in preliminary_claims
        if claim.get("evidence_status") in {"supported_by_input", "needs_verification", "fetch_failed"}
        or set(claim.get("risk_tags", [])) & {"number", "date", "judgement"}
    ]

    user_supported_count = sum(
        1 for claim in preliminary_claims if claim.get("evidence_status") == "supported_by_input"
    )
    source_fetched_count = sum(1 for claim in preliminary_claims if claim.get("evidence_status") == "source_fetched")

    # ---- Task package 10: knowledge hits selection logic ----
    knowledge_hits: list[dict[str, Any]] = []

    # 优先级 1: 用户明确传入了 selected_knowledge_hits（含空列表）
    if selected_knowledge_hits is not None:
        knowledge_hits = [
            _sanitize_knowledge_hit(hit)
            for hit in selected_knowledge_hits
            if isinstance(hit, dict) and hit.get("chunk_id")
        ]
    # 优先级 2: 用户明确 use_knowledge=False
    elif use_knowledge is False:
        knowledge_hits = []
    # 优先级 3: 旧逻辑——自动检索
    elif use_knowledge is None or use_knowledge is True:
        if knowledge_retrieval is not None:
            _knowledge_query = " ".join(
                part for part in [
                    _remove_urls(text),
                    str(selected_topic.get("title", "") or ""),
                ] if part
            ).strip()
            if _knowledge_query:
                try:
                    knowledge_hits = knowledge_retrieval.retrieve(_knowledge_query, limit=20)
                except Exception:
                    knowledge_hits = []

    bundle = {
        "schema_version": "guga_research_bundle.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selected_topic": selected_topic,
        "input_summary": {
            "char_count": len(text),
            "url_count": len(urls),
            "pasted_segment_count": len(pasted_segments),
            "preview": _shorten(_remove_urls(text), 420),
        },
        "url_sources": url_sources,
        "pasted_source_segments": [
            {
                **segment,
                "text_excerpt": _shorten(segment.get("text", ""), 900),
            }
            for segment in pasted_segments
        ],
        "preliminary_claims": preliminary_claims,
        "needs_verification_claims": needs_verification_claims,
        "fetch_failures": fetch_failures,
        "source_summary": {
            "total_sources": len(url_sources) + len(pasted_segments),
            "fetched_url_count": len(url_sources),
            "failed_url_count": len(fetch_failures),
            "pasted_segment_count": len(pasted_segments),
        },
        "risk_summary": {
            "claims_total": len(preliminary_claims),
            "needs_verification_count": len(needs_verification_claims),
            "user_supported_count": user_supported_count,
            "source_fetched_count": source_fetched_count,
            "fetch_failed_count": len(fetch_failures),
        },
        "notes": [
            "This bundle organizes sources and risk markers; it does not prove factual correctness.",
            "Fetched snippets are evidence to review, not a final verification result.",
        ],
        "knowledge_hits": knowledge_hits,
    }
    return normalize_research_bundle(bundle)


def extract_urls(text: str) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for match in URL_RE.findall(text or ""):
        url = _clean_url(match)
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def extract_pasted_source_segments(text: str) -> list[dict[str, Any]]:
    clean = _remove_urls(text or "").strip()
    if not clean:
        return []

    segments: list[dict[str, Any]] = []
    marker_matches = list(SOURCE_MARKER_RE.finditer(clean))
    for index, match in enumerate(marker_matches, start=1):
        start = match.end()
        end = marker_matches[index].start() if index < len(marker_matches) else len(clean)
        segment_text = clean[start:end].strip(" \n\r\t:：")
        if len(segment_text) >= 40:
            segments.append(
                {
                    "source_ref": f"input:{index}",
                    "source_label": match.group(1).rstrip(":："),
                    "text": _shorten(segment_text, 4_000),
                    "char_count": len(segment_text),
                }
            )

    if not segments and len(clean) >= 180:
        segments.append(
            {
                "source_ref": "input:1",
                "source_label": "用户粘贴长文本",
                "text": _shorten(clean, 4_000),
                "char_count": len(clean),
            }
        )
    return segments


def fetch_url_source(
    url: str,
    *,
    timeout_seconds: float = 6.0,
    max_response_bytes: int = 120_000,
) -> dict[str, Any]:
    """Fetch a small static HTTP(S) text/html snippet without executing JS."""

    validate_public_http_url(url)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "GugaContentOS/0.1 (+local research bundle)",
            "Accept": "text/html,text/plain;q=0.9,*/*;q=0.2",
        },
    )
    context = ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=timeout_seconds, context=context) as response:
        content_type = response.headers.get("Content-Type", "")
        raw = response.read(max_response_bytes + 1)

    truncated = len(raw) > max_response_bytes
    raw = raw[:max_response_bytes]
    encoding = _encoding_from_content_type(content_type) or "utf-8"
    text = raw.decode(encoding, errors="replace")
    title, description, text_excerpt = extract_page_parts(text, content_type=content_type)
    return {
        "url": url,
        "title": title,
        "description": description,
        "text_excerpt": text_excerpt,
        "content_type": content_type,
        "truncated": truncated,
    }


def validate_public_http_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Only http/https URLs are allowed")
    if not parsed.hostname:
        raise ValueError("URL host is missing")
    if _blocked_host(parsed.hostname):
        raise ValueError("Local, private, or internal hosts are not allowed")


def extract_page_parts(text: str, *, content_type: str = "") -> tuple[str, str, str]:
    if "html" not in (content_type or "").lower() and not re.search(r"<html|<p|<title", text, re.I):
        excerpt = _shorten(_compact_text(text), 3_000)
        return "", "", excerpt

    title = _extract_title(text)
    description = _extract_meta_description(text)
    body = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", text)
    body = re.sub(r"(?i)</(p|div|li|h[1-6]|article|section)>", "\n", body)
    body = re.sub(r"(?is)<[^>]+>", " ", body)
    body = html.unescape(body)
    lines = [_compact_text(line) for line in body.splitlines()]
    paragraphs = [line for line in lines if len(line) >= 24]
    if not paragraphs:
        paragraphs = [item for item in re.split(r"[。.!?！？]\s*", _compact_text(body)) if len(item) >= 24]
    return title, description, _shorten("\n".join(paragraphs[:8]), 3_000)


def extract_claims(
    text: str,
    *,
    source_ref: str,
    source_label: str,
    evidence_status: str,
    limit: int = 16,
) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for sentence in _split_sentences(text):
        if len(sentence) < 10:
            continue
        tags = _risk_tags(sentence)
        if not tags:
            continue
        claims.append(
            {
                "claim": _shorten(sentence, 260),
                "source_ref": source_ref,
                "source_label": source_label,
                "evidence_status": evidence_status,
                "risk_tags": tags,
                "why_needs_verification": _verification_reason(evidence_status, tags),
            }
        )
        if len(claims) >= limit:
            break
    return claims


def normalize_research_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Return a bundle with stable source ids, claim ids, and review defaults."""

    if not isinstance(bundle, dict):
        return {}
    normalized = dict(bundle)

    url_sources = [
        _normalize_source(source, fallback_ref=f"url:{index}", default_type="fetched_webpage")
        for index, source in enumerate(normalized.get("url_sources") or [], start=1)
        if isinstance(source, dict)
    ]
    pasted_segments = [
        _normalize_source(segment, fallback_ref=f"input:{index}", default_type="user_pasted")
        for index, segment in enumerate(normalized.get("pasted_source_segments") or [], start=1)
        if isinstance(segment, dict)
    ]
    fetch_failures = [
        _normalize_source(failure, fallback_ref=f"url_failed:{index}", default_type="fetch_failed")
        for index, failure in enumerate(normalized.get("fetch_failures") or [], start=1)
        if isinstance(failure, dict)
    ]
    existing_catalog = [
        _normalize_source(source, fallback_ref=f"source:{index}", default_type="fetched_webpage")
        for index, source in enumerate(normalized.get("source_catalog") or [], start=1)
        if isinstance(source, dict)
    ]

    source_lookup: dict[str, dict[str, Any]] = {}
    merged_sources: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    for source in [*url_sources, *pasted_segments, *fetch_failures, *existing_catalog]:
        source_key = str(source.get("source_ref") or source.get("source_id"))
        if source_key in seen_sources:
            continue
        seen_sources.add(source_key)
        source_lookup[source_key] = source
        merged_sources.append(source)

    preliminary_claims = _normalize_claim_list(normalized.get("preliminary_claims") or [], source_lookup)
    needs_claims = _normalize_claim_list(normalized.get("needs_verification_claims") or [], source_lookup)
    claim_by_id = {claim["claim_id"]: claim for claim in preliminary_claims}
    for claim in needs_claims:
        claim_by_id.setdefault(claim["claim_id"], claim)
    needs_ids = {
        claim["claim_id"]
        for claim in needs_claims
        if claim.get("review_status", "pending") in {"pending", "disputed"}
    }
    needs_ids.update(
        claim["claim_id"]
        for claim in preliminary_claims
        if _claim_needs_review(claim)
    )
    needs_verification_claims = [
        claim_by_id[claim_id]
        for claim_id in [claim["claim_id"] for claim in preliminary_claims]
        if claim_id in needs_ids and claim_id in claim_by_id
    ]

    normalized["url_sources"] = url_sources
    normalized["pasted_source_segments"] = pasted_segments
    normalized["fetch_failures"] = fetch_failures
    normalized["preliminary_claims"] = preliminary_claims
    normalized["needs_verification_claims"] = needs_verification_claims
    normalized["source_catalog"] = merged_sources
    normalized["source_summary"] = {
        **(normalized.get("source_summary") or {}),
        "total_sources": len(url_sources) + len(pasted_segments),
        "fetched_url_count": len(url_sources),
        "failed_url_count": len(fetch_failures),
        "pasted_segment_count": len(pasted_segments),
        "source_type_counts": _count_by_key(merged_sources, "source_type"),
    }

    fact_review = build_fact_review_summary(normalized)
    normalized["claim_review_summary"] = fact_review
    normalized["risk_summary"] = {
        **(normalized.get("risk_summary") or {}),
        "claims_total": fact_review["claims_total"],
        "needs_verification_count": fact_review["needs_verification_count"],
        "user_supported_count": fact_review["user_supported_count"],
        "source_fetched_count": fact_review["source_fetched_count"],
        "fetch_failed_count": fact_review["fetch_failure_count"],
        "confirmed_count": fact_review["confirmed_count"],
        "pending_count": fact_review["pending_count"],
        "disputed_count": fact_review["disputed_count"],
        "removed_count": fact_review["removed_count"],
        "high_risk_sources_count": fact_review["high_risk_sources_count"],
    }
    return normalized


def build_fact_review_summary(bundle: dict[str, Any]) -> dict[str, Any]:
    claims = [claim for claim in bundle.get("preliminary_claims") or [] if isinstance(claim, dict)]
    sources = [source for source in bundle.get("source_catalog") or [] if isinstance(source, dict)]
    if not sources:
        sources = [
            source
            for source in [
                *(bundle.get("url_sources") or []),
                *(bundle.get("pasted_source_segments") or []),
                *(bundle.get("fetch_failures") or []),
            ]
            if isinstance(source, dict)
        ]

    pending = [claim for claim in claims if claim.get("review_status", "pending") == "pending"]
    confirmed = [claim for claim in claims if claim.get("review_status") == "confirmed"]
    disputed = [claim for claim in claims if claim.get("review_status") == "disputed"]
    removed = [claim for claim in claims if claim.get("review_status") == "removed"]
    active = [claim for claim in claims if claim.get("review_status", "pending") != "removed"]
    high_risk_sources = [
        source
        for source in sources
        if source.get("source_type") in {"user_pasted", "fetch_failed", "blog_or_community"}
        or source.get("credibility_level") in {"low", "unknown"}
    ]
    fetch_failures = [source for source in sources if source.get("source_type") == "fetch_failed"]
    user_supported = [claim for claim in active if claim.get("evidence_status") == "supported_by_input"]
    source_fetched = [claim for claim in active if claim.get("evidence_status") == "source_fetched"]
    needs_review = [claim for claim in active if claim.get("review_status", "pending") in {"pending", "disputed"}]
    if disputed:
        summary_text = f"{len(disputed)} disputed claims need resolution before publishing."
    elif pending:
        summary_text = f"{len(pending)} claims are still pending human confirmation."
    elif removed:
        summary_text = f"All active claims were reviewed; {len(removed)} removed claims are excluded."
    elif confirmed:
        summary_text = f"All {len(confirmed)} active claims were marked confirmed by a human reviewer."
    else:
        summary_text = "No reviewable claims were extracted."

    return {
        "available": True,
        "summary_text": summary_text,
        "claims_total": len(claims),
        "active_claims_count": len(active),
        "pending_count": len(pending),
        "confirmed_count": len(confirmed),
        "disputed_count": len(disputed),
        "removed_count": len(removed),
        "needs_verification_count": len(needs_review),
        "fetch_failure_count": len(fetch_failures),
        "user_supported_count": len(user_supported),
        "source_fetched_count": len(source_fetched),
        "high_risk_sources_count": len(high_risk_sources),
        "source_type_counts": _count_by_key(sources, "source_type"),
        "needs_verification_claims": needs_review[:10],
        "confirmed_claims": confirmed[:10],
        "disputed_claims": disputed[:10],
        "removed_claims": removed[:10],
        "claims_only_supported_by_user_input": user_supported[:10],
        "fetch_failures": fetch_failures[:8],
        "high_risk_sources": high_risk_sources[:8],
        "publish_review_guidance": (
            "Resolve disputed claims before final publish package approval."
            if disputed
            else "Confirm pending high-risk claims before real platform publishing."
            if pending or high_risk_sources
            else "Fact review statuses are ready for local package review."
        ),
        "can_enter_publish_review": not disputed,
        "note": "Human confirmation records review status; it is not an absolute guarantee of truth.",
    }


def update_claim_review(
    bundle: dict[str, Any],
    *,
    claim_id: str,
    review_status: str,
    reviewer: str,
    reviewed_at: str,
    review_note: str = "",
    removed_reason: str = "",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    if review_status not in CLAIM_REVIEW_STATUSES:
        raise ValueError(f"Unsupported review_status: {review_status}")

    normalized = normalize_research_bundle(bundle)
    old_claim: dict[str, Any] | None = None
    updated_claim: dict[str, Any] | None = None
    for claim in normalized.get("preliminary_claims", []):
        if claim.get("claim_id") != claim_id:
            continue
        old_claim = dict(claim)
        claim["review_status"] = review_status
        claim["reviewer"] = reviewer
        claim["reviewed_at"] = reviewed_at
        claim["review_note"] = review_note
        claim["removed_reason"] = removed_reason if review_status == "removed" else ""
        updated_claim = dict(claim)
        break

    if updated_claim is None:
        raise KeyError(f"Claim not found: {claim_id}")

    updated_by_id = {updated_claim["claim_id"]: updated_claim}
    normalized["needs_verification_claims"] = [
        updated_by_id.get(claim.get("claim_id"), claim)
        for claim in normalized.get("needs_verification_claims", [])
        if updated_by_id.get(claim.get("claim_id"), claim).get("review_status", "pending") in {"pending", "disputed"}
    ]
    normalized = normalize_research_bundle(normalized)
    return normalized, old_claim or {}, updated_claim


def _fetch_url_for_bundle(
    url: str,
    *,
    source_ref: str,
    timeout_seconds: float,
    max_response_bytes: int,
    fetcher: Fetcher,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    try:
        validate_public_http_url(url)
        try:
            result = fetcher(url, timeout_seconds=timeout_seconds, max_response_bytes=max_response_bytes)
        except TypeError:
            result = fetcher(url)
        if result.get("ok") is False:
            raise ValueError(str(result.get("reason") or "fetcher returned ok=false"))
        return (
            {
                "source_ref": source_ref,
                "source_label": result.get("title") or url,
                "url": url,
                "status": "fetched",
                "title": result.get("title", ""),
                "description": result.get("description", ""),
                "text_excerpt": _shorten(result.get("text_excerpt", ""), 3_000),
                "content_type": result.get("content_type", ""),
                "truncated": bool(result.get("truncated", False)),
            },
            None,
        )
    except (ValueError, urllib.error.URLError, TimeoutError, socket.timeout) as exc:
        return None, {
            "source_ref": source_ref,
            "url": url,
            "status": "failed",
            "reason": str(exc),
        }


def _normalize_source(source: dict[str, Any], *, fallback_ref: str, default_type: str) -> dict[str, Any]:
    normalized = dict(source)
    source_ref = str(normalized.get("source_ref") or normalized.get("source_id") or fallback_ref)
    normalized["source_ref"] = source_ref
    normalized["source_id"] = str(normalized.get("source_id") or _stable_id("source", source_ref, normalized.get("url", ""), normalized.get("source_label", "")))
    source_type = str(normalized.get("source_type") or _infer_source_type(normalized, default_type))
    normalized["source_type"] = source_type
    credibility = source_credibility(source_type)
    normalized.setdefault("credibility_level", credibility["level"])
    normalized.setdefault("credibility_hint", credibility["hint"])
    normalized.setdefault("requires_human_confirmation", credibility["requires_human_confirmation"])
    normalized.setdefault("source_label", normalized.get("title") or normalized.get("url") or source_ref)
    return normalized


def source_credibility(source_type: str) -> dict[str, Any]:
    mapping = {
        "official_doc": {
            "level": "high",
            "hint": "Official documentation is usually stronger evidence, but still check dates and scope.",
            "requires_human_confirmation": False,
        },
        "company_announcement": {
            "level": "high",
            "hint": "Company announcements are useful primary sources, but may still be selective.",
            "requires_human_confirmation": False,
        },
        "media_report": {
            "level": "medium",
            "hint": "Media reports need source/date review before using precise claims.",
            "requires_human_confirmation": True,
        },
        "blog_or_community": {
            "level": "low",
            "hint": "Blog or community content should be corroborated before publishing.",
            "requires_human_confirmation": True,
        },
        "user_pasted": {
            "level": "unknown",
            "hint": "User-pasted material is not independently verified by the system.",
            "requires_human_confirmation": True,
        },
        "fetched_webpage": {
            "level": "medium",
            "hint": "A webpage snippet was fetched; review source identity and context.",
            "requires_human_confirmation": True,
        },
        "fetch_failed": {
            "level": "low",
            "hint": "The URL could not be fetched and cannot support a factual claim.",
            "requires_human_confirmation": True,
        },
        "demo_source": {
            "level": "medium",
            "hint": "Demo source is built into the local stable demo and is not a fetched real webpage.",
            "requires_human_confirmation": True,
        },
    }
    return dict(mapping.get(source_type, mapping["fetched_webpage"]))


def _infer_source_type(source: dict[str, Any], default_type: str) -> str:
    if default_type == "fetch_failed" or source.get("status") == "failed":
        return "fetch_failed"
    if default_type == "user_pasted" or str(source.get("source_ref", "")).startswith("input:"):
        return "user_pasted"
    url = str(source.get("url") or "").lower()
    label = str(source.get("source_label") or source.get("title") or "").lower()
    official_hosts = ("openai.com", "anthropic.com", "google.com", "microsoft.com", "meta.com", "nvidia.com")
    media_hosts = ("techcrunch.com", "theverge.com", "wired.com", "36kr.com", "huxiu.com", "jiqizhixin.com")
    if any(host in url for host in official_hosts) or "official" in label or "docs" in url:
        return "official_doc"
    if any(word in label for word in ["announcement", "release", "发布", "公告"]) and any(host in url for host in official_hosts):
        return "company_announcement"
    if any(host in url for host in media_hosts) or any(word in label for word in ["report", "报道", "新闻"]):
        return "media_report"
    if any(host in url for host in ["github.com", "medium.com", "substack.com", "zhihu.com", "reddit.com"]):
        return "blog_or_community"
    return default_type or "fetched_webpage"


def _normalize_claim_list(claims: list[Any], source_lookup: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(claims, start=1):
        if not isinstance(item, dict):
            continue
        claim = _normalize_claim(item, source_lookup, fallback_index=index)
        if claim["claim_id"] in seen:
            continue
        seen.add(claim["claim_id"])
        normalized.append(claim)
    return normalized


def _normalize_claim(claim: dict[str, Any], source_lookup: dict[str, dict[str, Any]], *, fallback_index: int) -> dict[str, Any]:
    normalized = dict(claim)
    text = _compact_text(normalized.get("claim", ""))
    source_ref = str(normalized.get("source_ref") or f"claim_source:{fallback_index}")
    source = source_lookup.get(source_ref, {})
    normalized["claim"] = text
    normalized["source_ref"] = source_ref
    normalized.setdefault("source_label", source.get("source_label") or source.get("title") or source_ref)
    normalized["claim_id"] = str(normalized.get("claim_id") or _stable_id("claim", text, source_ref))
    source_type = str(normalized.get("source_type") or source.get("source_type") or _source_type_from_evidence(normalized.get("evidence_status", "")))
    normalized["source_type"] = source_type
    normalized.setdefault("source_id", source.get("source_id", ""))
    credibility = source_credibility(source_type)
    normalized.setdefault("credibility_level", source.get("credibility_level") or credibility["level"])
    normalized.setdefault("credibility_hint", source.get("credibility_hint") or credibility["hint"])
    normalized["review_status"] = _safe_review_status(str(normalized.get("review_status") or "pending"))
    normalized.setdefault("reviewer", "")
    normalized.setdefault("reviewed_at", "")
    normalized.setdefault("review_note", "")
    normalized.setdefault("removed_reason", "")
    normalized.setdefault("why_needs_verification", _verification_reason(normalized.get("evidence_status", ""), normalized.get("risk_tags", [])))
    return normalized


def _safe_review_status(value: str) -> str:
    return value if value in CLAIM_REVIEW_STATUSES else "pending"


def _source_type_from_evidence(evidence_status: str) -> str:
    if evidence_status == "source_fetched":
        return "fetched_webpage"
    if evidence_status == "fetch_failed":
        return "fetch_failed"
    return "user_pasted"


def _claim_needs_review(claim: dict[str, Any]) -> bool:
    if claim.get("review_status", "pending") not in {"pending", "disputed"}:
        return False
    return (
        claim.get("evidence_status") in {"supported_by_input", "needs_verification", "fetch_failed"}
        or set(claim.get("risk_tags", [])) & {"number", "date", "judgement"}
    )


def _count_by_key(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(key) or "unknown")
        counts[value] = counts.get(value, 0) + 1
    return counts


def _stable_id(prefix: str, *parts: Any) -> str:
    raw = "|".join(_compact_text(str(part)) for part in parts if part is not None)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _claims_from_failed_urls(text: str, failures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    claims = []
    for failure in failures:
        url = failure.get("url", "")
        if not url:
            continue
        surrounding = _sentence_containing(text, url) or f"用户提供的链接未能抓取：{url}"
        claims.append(
            {
                "claim": _shorten(surrounding, 260),
                "source_ref": failure.get("source_ref", "url:failed"),
                "source_label": url,
                "evidence_status": "fetch_failed",
                "risk_tags": ["fetch_failed"],
                "why_needs_verification": "The referenced URL could not be fetched, so the claim needs manual source review.",
            }
        )
    return claims


def _blocked_host(hostname: str) -> bool:
    host = hostname.strip().strip("[]").rstrip(".").lower()
    if host in {"localhost", "0.0.0.0"}:
        return True
    if host.endswith((".localhost", ".local", ".lan", ".internal")):
        return True
    if "." not in host and ":" not in host:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(
        [
            ip.is_private,
            ip.is_loopback,
            ip.is_link_local,
            ip.is_multicast,
            ip.is_reserved,
            ip.is_unspecified,
        ]
    )


def _risk_tags(sentence: str) -> list[str]:
    tags = []
    if NUMBER_RE.search(sentence):
        tags.append("number")
    if DATE_RE.search(sentence):
        tags.append("date")
    if MODEL_OR_COMPANY_RE.search(sentence):
        tags.append("company_or_model")
    if JUDGEMENT_RE.search(sentence):
        tags.append("judgement")
    if CONCLUSION_RE.search(sentence):
        tags.append("explicit_conclusion")
    return tags


def _verification_reason(evidence_status: str, tags: list[str]) -> str:
    if evidence_status == "source_fetched":
        if "judgement" in tags or "number" in tags:
            return "A source snippet was fetched, but numeric or judgement-heavy claims still need context review."
        return "A source snippet was fetched; keep the source attached for human review."
    if evidence_status == "fetch_failed":
        return "The URL source failed to fetch and needs manual checking."
    return "This claim is only supported by user-provided input, so confirm it before publishing."


def _dedupe_claims(claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for claim in claims:
        normalized = re.sub(r"\s+", "", str(claim.get("claim", "")).lower())
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(claim)
    return result


def _clean_url(url: str) -> str:
    return url.strip().rstrip(".,;，。；、)]）>】")


def _remove_urls(text: str) -> str:
    return URL_RE.sub(" ", text or "")


def _split_sentences(text: str) -> list[str]:
    chunks: list[str] = []
    for item in SENTENCE_SPLIT_RE.split(text or ""):
        item = _compact_text(item)
        if not item:
            continue
        if len(item) > 320:
            chunks.extend(_shorten(part, 320) for part in re.split(r"[,，]\s*", item) if len(part.strip()) >= 10)
        else:
            chunks.append(item)
    return chunks


def _sentence_containing(text: str, needle: str) -> str:
    for sentence in _split_sentences(text):
        if needle in sentence:
            return sentence
    return ""


def _extract_title(text: str) -> str:
    match = re.search(r"(?is)<title[^>]*>(.*?)</title>", text)
    if not match:
        return ""
    return _shorten(_compact_text(re.sub(r"(?is)<[^>]+>", " ", html.unescape(match.group(1)))), 180)


def _extract_meta_description(text: str) -> str:
    patterns = [
        r"(?is)<meta[^>]+(?:name|property)=[\"'](?:description|og:description)[\"'][^>]+content=[\"'](.*?)[\"'][^>]*>",
        r"(?is)<meta[^>]+content=[\"'](.*?)[\"'][^>]+(?:name|property)=[\"'](?:description|og:description)[\"'][^>]*>",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return _shorten(_compact_text(html.unescape(match.group(1))), 260)
    return ""


def _encoding_from_content_type(content_type: str) -> str:
    match = re.search(r"charset=([\w.-]+)", content_type or "", re.I)
    return match.group(1) if match else ""


def _compact_text(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(value or ""))).strip()


def _shorten(value: str, limit: int) -> str:
    text = _compact_text(value)
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "..."
