"""
tests for RAG 检索服务
覆盖：单关键词命中、多关键词排序、limit 生效、document_id 过滤、无命中、API 层。
"""
from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_retrieval import (
    KnowledgeRetrieval,
    KnowledgeRetrievalError,
)


@pytest.fixture()
def kb(tmp_path: Path) -> KnowledgeBase:
    base = tmp_path / "guga_knowledge"
    instance = KnowledgeBase(base)
    instance.ensure_dirs()
    return instance


@pytest.fixture()
def retrieval(kb: KnowledgeBase) -> KnowledgeRetrieval:
    return KnowledgeRetrieval(kb)


# ========== 关键词解析 ==========

def test_parse_keywords_single(retrieval: KnowledgeRetrieval) -> None:
    assert retrieval.parse_keywords("数字人") == ["数字人"]


def test_parse_keywords_multiple(retrieval: KnowledgeRetrieval) -> None:
    kws = retrieval.parse_keywords("数字人 客服 多平台")
    assert kws == ["数字人", "客服", "多平台"]


def test_parse_keywords_dedup(retrieval: KnowledgeRetrieval) -> None:
    kws = retrieval.parse_keywords("数字人 数字人 客服")
    assert kws == ["数字人", "客服"]


def test_parse_keywords_empty(retrieval: KnowledgeRetrieval) -> None:
    assert retrieval.parse_keywords("") == []
    assert retrieval.parse_keywords("   ") == []


# ========== 单关键词命中 ==========

def test_single_keyword_hit(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="客服话术",
        content="你好，欢迎咨询数字人产品。\n请问需要什么帮助？\n我们的数字人支持多平台。",
        tags=["客服"],
    )
    results = retrieval.retrieve("数字人")
    assert len(results) >= 1
    for r in results:
        assert r["document_id"]
        assert r["document_title"] == "客服话术"
        assert r["chunk_id"]
        assert r["chunk_text"]
        assert r["score"] > 0
        assert "数字人" in r["matched_terms"]
        assert r["reason"]


# ========== 多关键词排序 ==========

def test_multi_keyword_ranking(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    # 文档 A：同时命中两个关键词
    kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待，支持多平台部署，降低人工成本。",
        tags=["客服", "数字人"],
    )
    # 文档 B：只命中一个关键词
    kb.create_document(
        title="产品介绍",
        content="我们的产品功能丰富，支持多平台发布，适合各类商家。",
        tags=["产品"],
    )
    results = retrieval.retrieve("数字人 客服")
    assert len(results) >= 1
    # 命中两个关键词的结果应排在前面
    top = results[0]
    assert "数字人" in top["matched_terms"]
    assert "客服" in top["matched_terms"]
    # 验证分数降序
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)


def test_title_hit_boosts_score(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    # 标题命中应比仅正文命中得分更高
    kb.create_document(
        title="数字人专题",
        content="这是一段普通正文内容，提到数字人一次。",
        tags=["数字人"],
    )
    kb.create_document(
        title="普通文档",
        content="这是另一段正文，也提到数字人一次，但没有标题命中。",
        tags=["普通"],
    )
    results = retrieval.retrieve("数字人")
    assert len(results) >= 2
    # 标题命中的文档应排第一
    assert results[0]["document_title"] == "数字人专题"


# ========== limit 生效 ==========

def test_limit_caps_results(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    for i in range(5):
        kb.create_document(
            title=f"文档{i}",
            content=f"数字人产品介绍第{i}份，内容各不相同。",
        )
    results = retrieval.retrieve("数字人", limit=3)
    assert len(results) <= 3


def test_limit_zero_raises(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(title="x", content="数字人内容")
    with pytest.raises(KnowledgeRetrievalError):
        retrieval.retrieve("数字人", limit=0)


# ========== document_id 过滤 ==========

def test_document_id_filter(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    doc_a = kb.create_document(
        title="文档A",
        content="数字人客服方案，支持多平台。",
    )
    kb.create_document(
        title="文档B",
        content="数字人营销方案，支持多渠道。",
    )
    results = retrieval.retrieve("数字人", document_id=doc_a["document_id"])
    assert len(results) >= 1
    assert all(r["document_id"] == doc_a["document_id"] for r in results)


def test_document_id_filter_missing_doc(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(title="x", content="数字人内容")
    results = retrieval.retrieve("数字人", document_id="nonexistent-id")
    assert results == []


# ========== 无命中返回空列表 ==========

def test_no_match_returns_empty(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(title="水果", content="苹果香蕉橙子葡萄")
    assert retrieval.retrieve("数字人") == []


def test_empty_query_returns_empty(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(title="x", content="数字人内容")
    assert retrieval.retrieve("") == []
    assert retrieval.retrieve("   ") == []


# ========== 排序稳定性 ==========

def test_ranking_is_deterministic(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="稳定测试",
        content="数字人数字人数字人客服客服多平台。",
    )
    r1 = retrieval.retrieve("数字人 客服 多平台")
    r2 = retrieval.retrieve("数字人 客服 多平台")
    assert [r["score"] for r in r1] == [r["score"] for r in r2]
    assert [r["chunk_id"] for r in r1] == [r["chunk_id"] for r in r2]


# ========== API 层 ==========

@pytest.fixture()
def client(kb: KnowledgeBase, retrieval: KnowledgeRetrieval, monkeypatch) -> TestClient:
    """用临时知识库替换单例，避免污染真实存储。"""
    from app.api.v1 import guga_knowledge as route_module
    monkeypatch.setattr(route_module, "knowledge_base", kb)
    monkeypatch.setattr(route_module, "knowledge_retrieval", retrieval)
    from app.main import app
    return TestClient(app)


def test_api_retrieve_endpoint(client: TestClient, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="客服话术",
        content="你好，欢迎咨询数字人产品。我们的数字人支持多平台。",
        tags=["客服"],
    )
    resp = client.get(
        "/api/v1/guga-knowledge/retrieve",
        params={"q": "数字人", "limit": 10},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["query"] == "数字人"
    assert body["total"] >= 1
    assert len(body["results"]) == body["total"]
    item = body["results"][0]
    assert item["document_id"]
    assert item["document_title"] == "客服话术"
    assert item["chunk_id"]
    assert item["chunk_text"]
    assert item["score"] > 0
    assert "数字人" in item["matched_terms"]
    assert item["reason"]


def test_api_retrieve_no_match(client: TestClient, kb: KnowledgeBase) -> None:
    kb.create_document(title="水果", content="苹果香蕉橙子")
    resp = client.get(
        "/api/v1/guga-knowledge/retrieve",
        params={"q": "数字人"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 0
    assert body["results"] == []


def test_api_retrieve_with_document_id(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="文档A", content="数字人客服方案")
    kb.create_document(title="文档B", content="数字人营销方案")
    resp = client.get(
        "/api/v1/guga-knowledge/retrieve",
        params={"q": "数字人", "document_id": doc["document_id"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    assert all(r["document_id"] == doc["document_id"] for r in body["results"])
