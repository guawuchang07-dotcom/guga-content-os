"""
tests for 私有知识库 workspace 隔离
覆盖：不同 workspace_id 的文档互不可见、默认 workspace 与命名 workspace 隔离、
      export_workspace 只导出当前 workspace、knowledge_base_for 工厂函数。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.guga.knowledge_base import (
    KnowledgeBase,
    knowledge_base_for,
)


@pytest.fixture()
def base_dir(tmp_path: Path) -> Path:
    return tmp_path / "guga_knowledge"


@pytest.fixture()
def ws_a(base_dir: Path) -> KnowledgeBase:
    kb = KnowledgeBase(base_dir, workspace_id="ws-a")
    kb.ensure_dirs()
    return kb


@pytest.fixture()
def ws_b(base_dir: Path) -> KnowledgeBase:
    kb = KnowledgeBase(base_dir, workspace_id="ws-b")
    kb.ensure_dirs()
    return kb


@pytest.fixture()
def ws_default(base_dir: Path) -> KnowledgeBase:
    kb = KnowledgeBase(base_dir)
    kb.ensure_dirs()
    return kb


# --------------------------------------------------
# 存储路径隔离
# --------------------------------------------------

def test_workspace_uses_subdirectory(base_dir: Path) -> None:
    kb = KnowledgeBase(base_dir, workspace_id="ws-a")
    assert "workspaces" in kb.base_dir.parts
    assert "ws-a" in kb.base_dir.parts
    assert kb.base_dir == base_dir.resolve() / "workspaces" / "ws-a"


def test_default_workspace_uses_base_dir(base_dir: Path) -> None:
    kb = KnowledgeBase(base_dir)
    assert kb.workspace_id == ""
    assert kb.base_dir == base_dir.resolve()


# --------------------------------------------------
# 文档互不可见
# --------------------------------------------------

def test_documents_isolated_between_workspaces(ws_a: KnowledgeBase, ws_b: KnowledgeBase) -> None:
    ws_a.create_document(title="资料A", content="这是 workspace A 的独占内容")
    ws_b.create_document(title="资料B", content="这是 workspace B 的独占内容")

    a_docs = ws_a.list_documents()
    b_docs = ws_b.list_documents()

    assert {d["title"] for d in a_docs} == {"资料A"}
    assert {d["title"] for d in b_docs} == {"资料B"}


def test_search_does_not_leak_across_workspaces(ws_a: KnowledgeBase, ws_b: KnowledgeBase) -> None:
    ws_a.create_document(title="A文档", content="独占关键词 ALPHA")
    ws_b.create_document(title="B文档", content="独占关键词 BETA")

    a_hits = ws_a.search("ALPHA")
    b_hits = ws_b.search("ALPHA")
    assert len(a_hits) >= 1
    assert len(b_hits) == 0

    a_hits_beta = ws_a.search("BETA")
    b_hits_beta = ws_b.search("BETA")
    assert len(a_hits_beta) == 0
    assert len(b_hits_beta) >= 1


def test_get_document_isolated(ws_a: KnowledgeBase, ws_b: KnowledgeBase) -> None:
    doc_a = ws_a.create_document(title="仅A", content="内容仅存在于 A")
    # ws_b 不应能读到 ws_a 的文档
    assert ws_b.get_document(doc_a["document_id"]) is None


def test_delete_document_isolated(ws_a: KnowledgeBase, ws_b: KnowledgeBase) -> None:
    doc_a = ws_a.create_document(title="仅A", content="内容仅存在于 A")
    # ws_b 删除 ws_a 的文档应失败（返回 False），且不影响 ws_a
    assert ws_b.delete_document(doc_a["document_id"]) is False
    assert ws_a.get_document(doc_a["document_id"]) is not None


def test_default_workspace_isolated_from_named(ws_default: KnowledgeBase, ws_a: KnowledgeBase) -> None:
    ws_default.create_document(title="默认资料", content="默认空间内容")
    ws_a.create_document(title="A资料", content="A空间内容")

    default_titles = {d["title"] for d in ws_default.list_documents()}
    a_titles = {d["title"] for d in ws_a.list_documents()}

    assert default_titles == {"默认资料"}
    assert a_titles == {"A资料"}


# --------------------------------------------------
# export_workspace
# --------------------------------------------------

def test_export_only_contains_current_workspace(ws_a: KnowledgeBase, ws_b: KnowledgeBase) -> None:
    ws_a.create_document(title="A文档", content="内容A")
    ws_b.create_document(title="B文档", content="内容B")

    export_a = ws_a.export_workspace()
    export_b = ws_b.export_workspace()

    assert export_a["workspace_id"] == "ws-a"
    assert {d["title"] for d in export_a["documents"]} == {"A文档"}
    assert export_b["workspace_id"] == "ws-b"
    assert {d["title"] for d in export_b["documents"]} == {"B文档"}


def test_export_includes_chunks(ws_a: KnowledgeBase) -> None:
    doc = ws_a.create_document(title="带切片", content="段落一\n段落二\n段落三")
    export = ws_a.export_workspace()
    assert doc["document_id"] in export["chunks"]
    assert len(export["chunks"][doc["document_id"]]) == doc["chunk_count"]


def test_export_empty_workspace(ws_a: KnowledgeBase) -> None:
    export = ws_a.export_workspace()
    assert export["workspace_id"] == "ws-a"
    assert export["documents"] == []
    assert export["chunks"] == {}


# --------------------------------------------------
# knowledge_base_for 工厂函数
# --------------------------------------------------

def test_knowledge_base_for_empty_returns_default(base_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 通过 monkeypatch 让 default_knowledge_base 使用临时目录
    from app.guga import knowledge_base as kb_module

    monkeypatch.setattr(
        kb_module, "knowledge_base", KnowledgeBase(base_dir)
    )
    kb_default = knowledge_base_for("")
    assert kb_default.workspace_id == ""
    assert kb_default.base_dir == base_dir.resolve()


def test_knowledge_base_for_named_returns_isolated(base_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings
    from app.guga import knowledge_base as kb_module

    # 让 settings.guga_artifact_root 指向临时目录下的子路径
    monkeypatch.setattr(settings, "guga_artifact_root", str(base_dir / "artifacts"))
    monkeypatch.setattr(kb_module, "knowledge_base", KnowledgeBase(base_dir))

    kb_named = knowledge_base_for("ws-x")
    assert kb_named.workspace_id == "ws-x"
    assert "workspaces" in kb_named.base_dir.parts
    assert "ws-x" in kb_named.base_dir.parts
