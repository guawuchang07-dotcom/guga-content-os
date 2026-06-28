"""
任务包 15：结构化知识层（实体 / 关系）测试

验证：
1. StructuredKnowledgeManager 实体 CRUD（创建 / 查询 / 更新 / 删除）
2. StructuredKnowledgeManager 关系 CRUD（创建 / 查询 / 删除）
3. 实体类型校验、关系自环校验、关系引用实体存在性校验
4. 删除实体时级联删除关联关系
5. /entities 与 /relationships API 端点
"""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.structured_knowledge import (
    ENTITY_TYPES,
    RELATION_TYPES,
    StructuredKnowledgeError,
    StructuredKnowledgeManager,
    structured_knowledge_for,
)


# ========== fixtures ==========

@pytest.fixture()
def sk_manager(tmp_path: Path) -> StructuredKnowledgeManager:
    """使用临时目录构建一个独立的知识库 + 结构化知识管理器。"""
    kb = KnowledgeBase(base_dir=tmp_path)
    return StructuredKnowledgeManager(kb)


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """构建一个使用临时知识库目录的 TestClient。"""
    monkeypatch.setenv("GUGA_KB_DIR", str(tmp_path / "kb"))
    # 清除结构化知识缓存，确保使用新的临时目录
    import app.guga.structured_knowledge as sk_mod
    sk_mod._structured_cache.clear()

    from app.main import app
    return TestClient(app)


@pytest.fixture()
def ws() -> str:
    """每个 API 测试使用唯一的 workspace_id，避免 structured_knowledge_for 缓存污染。"""
    return f"ws-{uuid.uuid4().hex[:8]}"


# ========== 实体 CRUD 测试 ==========

class TestEntityCRUD:
    """实体增删改查测试。"""

    def test_create_entity_success(self, sk_manager: StructuredKnowledgeManager):
        """创建实体成功，返回完整字段。"""
        entity = sk_manager.create_entity(
            name="华为",
            type="客户",
            attributes={"行业": "通信"},
            source_document_ids=["doc-1"],
        )
        assert entity["name"] == "华为"
        assert entity["type"] == "客户"
        assert entity["attributes"] == {"行业": "通信"}
        assert entity["source_document_ids"] == ["doc-1"]
        assert entity["entity_id"]
        assert entity["created_at"]
        assert entity["updated_at"]

    def test_create_entity_default_attributes(self, sk_manager: StructuredKnowledgeManager):
        """不传 attributes / source_document_ids 时使用默认空值。"""
        entity = sk_manager.create_entity(name="小米", type="竞品")
        assert entity["attributes"] == {}
        assert entity["source_document_ids"] == []

    def test_create_entity_empty_name_raises(self, sk_manager: StructuredKnowledgeManager):
        """空名称应抛出 StructuredKnowledgeError。"""
        with pytest.raises(StructuredKnowledgeError, match="名称"):
            sk_manager.create_entity(name="", type="客户")

    def test_create_entity_invalid_type_raises(self, sk_manager: StructuredKnowledgeManager):
        """非法类型应抛出 StructuredKnowledgeError。"""
        with pytest.raises(StructuredKnowledgeError, match="实体类型非法"):
            sk_manager.create_entity(name="测试", type="不存在的类型")

    def test_get_entity(self, sk_manager: StructuredKnowledgeManager):
        """get_entity 返回对应实体，不存在时返回 None。"""
        created = sk_manager.create_entity(name="阿里", type="客户")
        found = sk_manager.get_entity(created["entity_id"])
        assert found is not None
        assert found["name"] == "阿里"

        assert sk_manager.get_entity("nonexistent-id") is None

    def test_list_entities_all(self, sk_manager: StructuredKnowledgeManager):
        """list_entities 不带过滤返回全部实体。"""
        sk_manager.create_entity(name="A", type="客户")
        sk_manager.create_entity(name="B", type="产品")
        entities = sk_manager.list_entities()
        assert len(entities) == 2

    def test_list_entities_filter_by_type(self, sk_manager: StructuredKnowledgeManager):
        """list_entities 按 entity_type 过滤。"""
        sk_manager.create_entity(name="A", type="客户")
        sk_manager.create_entity(name="B", type="产品")
        sk_manager.create_entity(name="C", type="客户")
        customers = sk_manager.list_entities(entity_type="客户")
        assert len(customers) == 2
        assert all(e["type"] == "客户" for e in customers)

    def test_update_entity_success(self, sk_manager: StructuredKnowledgeManager):
        """更新实体名称和属性。"""
        created = sk_manager.create_entity(name="旧名称", type="客户")
        updated = sk_manager.update_entity(
            created["entity_id"],
            name="新名称",
            attributes={"key": "value"},
        )
        assert updated is not None
        assert updated["name"] == "新名称"
        assert updated["attributes"] == {"key": "value"}
        assert updated["type"] == "客户"  # 未更新保持原值

    def test_update_entity_invalid_type_raises(self, sk_manager: StructuredKnowledgeManager):
        """更新为非法类型应抛错。"""
        created = sk_manager.create_entity(name="测试", type="客户")
        with pytest.raises(StructuredKnowledgeError, match="实体类型非法"):
            sk_manager.update_entity(created["entity_id"], type="非法类型")

    def test_update_entity_empty_name_raises(self, sk_manager: StructuredKnowledgeManager):
        """更新为空名称应抛错。"""
        created = sk_manager.create_entity(name="测试", type="客户")
        with pytest.raises(StructuredKnowledgeError, match="名称"):
            sk_manager.update_entity(created["entity_id"], name="")

    def test_update_nonexistent_entity_returns_none(self, sk_manager: StructuredKnowledgeManager):
        """更新不存在的实体返回 None。"""
        result = sk_manager.update_entity("nonexistent", name="xxx")
        assert result is None

    def test_delete_entity_success(self, sk_manager: StructuredKnowledgeManager):
        """删除实体成功返回 True。"""
        created = sk_manager.create_entity(name="待删除", type="客户")
        assert sk_manager.delete_entity(created["entity_id"]) is True
        assert sk_manager.get_entity(created["entity_id"]) is None

    def test_delete_nonexistent_entity_returns_false(self, sk_manager: StructuredKnowledgeManager):
        """删除不存在的实体返回 False。"""
        assert sk_manager.delete_entity("nonexistent") is False

    def test_delete_entity_cascades_relationships(self, sk_manager: StructuredKnowledgeManager):
        """删除实体时级联删除涉及该实体的关系。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="竞品")
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e2["entity_id"],
            relation_type="竞争",
        )
        # 删除 e1 后，关系应被级联删除
        sk_manager.delete_entity(e1["entity_id"])
        rels = sk_manager.list_relationships()
        assert len(rels) == 0


# ========== 关系 CRUD 测试 ==========

class TestRelationshipCRUD:
    """关系增删查测试。"""

    def test_create_relationship_success(self, sk_manager: StructuredKnowledgeManager):
        """创建关系成功。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="产品")
        rel = sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e2["entity_id"],
            relation_type="属于",
            attributes={"权重": 0.9},
        )
        assert rel["relation_type"] == "属于"
        assert rel["source_entity_id"] == e1["entity_id"]
        assert rel["target_entity_id"] == e2["entity_id"]
        assert rel["attributes"] == {"权重": 0.9}
        assert rel["relationship_id"]
        assert rel["created_at"]

    def test_create_relationship_self_loop_raises(self, sk_manager: StructuredKnowledgeManager):
        """自环关系应抛错。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        with pytest.raises(StructuredKnowledgeError, match="自环"):
            sk_manager.create_relationship(
                source_entity_id=e1["entity_id"],
                target_entity_id=e1["entity_id"],
                relation_type="属于",
            )

    def test_create_relationship_invalid_type_raises(self, sk_manager: StructuredKnowledgeManager):
        """非法关系类型应抛错。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="产品")
        with pytest.raises(StructuredKnowledgeError, match="关系类型非法"):
            sk_manager.create_relationship(
                source_entity_id=e1["entity_id"],
                target_entity_id=e2["entity_id"],
                relation_type="非法关系",
            )

    def test_create_relationship_nonexistent_source_raises(
        self, sk_manager: StructuredKnowledgeManager
    ):
        """源实体不存在应抛错。"""
        e2 = sk_manager.create_entity(name="E2", type="产品")
        with pytest.raises(StructuredKnowledgeError, match="源实体"):
            sk_manager.create_relationship(
                source_entity_id="nonexistent",
                target_entity_id=e2["entity_id"],
                relation_type="属于",
            )

    def test_create_relationship_nonexistent_target_raises(
        self, sk_manager: StructuredKnowledgeManager
    ):
        """目标实体不存在应抛错。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        with pytest.raises(StructuredKnowledgeError, match="目标实体"):
            sk_manager.create_relationship(
                source_entity_id=e1["entity_id"],
                target_entity_id="nonexistent",
                relation_type="属于",
            )

    def test_list_relationships_all(self, sk_manager: StructuredKnowledgeManager):
        """list_relationships 不带过滤返回全部关系。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="竞品")
        e3 = sk_manager.create_entity(name="E3", type="产品")
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e2["entity_id"],
            relation_type="竞争",
        )
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e3["entity_id"],
            relation_type="属于",
        )
        rels = sk_manager.list_relationships()
        assert len(rels) == 2

    def test_list_relationships_filter_by_type(self, sk_manager: StructuredKnowledgeManager):
        """按 relation_type 过滤关系。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="竞品")
        e3 = sk_manager.create_entity(name="E3", type="产品")
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e2["entity_id"],
            relation_type="竞争",
        )
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e3["entity_id"],
            relation_type="属于",
        )
        compete = sk_manager.list_relationships(relation_type="竞争")
        assert len(compete) == 1
        assert compete[0]["relation_type"] == "竞争"

    def test_list_relationships_filter_by_entity_id(self, sk_manager: StructuredKnowledgeManager):
        """按 entity_id 过滤涉及该实体的关系。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="竞品")
        e3 = sk_manager.create_entity(name="E3", type="产品")
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e2["entity_id"],
            relation_type="竞争",
        )
        sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e3["entity_id"],
            relation_type="属于",
        )
        sk_manager.create_relationship(
            source_entity_id=e2["entity_id"],
            target_entity_id=e3["entity_id"],
            relation_type="竞争",
        )
        e1_rels = sk_manager.list_relationships(entity_id=e1["entity_id"])
        assert len(e1_rels) == 2  # e1 涉及 2 条关系

    def test_delete_relationship_success(self, sk_manager: StructuredKnowledgeManager):
        """删除关系成功返回 True。"""
        e1 = sk_manager.create_entity(name="E1", type="客户")
        e2 = sk_manager.create_entity(name="E2", type="竞品")
        rel = sk_manager.create_relationship(
            source_entity_id=e1["entity_id"],
            target_entity_id=e2["entity_id"],
            relation_type="竞争",
        )
        assert sk_manager.delete_relationship(rel["relationship_id"]) is True
        assert len(sk_manager.list_relationships()) == 0

    def test_delete_nonexistent_relationship_returns_false(
        self, sk_manager: StructuredKnowledgeManager
    ):
        """删除不存在的关系返回 False。"""
        assert sk_manager.delete_relationship("nonexistent") is False


# ========== 枚举值测试 ==========

class TestEnums:
    """验证实体/关系类型枚举集合。"""

    def test_entity_types_contains_expected(self):
        """ENTITY_TYPES 包含预期的 7 种类型。"""
        assert "客户" in ENTITY_TYPES
        assert "产品" in ENTITY_TYPES
        assert "竞品" in ENTITY_TYPES
        assert "行业" in ENTITY_TYPES
        assert "技术" in ENTITY_TYPES
        assert "组织" in ENTITY_TYPES
        assert "其他" in ENTITY_TYPES
        assert len(ENTITY_TYPES) == 7

    def test_relation_types_contains_expected(self):
        """RELATION_TYPES 包含预期的 6 种类型。"""
        assert "属于" in RELATION_TYPES
        assert "竞争" in RELATION_TYPES
        assert "合作" in RELATION_TYPES
        assert "包含" in RELATION_TYPES
        assert "依赖" in RELATION_TYPES
        assert "其他" in RELATION_TYPES
        assert len(RELATION_TYPES) == 6


# ========== 工厂函数测试 ==========

class TestStructuredKnowledgeFor:
    """structured_knowledge_for 工厂函数测试。"""

    def test_returns_manager(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        """工厂函数返回 StructuredKnowledgeManager 实例。"""
        monkeypatch.setenv("GUGA_KB_DIR", str(tmp_path / "kb"))
        import app.guga.structured_knowledge as sk_mod
        sk_mod._structured_cache.clear()
        manager = structured_knowledge_for(workspace_id=None)
        assert isinstance(manager, StructuredKnowledgeManager)

    def test_caches_by_workspace(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        """同一 workspace_id 第二次调用返回缓存实例。"""
        monkeypatch.setenv("GUGA_KB_DIR", str(tmp_path / "kb"))
        import app.guga.structured_knowledge as sk_mod
        sk_mod._structured_cache.clear()
        m1 = structured_knowledge_for(workspace_id="ws-1")
        m2 = structured_knowledge_for(workspace_id="ws-1")
        assert m1 is m2


# ========== API 端点测试 ==========

class TestEntityAPI:
    """实体 API 端点测试。"""

    def test_create_entity_api(self, client: TestClient, ws: str):
        """POST /entities 创建实体。"""
        resp = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "华为", "type": "客户", "attributes": {"行业": "通信"}},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "华为"
        assert data["type"] == "客户"
        assert data["entity_id"]

    def test_create_entity_invalid_type_api(self, client: TestClient, ws: str):
        """POST /entities 非法类型返回 400。"""
        resp = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "测试", "type": "非法类型"},
        )
        assert resp.status_code == 400

    def test_list_entities_api(self, client: TestClient, ws: str):
        """GET /entities 列出实体。"""
        client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "A", "type": "客户"},
        )
        client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "B", "type": "产品"},
        )
        resp = client.get(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_list_entities_filter_api(self, client: TestClient, ws: str):
        """GET /entities?entity_type=客户 按类型过滤。"""
        client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "A", "type": "客户"},
        )
        client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "B", "type": "产品"},
        )
        resp = client.get(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws, "entity_type": "客户"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["type"] == "客户"

    def test_update_entity_api(self, client: TestClient, ws: str):
        """PUT /entities/{id} 更新实体。"""
        create_resp = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "旧", "type": "客户"},
        )
        eid = create_resp.json()["entity_id"]
        resp = client.put(
            f"/api/v1/guga-knowledge/entities/{eid}",
            params={"workspace_id": ws},
            json={"name": "新"},
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "新"

    def test_update_nonexistent_entity_api(self, client: TestClient, ws: str):
        """PUT /entities/{id} 不存在返回 404。"""
        resp = client.put(
            "/api/v1/guga-knowledge/entities/nonexistent",
            params={"workspace_id": ws},
            json={"name": "新"},
        )
        assert resp.status_code == 404

    def test_delete_entity_api(self, client: TestClient, ws: str):
        """DELETE /entities/{id} 删除实体。"""
        create_resp = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "待删", "type": "客户"},
        )
        eid = create_resp.json()["entity_id"]
        resp = client.delete(
            f"/api/v1/guga-knowledge/entities/{eid}",
            params={"workspace_id": ws},
        )
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

    def test_delete_nonexistent_entity_api(self, client: TestClient, ws: str):
        """DELETE /entities/{id} 不存在返回 404。"""
        resp = client.delete(
            "/api/v1/guga-knowledge/entities/nonexistent",
            params={"workspace_id": ws},
        )
        assert resp.status_code == 404


class TestRelationshipAPI:
    """关系 API 端点测试。"""

    def _create_two_entities(self, client: TestClient, ws: str) -> tuple[str, str]:
        """辅助：创建两个实体并返回它们的 ID。"""
        e1 = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "E1", "type": "客户"},
        ).json()
        e2 = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "E2", "type": "竞品"},
        ).json()
        return e1["entity_id"], e2["entity_id"]

    def test_create_relationship_api(self, client: TestClient, ws: str):
        """POST /relationships 创建关系。"""
        e1_id, e2_id = self._create_two_entities(client, ws)
        resp = client.post(
            "/api/v1/guga-knowledge/relationships",
            params={"workspace_id": ws},
            json={
                "source_entity_id": e1_id,
                "target_entity_id": e2_id,
                "relation_type": "竞争",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["relation_type"] == "竞争"
        assert data["relationship_id"]

    def test_create_relationship_self_loop_api(self, client: TestClient, ws: str):
        """POST /relationships 自环返回 400。"""
        e1 = client.post(
            "/api/v1/guga-knowledge/entities",
            params={"workspace_id": ws},
            json={"name": "E1", "type": "客户"},
        ).json()
        resp = client.post(
            "/api/v1/guga-knowledge/relationships",
            params={"workspace_id": ws},
            json={
                "source_entity_id": e1["entity_id"],
                "target_entity_id": e1["entity_id"],
                "relation_type": "属于",
            },
        )
        assert resp.status_code == 400

    def test_list_relationships_api(self, client: TestClient, ws: str):
        """GET /relationships 列出关系。"""
        e1_id, e2_id = self._create_two_entities(client, ws)
        client.post(
            "/api/v1/guga-knowledge/relationships",
            params={"workspace_id": ws},
            json={
                "source_entity_id": e1_id,
                "target_entity_id": e2_id,
                "relation_type": "竞争",
            },
        )
        resp = client.get(
            "/api/v1/guga-knowledge/relationships",
            params={"workspace_id": ws},
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_delete_relationship_api(self, client: TestClient, ws: str):
        """DELETE /relationships/{id} 删除关系。"""
        e1_id, e2_id = self._create_two_entities(client, ws)
        create_resp = client.post(
            "/api/v1/guga-knowledge/relationships",
            params={"workspace_id": ws},
            json={
                "source_entity_id": e1_id,
                "target_entity_id": e2_id,
                "relation_type": "竞争",
            },
        )
        rid = create_resp.json()["relationship_id"]
        resp = client.delete(
            f"/api/v1/guga-knowledge/relationships/{rid}",
            params={"workspace_id": ws},
        )
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

    def test_delete_nonexistent_relationship_api(self, client: TestClient, ws: str):
        """DELETE /relationships/{id} 不存在返回 404。"""
        resp = client.delete(
            "/api/v1/guga-knowledge/relationships/nonexistent",
            params={"workspace_id": ws},
        )
        assert resp.status_code == 404
