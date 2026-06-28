"""
tests for 知识库管理 CRUD（任务包 9）
覆盖：文档详情、删除、更新元信息、重新分类、旧数据兼容、检索联动。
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


# ========== 1. GET document detail 成功 ==========

def test_api_get_document_detail_success(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服方案",
        content="数字人客服可以全天候接待，支持多平台部署，降低人工成本。",
        tags=["数字人"],
    )
    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["document_id"] == doc["document_id"]
    assert body["title"] == "数字人客服方案"
    assert body["category"]
    assert isinstance(body["tags"], list)
    assert body["content"] == "数字人客服可以全天候接待，支持多平台部署，降低人工成本。"
    assert body["chunk_count"] >= 1
    assert isinstance(body["chunks"], list)
    chunk = body["chunks"][0]
    assert chunk["chunk_id"]
    assert "chunk_text" in chunk
    assert "chunk_index" in chunk
    assert "document_category" in chunk
    assert "document_tags" in chunk


# ========== 2. GET 不存在文档返回 404 ==========

def test_api_get_document_detail_not_found(client: TestClient) -> None:
    resp = client.get("/api/v1/guga-knowledge/documents/nonexistent_doc_id")
    assert resp.status_code == 404


# ========== 3. DELETE document 成功 ==========

def test_api_delete_document_success(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="待删除", content="这段内容会被删除。")
    resp = client.delete(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True
    # 底层文件已删除
    assert kb.get_document(doc["document_id"]) is None


# ========== 4. DELETE 后 list 不包含该文档 ==========

def test_api_delete_then_list_excludes(client: TestClient, kb: KnowledgeBase) -> None:
    doc_a = kb.create_document(title="保留文档", content="保留内容数字人。")
    doc_b = kb.create_document(title="删除文档", content="删除内容数字人。")
    client.delete(f"/api/v1/guga-knowledge/documents/{doc_b['document_id']}")
    resp = client.get("/api/v1/guga-knowledge/documents")
    assert resp.status_code == 200
    ids = {d["document_id"] for d in resp.json()}
    assert doc_a["document_id"] in ids
    assert doc_b["document_id"] not in ids


# ========== 5. DELETE 后 retrieve/search 不包含该文档 ==========

def test_api_delete_then_retrieve_excludes(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服",
        content="数字人客服可以全天候接待，支持多平台部署。",
    )
    # 删除前能检索到
    before = client.get("/api/v1/guga-knowledge/retrieve", params={"q": "数字人"})
    assert before.json()["total"] >= 1
    client.delete(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    after = client.get("/api/v1/guga-knowledge/retrieve", params={"q": "数字人"})
    assert after.status_code == 200
    ids = {r["document_id"] for r in after.json()["results"]}
    assert doc["document_id"] not in ids


def test_api_delete_then_search_excludes(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="数字人方案", content="数字人产品介绍内容。")
    client.delete(f"/api/v1/guga-knowledge/documents/{doc['document_id']}")
    resp = client.get("/api/v1/guga-knowledge/search", params={"q": "数字人"})
    ids = {h["document_id"] for h in resp.json()}
    assert doc["document_id"] not in ids


# ========== 6. DELETE 不存在文档返回 404 ==========

def test_api_delete_not_found(client: TestClient) -> None:
    resp = client.delete("/api/v1/guga-knowledge/documents/nonexistent_doc_id")
    assert resp.status_code == 404


# ========== 7. PATCH title/category/tags 成功 ==========

def test_api_patch_title_category_tags(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="原标题", content="数字人产品介绍。", tags=["旧标签"])
    resp = client.patch(
        f"/api/v1/guga-knowledge/documents/{doc['document_id']}",
        json={"title": "新标题", "category": "销售话术", "tags": ["新标签A", "新标签B"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "新标题"
    assert body["category"] == "销售话术"
    assert body["tags"] == ["新标签A", "新标签B"]


# ========== 8. PATCH 后 chunk 的 document_category/document_tags 同步更新 ==========

def test_api_patch_syncs_chunks(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="产品说明",
        content="产品功能介绍，参数丰富。",
        tags=["旧标签"],
    )
    updated = kb.update_document(
        doc["document_id"],
        category="销售话术",
        tags=["新标签A", "新标签B"],
    )
    assert updated is not None
    chunks = kb.get_chunks(doc["document_id"])
    assert chunks
    for chunk in chunks:
        assert chunk["document_category"] == "销售话术"
        assert chunk["tags"] == ["新标签A", "新标签B"]


def test_api_patch_syncs_chunk_title(kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="原标题", content="内容数字人。")
    kb.update_document(doc["document_id"], title="新标题")
    chunks = kb.get_chunks(doc["document_id"])
    assert chunks
    assert all(c["source_title"] == "新标题" for c in chunks)


def test_retrieve_reflects_patched_category(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人方案",
        content="数字人产品功能介绍，支持多平台。",
    )
    original_category = kb.get_document(doc["document_id"])["category"]
    client.patch(
        f"/api/v1/guga-knowledge/documents/{doc['document_id']}",
        json={"category": "手动分类X"},
    )
    resp = client.get("/api/v1/guga-knowledge/retrieve", params={"q": "数字人"})
    hits = [r for r in resp.json()["results"] if r["document_id"] == doc["document_id"]]
    assert hits
    assert hits[0]["document_category"] == "手动分类X"
    assert hits[0]["document_category"] != original_category


# ========== 9. PATCH title 为空返回错误 ==========

def test_api_patch_empty_title_returns_error(client: TestClient, kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="标题", content="内容数字人。")
    resp = client.patch(
        f"/api/v1/guga-knowledge/documents/{doc['document_id']}",
        json={"title": "   "},
    )
    assert resp.status_code in (400, 422)


def test_update_document_empty_title_raises(kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="标题", content="内容。")
    with pytest.raises(KnowledgeBaseError):
        kb.update_document(doc["document_id"], title="")


# ========== 10. PATCH 不存在文档返回 404 ==========

def test_api_patch_not_found(client: TestClient) -> None:
    resp = client.patch(
        "/api/v1/guga-knowledge/documents/nonexistent_doc_id",
        json={"title": "新标题"},
    )
    assert resp.status_code == 404


# ========== 11. reclassify 成功 ==========

def test_api_reclassify_success(client: TestClient, kb: KnowledgeBase) -> None:
    # 先手动指定一个错误分类
    doc = kb.create_document(
        title="数字人客服产品介绍",
        content="我们的数字人产品支持多平台部署，降低人工成本，提升客服效率。",
        category="手动错误分类",
        tags=["旧标签"],
    )
    resp = client.post(f"/api/v1/guga-knowledge/documents/{doc['document_id']}/reclassify")
    assert resp.status_code == 200
    body = resp.json()
    assert body["document_id"] == doc["document_id"]
    # 重新分类后应覆盖手动分类
    assert body["category"] != "手动错误分类"
    assert isinstance(body["tags"], list)


# ========== 12. reclassify 后 chunks 同步更新 ==========

def test_reclassify_syncs_chunks(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服产品介绍",
        content="我们的数字人产品支持多平台部署，降低人工成本，提升客服效率。",
        category="手动错误分类",
        tags=["旧标签"],
    )
    updated = kb.reclassify_document(doc["document_id"])
    assert updated is not None
    chunks = kb.get_chunks(doc["document_id"])
    assert chunks
    for chunk in chunks:
        assert chunk["document_category"] == updated["category"]
        assert chunk["tags"] == updated["tags"]


# ========== 13. reclassify 不存在文档返回 404 ==========

def test_api_reclassify_not_found(client: TestClient) -> None:
    resp = client.post("/api/v1/guga-knowledge/documents/nonexistent_doc_id/reclassify")
    assert resp.status_code == 404


# ========== 14. 旧数据缺 category/tags/chunk metadata 时兼容 ==========

def test_old_data_detail_compatible(client: TestClient, kb: KnowledgeBase) -> None:
    # 模拟旧文档：缺 category/tags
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
    kb._doc_text_path(doc_id).write_text("旧文档正文内容", encoding="utf-8")
    # 旧 chunk 缺 document_category / tags
    old_chunks = [
        {
            "chunk_id": _uuid.uuid4().hex,
            "document_id": doc_id,
            "chunk_index": 0,
            "text": "旧文档正文内容",
            "char_count": 7,
            "source_title": "旧文档",
        }
    ]
    kb._chunks_path(doc_id).write_text(
        json.dumps(old_chunks, ensure_ascii=False), encoding="utf-8"
    )

    resp = client.get(f"/api/v1/guga-knowledge/documents/{doc_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["category"] == UNCATEGORIZED
    assert body["tags"] == []
    assert body["content"] == "旧文档正文内容"
    chunk = body["chunks"][0]
    assert chunk["document_category"] == UNCATEGORIZED
    assert chunk["document_tags"] == []


def test_old_data_list_compatible(kb: KnowledgeBase) -> None:
    doc_id = _uuid.uuid4().hex
    old_meta = {
        "document_id": doc_id,
        "title": "旧文档",
        "source_type": "manual",
        "created_at": "2025-01-01T00:00:00+00:00",
        "updated_at": "2025-01-01T00:00:00+00:00",
        "chunk_count": 0,
        "char_count": 0,
    }
    kb._doc_meta_path(doc_id).write_text(
        json.dumps(old_meta, ensure_ascii=False), encoding="utf-8"
    )
    docs = kb.list_documents()
    target = next(d for d in docs if d["document_id"] == doc_id)
    assert target["category"] == UNCATEGORIZED
    assert target["tags"] == []


# ========== 底层方法直接测试 ==========

def test_delete_document_returns_false_when_missing(kb: KnowledgeBase) -> None:
    assert kb.delete_document("nonexistent") is False


def test_update_document_returns_none_when_missing(kb: KnowledgeBase) -> None:
    assert kb.update_document("nonexistent", title="x") is None


def test_reclassify_document_returns_none_when_missing(kb: KnowledgeBase) -> None:
    assert kb.reclassify_document("nonexistent") is None


def test_delete_document_removes_all_files(kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="删除测试", content="内容数字人。")
    assert kb.delete_document(doc["document_id"]) is True
    assert not kb._doc_meta_path(doc["document_id"]).exists()
    assert not kb._doc_text_path(doc["document_id"]).exists()
    assert not kb._chunks_path(doc["document_id"]).exists()


def test_update_document_no_change_returns_doc(kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="标题", content="内容。", tags=["a"])
    # 传相同值不应报错
    updated = kb.update_document(doc["document_id"], title="标题", tags=["a"])
    assert updated is not None
    assert updated["title"] == "标题"


def test_reclassify_overwrites_manual_category(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="数字人客服产品介绍",
        content="我们的数字人产品支持多平台部署，降低人工成本，提升客服效率。",
        category="手动分类",
        tags=["手动标签"],
    )
    updated = kb.reclassify_document(doc["document_id"])
    assert updated is not None
    # 手动分类应被覆盖
    assert updated["category"] != "手动分类"
    assert updated["tags"] != ["手动标签"]
