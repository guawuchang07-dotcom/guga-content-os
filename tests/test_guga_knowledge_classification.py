"""
tests for 知识库自动分类与打标签（任务包：恒真私有知识库内容生产 Demo）
覆盖：
  1. 创建文档自动生成 category 和 tags
  2-8. 七个分类命中（产品/客户案例/销售话术/常见问题/竞品/行业/公司介绍）
  9. 未命中返回“未分类”
  10. 标签按关键词生成
  11. 旧数据缺少 category/tags 时兼容
  12. 文档列表 API 返回 category/tags
  13. retrieve/search 不被分类逻辑破坏
  14. research_bundle 的 knowledge_hits 仍可用
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase, UNCATEGORIZED
from app.guga.knowledge_retrieval import KnowledgeRetrieval
from app.guga.research_service import build_research_bundle


@pytest.fixture()
def kb(tmp_path: Path) -> KnowledgeBase:
    base = tmp_path / "guga_knowledge"
    instance = KnowledgeBase(base)
    instance.ensure_dirs()
    return instance


@pytest.fixture()
def retrieval(kb: KnowledgeBase) -> KnowledgeRetrieval:
    return KnowledgeRetrieval(kb)


@pytest.fixture()
def client(kb: KnowledgeBase, retrieval: KnowledgeRetrieval, monkeypatch) -> TestClient:
    from app.api.v1 import guga_knowledge as route_module
    monkeypatch.setattr(route_module, "knowledge_base", kb)
    monkeypatch.setattr(route_module, "knowledge_retrieval", retrieval)
    from app.main import app
    return TestClient(app)


# ========== 1. 创建文档自动生成 category 和 tags ==========

def test_create_document_auto_generates_category_and_tags(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服产品介绍",
        content="我们的数字人产品支持多平台部署，降低人工成本，提升客服效率。",
    )
    assert doc["category"]
    assert doc["category"] != UNCATEGORIZED
    assert isinstance(doc["tags"], list)
    # chunk 也应带 document_category
    chunks = kb.get_chunks(doc["document_id"])
    assert chunks
    assert chunks[0]["document_category"] == doc["category"]


# ========== 2-8. 分类命中 ==========

def test_category_product(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="产品说明",
        content="本产品功能丰富，参数如下：支持 24 小时运行。",
    )
    assert doc["category"] == "产品资料"


def test_category_customer_case(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="客户案例",
        content="某客户合作落地数字人客服，成功降低成本。",
    )
    assert doc["category"] == "客户案例"


def test_category_sales_script(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="销售话术",
        content="开场白：您好，逼单技巧和异议处理话术合集。",
    )
    assert doc["category"] == "销售话术"


def test_category_faq(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="常见问题",
        content="FAQ：数字人怎么用？如何处理常见疑问？",
    )
    assert doc["category"] == "常见问题"


def test_category_competitor(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="竞品分析",
        content="竞品对比：我们与竞争对手的优劣势和差异化。",
    )
    assert doc["category"] == "竞品资料"


def test_category_industry(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="行业报告",
        content="2026 年数字人行业市场规模和趋势研究白皮书。",
    )
    assert doc["category"] == "行业资料"


def test_category_company(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="公司介绍",
        content="关于我们：公司企业文化、团队使命与愿景。",
    )
    assert doc["category"] == "公司介绍"


# ========== 9. 未命中返回“未分类” ==========

def test_category_uncategorized_when_no_match(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="随笔",
        content="今天天气不错，出去散步了。",
    )
    assert doc["category"] == UNCATEGORIZED


# ========== 10. 标签按关键词生成 ==========

def test_tags_generated_by_keywords(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人直播方案",
        content="数字人主播支持多平台直播带货，提升转化率，降低成本。",
    )
    tags = set(doc["tags"])
    assert "数字人" in tags
    assert "直播" in tags
    assert "多平台" in tags
    assert "转化" in tags


def test_tags_empty_when_no_match(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="日记",
        content="今天吃了火锅，很开心。",
    )
    assert doc["tags"] == []


def test_user_tags_preserved_when_provided(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="产品说明",
        content="产品功能介绍",
        tags=["自定义标签"],
    )
    assert doc["tags"] == ["自定义标签"]


# ========== 11. 旧数据缺少 category/tags 时兼容 ==========

def test_old_data_without_category_tags_compatible(kb: KnowledgeBase) -> None:
    # 模拟旧文档：手动写一个没有 category/tags 字段的 meta json
    import uuid as _uuid
    doc_id = _uuid.uuid4().hex
    old_meta = {
        "document_id": doc_id,
        "title": "旧文档",
        "source_type": "manual",
        "created_at": "2025-01-01T00:00:00+00:00",
        "updated_at": "2025-01-01T00:00:00+00:00",
        "chunk_count": 1,
        "char_count": 10,
    }
    kb._doc_meta_path(doc_id).write_text(
        json.dumps(old_meta, ensure_ascii=False), encoding="utf-8"
    )
    # list_documents 应补默认值
    docs = kb.list_documents()
    target = next(d for d in docs if d["document_id"] == doc_id)
    assert target["category"] == UNCATEGORIZED
    assert target["tags"] == []
    # get_document 也应补默认值
    single = kb.get_document(doc_id)
    assert single is not None
    assert single["category"] == UNCATEGORIZED
    assert single["tags"] == []


# ========== 12. 文档列表 API 返回 category/tags ==========

def test_api_list_documents_returns_category_and_tags(client: TestClient, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="数字人客服产品",
        content="数字人产品功能介绍，支持多平台客服。",
    )
    resp = client.get("/api/v1/guga-knowledge/documents")
    assert resp.status_code == 200
    docs = resp.json()
    assert len(docs) >= 1
    doc = docs[-1]
    assert "category" in doc
    assert "tags" in doc
    assert isinstance(doc["tags"], list)
    assert doc["category"]  # 非空


def test_api_create_document_returns_category_and_tags(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/guga-knowledge/documents",
        json={
            "title": "数字人直播带货话术",
            "content": "直播带货开场白，数字人主播逼单技巧，提升转化。",
        },
    )
    assert resp.status_code == 201
    doc = resp.json()
    assert "category" in doc
    assert doc["category"] == "销售话术"
    assert "tags" in doc
    assert "数字人" in doc["tags"]
    assert "直播" in doc["tags"]


# ========== 13. retrieve/search 不被分类逻辑破坏 ==========

def test_retrieve_still_works_with_category(retrieval: KnowledgeRetrieval, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待，支持多平台部署，降低人工成本。",
    )
    results = retrieval.retrieve("数字人 客服")
    assert len(results) >= 1
    r = results[0]
    assert r["document_id"]
    assert r["chunk_text"]
    assert r["score"] > 0
    assert "数字人" in r["matched_terms"]
    # 新增字段
    assert "document_category" in r
    assert "document_tags" in r
    assert isinstance(r["document_tags"], list)


def test_search_still_works(kb: KnowledgeBase) -> None:
    kb.create_document(
        title="产品说明",
        content="数字人产品功能丰富，支持多平台。",
    )
    hits = kb.search("数字人")
    assert len(hits) >= 1
    assert all("数字人" in h["text"] for h in hits)
    # chunk 应带 document_category
    assert "document_category" in hits[0]


def test_api_retrieve_returns_category_tags(client: TestClient, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待，支持多平台部署。",
    )
    resp = client.get(
        "/api/v1/guga-knowledge/retrieve",
        params={"q": "数字人", "limit": 10},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    item = body["results"][0]
    assert "document_category" in item
    assert "document_tags" in item
    assert isinstance(item["document_tags"], list)


# ========== 14. research_bundle 的 knowledge_hits 仍可用 ==========

def test_research_bundle_knowledge_hits_with_category(kb: KnowledgeBase, retrieval: KnowledgeRetrieval) -> None:
    kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待，支持多平台部署，降低人工成本。",
    )
    bundle = build_research_bundle(
        "数字人客服",
        knowledge_retrieval=retrieval,
    )
    assert "knowledge_hits" in bundle
    assert len(bundle["knowledge_hits"]) >= 1
    hit = bundle["knowledge_hits"][0]
    assert hit["document_title"] == "数字人客服方案"
    assert hit["score"] > 0
    # 新增字段应存在
    assert "document_category" in hit
    assert "document_tags" in hit


def test_research_bundle_knowledge_hits_empty_when_no_match(kb: KnowledgeBase, retrieval: KnowledgeRetrieval) -> None:
    kb.create_document(
        title="水果百科",
        content="苹果香蕉橙子葡萄西瓜。",
    )
    bundle = build_research_bundle(
        "数字人客服",
        knowledge_retrieval=retrieval,
    )
    assert bundle["knowledge_hits"] == []
