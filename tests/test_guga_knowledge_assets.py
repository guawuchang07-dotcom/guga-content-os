"""
tests for 知识库资料资产化（任务包 12）
覆盖：详情资产字段、质量状态、分类/标签来源、chunk 资产、旧数据兼容、检索/推荐不损坏。
"""
from __future__ import annotations

import json
import uuid as _uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase, KnowledgeBaseError, UNCATEGORIZED
from app.guga.knowledge_retrieval import KnowledgeRetrieval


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


# ========== 1. detail 返回 content_length / chunk_count ==========

def test_detail_returns_content_length_and_chunk_count(client: TestClient, kb: KnowledgeBase) -> None:
    content = "数字人客服可以全天候接待客户，支持多平台部署，降低人工成本，提升转化率。"
    doc = kb.create_document(title="数字人客服方案", content=content)
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["content_length"] == len(content)
    assert body["chunk_count"] >= 1
    assert body["char_count"] == len(content)


# ========== 2. detail 返回 quality_status / quality_warnings ==========

def test_detail_returns_quality_fields(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本，提升转化率。",
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    assert "quality_status" in body
    assert "quality_warnings" in body
    assert body["quality_status"] in ("ok", "warning")
    assert isinstance(body["quality_warnings"], list)


# ========== 3. 内容过短时 warning ==========

def test_quality_warning_short_content(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="短", content="短内容")
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    assert body["quality_status"] == "warning"
    assert any("过短" in w for w in body["quality_warnings"])


# ========== 4. 未分类时 warning ==========

def test_quality_warning_uncategorized(client: TestClient, kb: KnowledgeBase) -> None:
    # 用不会命中任何分类关键词的内容
    doc = kb.create_document(
        title="杂项记录",
        content="这是一段足够长的杂项记录内容，不会命中任何分类规则关键词，用于测试未分类质量提醒。",
        category="未分类",
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    assert body["quality_status"] == "warning"
    assert any("未分类" in w for w in body["quality_warnings"])


# ========== 5. tags 为空时 warning ==========

def test_quality_warning_no_tags(client: TestClient, kb: KnowledgeBase) -> None:
    # 用不会命中任何标签关键词的内容，手动传空 tags
    doc = kb.create_document(
        title="行业资料报告",
        content="这是一段足够长的行业市场趋势报告内容，用于测试无标签时的质量提醒。",
        tags=[],
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    assert body["quality_status"] == "warning"
    assert any("标签" in w for w in body["quality_warnings"])


# ========== 6. 正常资料 quality_status=ok ==========

def test_quality_ok_normal_doc(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服产品介绍",
        content="数字人客服是一款面向企业的 AI 虚拟人产品，支持多平台部署，可全天候接待客户咨询，降低人工成本，提升转化率。",
        tags=["数字人", "客服"],
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    assert body["quality_status"] == "ok"
    assert body["quality_warnings"] == []


# ========== 7. PATCH 后 category_source/tags_source=manual ==========

def test_patch_marks_manual_source(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本。",
    )
    # 初始应为 auto
    assert doc.get("category_source") == "auto"
    assert doc.get("tags_source") == "auto"
    resp = client.patch(
        f"/api/v1/guga-knowledge/documents/{doc['document_id']}",
        json={"category": "产品资料", "tags": ["数字人", "客服"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["category_source"] == "manual"
    assert body["tags_source"] == "manual"


# ========== 8. reclassify 后 category_source/tags_source=auto ==========

def test_reclassify_marks_auto_source(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本。",
    )
    # 先手动改成 manual
    client.patch(
        f"/api/v1/guga-knowledge/documents/{doc['document_id']}",
        json={"category": "销售话术", "tags": ["转化"]},
    )
    # reclassify 应回到 auto
    resp = client.post(f"/api/v1/guga-knowledge/documents/{doc['document_id']}/reclassify")
    assert resp.status_code == 200
    body = resp.json()
    assert body["category_source"] == "auto"
    assert body["tags_source"] == "auto"


# ========== 9. chunks 返回 chunk_length ==========

def test_chunks_return_chunk_length(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本，提升转化率。",
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    for chunk in body["chunks"]:
        assert "chunk_length" in chunk
        assert chunk["chunk_length"] == len(chunk["chunk_text"])
        assert "usage_count" in chunk


# ========== 10. 旧数据缺新增字段时兼容 ==========

def test_old_data_compatibility(client: TestClient, kb: KnowledgeBase) -> None:
    # 手动构造一个缺少新字段的旧文档
    document_id = _uuid.uuid4().hex
    old_doc = {
        "document_id": document_id,
        "title": "旧文档",
        "source_type": "manual",
        "category": "产品资料",
        "tags": ["数字人"],
        "created_at": "2024-01-01T00:00:00+00:00",
        "chunk_count": 1,
        "char_count": 50,
    }
    kb._doc_meta_path(document_id).write_text(
        json.dumps(old_doc, ensure_ascii=False), encoding="utf-8"
    )
    kb._doc_text_path(document_id).write_text("数字人客服产品介绍，支持多平台部署，降低成本。", encoding="utf-8")
    old_chunk = [{
        "chunk_id": _uuid.uuid4().hex,
        "document_id": document_id,
        "chunk_index": 0,
        "text": "数字人客服产品介绍，支持多平台部署，降低成本。",
        "char_count": 24,
        "tags": ["数字人"],
        "source_title": "旧文档",
        "document_category": "产品资料",
    }]
    kb._chunks_path(document_id).write_text(
        json.dumps(old_chunk, ensure_ascii=False), encoding="utf-8"
    )
    # 详情不应报错
    resp = client.get(f"/api/v1/guga-knowledge/documents/{document_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["category_source"] == "auto"
    assert body["tags_source"] == "auto"
    assert body["quality_status"] in ("ok", "warning")
    assert body["content_length"] > 0
    assert body["chunks"][0]["usage_count"] == 0


# ========== 11. retrieve 不因资产字段变化损坏 ==========

def test_retrieve_still_works(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本，提升转化率。",
    )
    resp = client.get("/api/v1/guga-knowledge/retrieve", params={"q": "数字人 客服"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    for r in body["results"]:
        assert r["document_id"]
        assert r["chunk_id"]
        assert "score" in r


# ========== 12. selected_knowledge_hits 不因资产字段变化损坏 ==========

def test_recommend_still_works(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本，提升转化率。",
    )
    resp = client.get("/api/v1/guga-knowledge/recommend", params={"q": "数字人客服"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    for r in body["results"]:
        assert r["source_type"] == "private_knowledge"
        assert r["document_id"]


# ========== 13. 列表返回资产摘要字段 ==========

def test_list_returns_asset_summary(client: TestClient, kb: KnowledgeBase) -> None:
    kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待客户，支持多平台部署，降低人工成本，提升转化率。",
    )
    resp = client.get("/api/v1/guga-knowledge/documents")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    for item in items:
        assert "content_length" in item
        assert "quality_status" in item
        assert "quality_warnings" in item
        assert "category_source" in item
        assert "tags_source" in item


# ========== 14. 分类原因返回 ==========

def test_detail_returns_category_reason(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服产品介绍",
        content="数字人客服是一款面向企业的 AI 虚拟人产品，支持多平台部署。",
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    body = resp.json()
    assert body["category_reason"]
    assert isinstance(body["category_reason"], str)
    assert body["tag_reason"]
    assert isinstance(body["tag_reason"], str)
