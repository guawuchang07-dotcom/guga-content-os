"""
tests for 客户私有知识库底座
覆盖：创建文档、生成多个 chunk、列出文档、关键词搜索、空内容处理、目录安全。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.guga.knowledge_base import KnowledgeBase, KnowledgeBaseError


@pytest.fixture()
def kb(tmp_path: Path) -> KnowledgeBase:
    base = tmp_path / "guga_knowledge"
    instance = KnowledgeBase(base)
    instance.ensure_dirs()
    return instance


def test_create_document_generates_chunks(kb: KnowledgeBase) -> None:
    content = "\n".join(f"第{i}段内容，用于测试切片。" for i in range(10))
    doc = kb.create_document(
        title="测试资料",
        content=content,
        source_type="manual",
        tags=["数字人", "客服"],
    )

    assert doc["document_id"]
    assert doc["title"] == "测试资料"
    assert doc["source_type"] == "manual"
    assert doc["tags"] == ["数字人", "客服"]
    assert doc["chunk_count"] >= 1
    assert doc["char_count"] == len(content)

    chunks = kb.get_chunks(doc["document_id"])
    assert len(chunks) == doc["chunk_count"]
    for idx, chunk in enumerate(chunks):
        assert chunk["chunk_index"] == idx
        assert chunk["document_id"] == doc["document_id"]
        assert chunk["text"]
        assert chunk["char_count"] == len(chunk["text"])
        assert chunk["source_title"] == "测试资料"

    meta = kb.get_document(doc["document_id"])
    assert meta is not None
    assert meta["document_id"] == doc["document_id"]


def test_list_documents(kb: KnowledgeBase) -> None:
    kb.create_document(title="资料A", content="AAA 内容", tags=["a"])
    kb.create_document(title="资料B", content="BBB 内容", tags=["b"])
    docs = kb.list_documents()
    titles = {d["title"] for d in docs}
    assert {"资料A", "资料B"}.issubset(titles)


def test_keyword_search_hits_chunk(kb: KnowledgeBase) -> None:
    kb.create_document(
        title="客服话术",
        content="你好，欢迎咨询数字人产品。\n请问需要什么帮助？\n我们的数字人支持多平台。",
        tags=["客服"],
    )
    hits = kb.search("数字人")
    assert len(hits) >= 1
    assert all("数字人" in h["text"] for h in hits)


def test_keyword_search_case_insensitive(kb: KnowledgeBase) -> None:
    kb.create_document(title="en doc", content="Hello World, this is a Test.")
    hits = kb.search("test")
    assert len(hits) == 1
    assert "Test" in hits[0]["text"]


def test_keyword_search_empty_keyword(kb: KnowledgeBase) -> None:
    kb.create_document(title="x", content="some content")
    assert kb.search("") == []


def test_empty_content_rejected(kb: KnowledgeBase) -> None:
    with pytest.raises(KnowledgeBaseError):
        kb.create_document(title="空内容", content="")
    with pytest.raises(KnowledgeBaseError):
        kb.create_document(title="空白内容", content="   \n  ")


def test_empty_title_rejected(kb: KnowledgeBase) -> None:
    with pytest.raises(KnowledgeBaseError):
        kb.create_document(title="", content="有内容")


def test_short_content_produces_single_chunk(kb: KnowledgeBase) -> None:
    doc = kb.create_document(title="短", content="短句。")
    chunks = kb.get_chunks(doc["document_id"])
    assert len(chunks) == 1
    assert chunks[0]["text"] == "短句。"


def test_path_escape_rejected(kb: KnowledgeBase) -> None:
    with pytest.raises(KnowledgeBaseError):
        kb._safe_path("..", "evil.txt")


def test_files_stay_inside_base(kb: KnowledgeBase, tmp_path: Path) -> None:
    doc = kb.create_document(title="边界", content="内容边界检查")
    base = kb.base_dir
    for p in [
        kb._doc_meta_path(doc["document_id"]),
        kb._doc_text_path(doc["document_id"]),
        kb._chunks_path(doc["document_id"]),
    ]:
        assert base in p.resolve().parents or p.resolve() == base


def test_split_text_overlap(kb: KnowledgeBase) -> None:
    text = "A" * 1200
    chunks = kb.split_text(text, chunk_size=500, overlap=50)
    assert len(chunks) >= 3
    # 每片不超过 chunk_size
    assert all(len(c) <= 500 for c in chunks)


def test_split_text_empty(kb: KnowledgeBase) -> None:
    assert kb.split_text("") == []
    assert kb.split_text("   \n\n  ") == []


def test_get_document_missing_returns_none(kb: KnowledgeBase) -> None:
    assert kb.get_document("nonexistent") is None
    assert kb.get_chunks("nonexistent") == []
