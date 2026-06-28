"""
RAG 检索服务
在任务包 1 的本地知识库底座上新增确定性规则打分检索，
输出结构化结果供后续写作链路消费。不接 embedding、不调模型。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from app.guga.knowledge_base import KnowledgeBase


class KnowledgeRetrievalError(Exception):
    """检索服务异常"""


@dataclass
class RetrievalHit:
    """单条结构化检索结果，面向后续写作链路。"""
    document_id: str
    document_title: str
    chunk_id: str
    chunk_text: str
    score: float
    matched_terms: list[str] = field(default_factory=list)
    reason: str = ""
    document_category: str = "未分类"
    document_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "document_title": self.document_title,
            "chunk_id": self.chunk_id,
            "chunk_text": self.chunk_text,
            "score": round(self.score, 4),
            "matched_terms": list(self.matched_terms),
            "reason": self.reason,
            "document_category": self.document_category,
            "document_tags": list(self.document_tags),
        }


class KnowledgeRetrieval:
    """
    本地规则打分检索服务。

    打分规则（确定性、可复现）：
      - 文本命中次数分：每个关键词在 chunk_text 中出现次数按 chunk 长度归一
        后乘 TEXT_HIT_WEIGHT * 100，避免长 chunk 不当得利。
      - 标题命中加权：关键词出现在 source_title 中加 TITLE_HIT_WEIGHT。
      - 多关键词覆盖度：命中的不同关键词数 / 总关键词数 * COVERAGE_WEIGHT。
    排序：score 降序，并列时按 chunk_index 升序保持稳定。
    """

    # 类默认权重（向后兼容；实例权重可通过 __init__ 或 apply_weight_overrides 覆盖）
    TEXT_HIT_WEIGHT = 2.0
    TITLE_HIT_WEIGHT = 3.0
    COVERAGE_WEIGHT = 4.0
    DEFAULT_LIMIT = 20
    MAX_LIMIT = 200

    _SPLIT_RE = re.compile(r"[\s,，;；。.!！?？:：、]+")

    def __init__(
        self,
        knowledge_base: KnowledgeBase,
        weight_overrides: dict[str, float] | None = None,
    ) -> None:
        self.kb = knowledge_base
        # 实例级权重，初始为类默认值
        self.text_hit_weight: float = self.TEXT_HIT_WEIGHT
        self.title_hit_weight: float = self.TITLE_HIT_WEIGHT
        self.coverage_weight: float = self.COVERAGE_WEIGHT
        if weight_overrides:
            self.apply_weight_overrides(weight_overrides)

    def apply_weight_overrides(self, overrides: dict[str, float] | None) -> None:
        """
        应用权重覆盖。支持以下键（均可选）：
          - text_hit_weight
          - title_hit_weight
          - coverage_weight

        传 None 或空字典则恢复为类默认值。
        """
        if not overrides:
            self.text_hit_weight = self.TEXT_HIT_WEIGHT
            self.title_hit_weight = self.TITLE_HIT_WEIGHT
            self.coverage_weight = self.COVERAGE_WEIGHT
            return
        if "text_hit_weight" in overrides:
            self.text_hit_weight = float(overrides["text_hit_weight"])
        if "title_hit_weight" in overrides:
            self.title_hit_weight = float(overrides["title_hit_weight"])
        if "coverage_weight" in overrides:
            self.coverage_weight = float(overrides["coverage_weight"])

    # --------------------------------------------------
    # 关键词解析
    # --------------------------------------------------
    @classmethod
    def parse_keywords(cls, query: str) -> list[str]:
        """把 query 拆成关键词列表，去空去重，保持顺序。"""
        query = (query or "").strip()
        if not query:
            return []
        parts = cls._SPLIT_RE.split(query)
        seen: set[str] = set()
        keywords: list[str] = []
        for p in parts:
            p = p.strip()
            if p and p.lower() not in seen:
                seen.add(p.lower())
                keywords.append(p)
        return keywords

    # --------------------------------------------------
    # 打分
    # --------------------------------------------------
    @staticmethod
    def _count_occurrences(haystack_lower: str, needle_lower: str) -> int:
        if not needle_lower:
            return 0
        return haystack_lower.count(needle_lower)

    def _score_chunk(
        self,
        chunk: dict[str, Any],
        keywords: list[str],
    ) -> tuple[float, list[str], str] | None:
        """返回 (score, matched_terms, reason)，无命中返回 None。"""
        text = chunk.get("text", "") or ""
        title = chunk.get("source_title", "") or ""
        text_lower = text.lower()
        title_lower = title.lower()
        char_count = max(len(text), 1)

        matched: list[str] = []
        text_score = 0.0
        title_score = 0.0

        for kw in keywords:
            kw_lower = kw.lower()
            text_hits = self._count_occurrences(text_lower, kw_lower)
            title_hits = self._count_occurrences(title_lower, kw_lower)
            if text_hits == 0 and title_hits == 0:
                continue
            matched.append(kw)
            text_score += (text_hits / char_count) * self.text_hit_weight * 100
            if title_hits > 0:
                title_score += self.title_hit_weight

        if not matched:
            return None

        coverage = (
            (len(matched) / len(keywords)) * self.coverage_weight
            if keywords
            else 0.0
        )
        score = text_score + title_score + coverage

        reasons = [
            f"命中关键词 {len(matched)}/{len(keywords)}：{', '.join(matched)}",
            f"文本命中分 {text_score:.2f}",
        ]
        if title_score > 0:
            reasons.append(f"标题命中加权 {title_score:.2f}")
        reasons.append(f"覆盖度分 {coverage:.2f}")
        reason = "；".join(reasons)

        return score, matched, reason

    # --------------------------------------------------
    # 检索
    # --------------------------------------------------
    def retrieve(
        self,
        query: str,
        limit: int = DEFAULT_LIMIT,
        document_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        执行 RAG 检索，返回结构化结果列表。

        参数：
          query: 检索语句，会被拆成多个关键词
          limit: 返回条数上限
          document_id: 可选，限定在单个文档内检索
        """
        keywords = self.parse_keywords(query)
        if not keywords:
            return []
        if limit <= 0:
            raise KnowledgeRetrievalError("limit must be positive")
        limit = min(limit, self.MAX_LIMIT)

        self.kb.ensure_dirs()

        if document_id:
            chunks_path = self.kb._chunks_path(document_id)
            if not chunks_path.exists():
                return []
            chunk_files = [chunks_path]
        else:
            chunk_files = sorted(self.kb.chunks_dir.glob("*.json"))

        scored: list[tuple[float, int, RetrievalHit]] = []
        for chunks_file in chunk_files:
            try:
                chunks = json.loads(chunks_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for chunk in chunks:
                result = self._score_chunk(chunk, keywords)
                if result is None:
                    continue
                score, matched, reason = result
                hit = RetrievalHit(
                    document_id=chunk.get("document_id", ""),
                    document_title=chunk.get("source_title", ""),
                    chunk_id=chunk.get("chunk_id", ""),
                    chunk_text=chunk.get("text", ""),
                    score=score,
                    matched_terms=matched,
                    reason=reason,
                    document_category=chunk.get("document_category", "未分类"),
                    document_tags=list(chunk.get("tags", []) or []),
                )
                chunk_index = int(chunk.get("chunk_index", 0))
                scored.append((score, chunk_index, hit))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [hit.to_dict() for _, _, hit in scored[:limit]]


# 默认单例，复用 knowledge_base 单例
def default_knowledge_retrieval() -> KnowledgeRetrieval:
    from app.guga.knowledge_base import knowledge_base

    return KnowledgeRetrieval(knowledge_base)


def knowledge_retrieval_for(workspace_id: str | None) -> KnowledgeRetrieval:
    """返回指定 workspace 的检索实例；workspace_id 为空时返回默认单例。"""
    from app.guga.knowledge_base import knowledge_base, knowledge_base_for

    if not workspace_id:
        return knowledge_retrieval
    return KnowledgeRetrieval(knowledge_base_for(workspace_id))


knowledge_retrieval = default_knowledge_retrieval()
