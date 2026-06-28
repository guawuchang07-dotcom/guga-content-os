"""
任务包 14：五层知识系统架构测试

验证：
1. get_layers() 返回 5 层且字段完整
2. get_layer() 按 layer_id 查询
3. /layers API 端点返回正确结构
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_layers import (
    KNOWLEDGE_SYSTEM_LAYERS,
    get_layer,
    get_layers,
)
from app.guga.knowledge_retrieval import KnowledgeRetrieval

EXPECTED_LAYER_IDS = [
    "raw_materials",
    "structured_knowledge",
    "ai_retrieval",
    "employee_usage_records",
    "agent_optimization",
]

REQUIRED_FIELDS = {
    "layer_id",
    "name",
    "name_en",
    "order",
    "description",
    "current_status",
    "user_facing_summary",
    "fields_belonging",
}

VALID_STATUSES = {"implemented", "partial", "planned"}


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

EXPECTED_LAYER_IDS = [
    "raw_materials",
    "structured_knowledge",
    "ai_retrieval",
    "employee_usage_records",
    "agent_optimization",
]

REQUIRED_FIELDS = {
    "layer_id",
    "name",
    "name_en",
    "order",
    "description",
    "current_status",
    "user_facing_summary",
    "fields_belonging",
}

VALID_STATUSES = {"implemented", "partial", "planned"}


def test_get_layers_returns_five_layers():
    """get_layers() 应返回恰好 5 层。"""
    layers = get_layers()
    assert len(layers) == 5, f"期望 5 层，实际 {len(layers)}"


def test_get_layers_has_expected_ids_in_order():
    """五层 layer_id 和顺序应符合设计。"""
    layers = get_layers()
    ids = [layer["layer_id"] for layer in layers]
    assert ids == EXPECTED_LAYER_IDS, f"层 ID 顺序不匹配：{ids}"


def test_each_layer_has_required_fields():
    """每层应包含所有必需字段。"""
    layers = get_layers()
    for layer in layers:
        missing = REQUIRED_FIELDS - set(layer.keys())
        assert not missing, f"层 {layer.get('layer_id')} 缺少字段：{missing}"


def test_each_layer_has_valid_status():
    """每层 current_status 应为合法值。"""
    layers = get_layers()
    for layer in layers:
        assert layer["current_status"] in VALID_STATUSES, (
            f"层 {layer['layer_id']} 状态非法：{layer['current_status']}"
        )


def test_layer_order_is_sequential():
    """层 order 应为 1..5 递增。"""
    layers = get_layers()
    orders = [layer["order"] for layer in layers]
    assert orders == [1, 2, 3, 4, 5], f"order 不是 1..5：{orders}"


def test_get_layer_returns_correct_layer():
    """get_layer() 应按 layer_id 返回对应层。"""
    layer = get_layer("ai_retrieval")
    assert layer is not None
    assert layer["layer_id"] == "ai_retrieval"
    assert layer["name"] == "AI 检索层"


def test_get_layer_returns_none_for_unknown_id():
    """get_layer() 对未知 layer_id 应返回 None。"""
    assert get_layer("nonexistent_layer") is None


def test_get_layers_returns_deep_copy():
    """get_layers() 应返回深拷贝，修改返回值不影响常量。"""
    layers = get_layers()
    layers[0]["layer_id"] = "tampered"
    # 原始常量不应被修改
    assert KNOWLEDGE_SYSTEM_LAYERS[0]["layer_id"] == "raw_materials"


def test_layers_api_endpoint(client):
    """/layers API 应返回 { layers: [...] } 结构。"""
    response = client.get("/api/v1/guga-knowledge/layers")
    assert response.status_code == 200
    data = response.json()
    assert "layers" in data
    assert len(data["layers"]) == 5
    ids = [layer["layer_id"] for layer in data["layers"]]
    assert ids == EXPECTED_LAYER_IDS
