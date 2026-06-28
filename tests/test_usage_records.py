"""
任务包 16：员工使用记录层（第四层）测试

验证：
1. UsageRecordsManager CRUD：创建、列表、更新、删除
2. 过滤：按员工/动作/文档过滤
3. 统计：总数、按动作分布、按员工分布、平均分
4. 校验：空员工 ID、非法动作、非法评分
5. /usage-records API 端点：列表、创建、查询、更新、删除、统计
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_retrieval import KnowledgeRetrieval
from app.guga.usage_records import (
    ACTION_TYPES,
    UsageRecordsError,
    UsageRecordsManager,
)


# --------------------------------------------------
# Fixtures
# --------------------------------------------------
@pytest.fixture()
def kb(tmp_path: Path) -> KnowledgeBase:
    base = tmp_path / "guga_knowledge"
    instance = KnowledgeBase(base)
    instance.ensure_dirs()
    return instance


@pytest.fixture()
def manager(kb: KnowledgeBase) -> UsageRecordsManager:
    return UsageRecordsManager(kb)


@pytest.fixture()
def retrieval(kb: KnowledgeBase) -> KnowledgeRetrieval:
    return KnowledgeRetrieval(kb)


@pytest.fixture()
def client(kb: KnowledgeBase, retrieval: KnowledgeRetrieval, monkeypatch) -> TestClient:
    from app.api.v1 import guga_knowledge as route_module
    monkeypatch.setattr(route_module, "knowledge_base", kb)
    monkeypatch.setattr(route_module, "knowledge_retrieval", retrieval)
    # 让 usage_records_for 返回 tmp_path 支持的 manager，避免跨测试状态泄漏
    tmp_manager = UsageRecordsManager(kb)
    monkeypatch.setattr(route_module, "usage_records_for", lambda ws_id=None: tmp_manager)
    from app.main import app
    return TestClient(app)


# --------------------------------------------------
# 单元测试：UsageRecordsManager
# --------------------------------------------------
class TestUsageRecordsManager:
    """测试 UsageRecordsManager 的 CRUD 和统计功能。"""

    def test_create_record_basic(self, manager: UsageRecordsManager):
        """创建一条基本记录。"""
        record = manager.create_record(
            employee_id="emp-001",
            employee_name="张三",
            action="生成内容",
        )
        assert record["record_id"]
        assert record["employee_id"] == "emp-001"
        assert record["employee_name"] == "张三"
        assert record["action"] == "生成内容"
        assert record["created_at"]

    def test_create_record_with_all_fields(self, manager: UsageRecordsManager):
        """创建包含所有可选字段的记录。"""
        record = manager.create_record(
            employee_id="emp-002",
            employee_name="李四",
            action="检索资料",
            document_id="doc-abc",
            knowledge_chunk="知识点片段",
            generated_content="生成的内容摘要",
            feedback="很好用",
            quality_score=4,
        )
        assert record["document_id"] == "doc-abc"
        assert record["knowledge_chunk"] == "知识点片段"
        assert record["generated_content"] == "生成的内容摘要"
        assert record["feedback"] == "很好用"
        assert record["quality_score"] == 4

    def test_create_record_strips_whitespace(self, manager: UsageRecordsManager):
        """员工 ID 和名称应去除首尾空格。"""
        record = manager.create_record(
            employee_id="  emp-003  ",
            employee_name="  王五  ",
            action="其他",
        )
        assert record["employee_id"] == "emp-003"
        assert record["employee_name"] == "王五"

    def test_create_record_empty_employee_id_raises(self, manager: UsageRecordsManager):
        """空员工 ID 应抛出异常。"""
        with pytest.raises(UsageRecordsError, match="员工 ID"):
            manager.create_record(employee_id="", employee_name="张三", action="生成内容")

    def test_create_record_empty_employee_name_raises(self, manager: UsageRecordsManager):
        """空员工名称应抛出异常。"""
        with pytest.raises(UsageRecordsError, match="员工名称"):
            manager.create_record(employee_id="emp-001", employee_name="", action="生成内容")

    def test_create_record_invalid_action_raises(self, manager: UsageRecordsManager):
        """非法动作类型应抛出异常。"""
        with pytest.raises(UsageRecordsError, match="动作类型非法"):
            manager.create_record(
                employee_id="emp-001",
                employee_name="张三",
                action="不存在的动作",
            )

    def test_create_record_invalid_quality_score_low(self, manager: UsageRecordsManager):
        """评分低于 1 应抛出异常。"""
        with pytest.raises(UsageRecordsError, match="质量评分"):
            manager.create_record(
                employee_id="emp-001",
                employee_name="张三",
                action="生成内容",
                quality_score=0,
            )

    def test_create_record_invalid_quality_score_high(self, manager: UsageRecordsManager):
        """评分高于 5 应抛出异常。"""
        with pytest.raises(UsageRecordsError, match="质量评分"):
            manager.create_record(
                employee_id="emp-001",
                employee_name="张三",
                action="生成内容",
                quality_score=6,
            )

    def test_list_records_empty(self, manager: UsageRecordsManager):
        """无记录时返回空列表。"""
        assert manager.list_records() == []

    def test_list_records_all(self, manager: UsageRecordsManager):
        """列出全部记录。"""
        manager.create_record("emp-1", "张三", "生成内容")
        manager.create_record("emp-2", "李四", "检索资料")
        records = manager.list_records()
        assert len(records) == 2

    def test_list_records_filter_by_employee(self, manager: UsageRecordsManager):
        """按员工过滤。"""
        manager.create_record("emp-1", "张三", "生成内容")
        manager.create_record("emp-2", "李四", "检索资料")
        manager.create_record("emp-1", "张三", "反馈评分")
        records = manager.list_records(employee_id="emp-1")
        assert len(records) == 2
        assert all(r["employee_id"] == "emp-1" for r in records)

    def test_list_records_filter_by_action(self, manager: UsageRecordsManager):
        """按动作过滤。"""
        manager.create_record("emp-1", "张三", "生成内容")
        manager.create_record("emp-2", "李四", "检索资料")
        manager.create_record("emp-3", "王五", "生成内容")
        records = manager.list_records(action="生成内容")
        assert len(records) == 2
        assert all(r["action"] == "生成内容" for r in records)

    def test_list_records_filter_by_document(self, manager: UsageRecordsManager):
        """按文档 ID 过滤。"""
        manager.create_record("emp-1", "张三", "生成内容", document_id="doc-a")
        manager.create_record("emp-2", "李四", "检索资料", document_id="doc-b")
        manager.create_record("emp-3", "王五", "生成内容", document_id="doc-a")
        records = manager.list_records(document_id="doc-a")
        assert len(records) == 2
        assert all(r["document_id"] == "doc-a" for r in records)

    def test_list_records_limit(self, manager: UsageRecordsManager):
        """limit 参数限制返回数量。"""
        for i in range(5):
            manager.create_record(f"emp-{i}", f"员工{i}", "生成内容")
        records = manager.list_records(limit=3)
        assert len(records) == 3

    def test_get_record_found(self, manager: UsageRecordsManager):
        """查询单条存在的记录。"""
        created = manager.create_record("emp-1", "张三", "生成内容")
        found = manager.get_record(created["record_id"])
        assert found is not None
        assert found["record_id"] == created["record_id"]

    def test_get_record_not_found(self, manager: UsageRecordsManager):
        """查询不存在的记录返回 None。"""
        assert manager.get_record("nonexistent-id") is None

    def test_update_record_feedback(self, manager: UsageRecordsManager):
        """更新记录的反馈。"""
        created = manager.create_record("emp-1", "张三", "生成内容")
        updated = manager.update_record(created["record_id"], feedback="很有帮助")
        assert updated is not None
        assert updated["feedback"] == "很有帮助"
        assert "updated_at" in updated

    def test_update_record_quality_score(self, manager: UsageRecordsManager):
        """更新记录的评分。"""
        created = manager.create_record("emp-1", "张三", "生成内容")
        updated = manager.update_record(created["record_id"], quality_score=5)
        assert updated is not None
        assert updated["quality_score"] == 5

    def test_update_record_invalid_score(self, manager: UsageRecordsManager):
        """更新时非法评分应抛出异常。"""
        created = manager.create_record("emp-1", "张三", "生成内容")
        with pytest.raises(UsageRecordsError, match="质量评分"):
            manager.update_record(created["record_id"], quality_score=10)

    def test_update_record_not_found(self, manager: UsageRecordsManager):
        """更新不存在的记录返回 None。"""
        assert manager.update_record("nonexistent", feedback="test") is None

    def test_delete_record_success(self, manager: UsageRecordsManager):
        """删除存在的记录。"""
        created = manager.create_record("emp-1", "张三", "生成内容")
        assert manager.delete_record(created["record_id"]) is True
        assert manager.get_record(created["record_id"]) is None

    def test_delete_record_not_found(self, manager: UsageRecordsManager):
        """删除不存在的记录返回 False。"""
        assert manager.delete_record("nonexistent") is False

    def test_persistence_across_instances(self, kb: KnowledgeBase):
        """记录在不同 manager 实例间持久化。"""
        m1 = UsageRecordsManager(kb)
        m1.create_record("emp-1", "张三", "生成内容")
        m2 = UsageRecordsManager(kb)
        records = m2.list_records()
        assert len(records) == 1
        assert records[0]["employee_id"] == "emp-1"


# --------------------------------------------------
# 统计测试
# --------------------------------------------------
class TestUsageStats:
    """测试统计查询功能。"""

    def test_stats_empty(self, manager: UsageRecordsManager):
        """无记录时的统计。"""
        stats = manager.get_stats()
        assert stats["total_records"] == 0
        assert stats["by_action"] == {}
        assert stats["by_employee"] == []
        assert stats["avg_quality_score"] == 0.0
        assert stats["scored_count"] == 0

    def test_stats_total_records(self, manager: UsageRecordsManager):
        """总记录数。"""
        manager.create_record("emp-1", "张三", "生成内容")
        manager.create_record("emp-2", "李四", "检索资料")
        stats = manager.get_stats()
        assert stats["total_records"] == 2

    def test_stats_by_action(self, manager: UsageRecordsManager):
        """按动作分布统计。"""
        manager.create_record("emp-1", "张三", "生成内容")
        manager.create_record("emp-2", "李四", "生成内容")
        manager.create_record("emp-3", "王五", "检索资料")
        stats = manager.get_stats()
        assert stats["by_action"]["生成内容"] == 2
        assert stats["by_action"]["检索资料"] == 1

    def test_stats_by_employee(self, manager: UsageRecordsManager):
        """按员工分布统计。"""
        manager.create_record("emp-1", "张三", "生成内容")
        manager.create_record("emp-1", "张三", "检索资料")
        manager.create_record("emp-2", "李四", "生成内容")
        stats = manager.get_stats()
        by_emp = {e["employee_id"]: e for e in stats["by_employee"]}
        assert by_emp["emp-1"]["count"] == 2
        assert by_emp["emp-2"]["count"] == 1

    def test_stats_avg_quality_score(self, manager: UsageRecordsManager):
        """平均质量评分。"""
        manager.create_record("emp-1", "张三", "生成内容", quality_score=4)
        manager.create_record("emp-2", "李四", "检索资料", quality_score=5)
        manager.create_record("emp-3", "王五", "其他")  # 无评分
        stats = manager.get_stats()
        assert stats["scored_count"] == 2
        assert stats["avg_quality_score"] == 4.5

    def test_stats_avg_quality_score_none(self, manager: UsageRecordsManager):
        """无评分记录时平均分为 0。"""
        manager.create_record("emp-1", "张三", "生成内容")
        stats = manager.get_stats()
        assert stats["avg_quality_score"] == 0.0
        assert stats["scored_count"] == 0


# --------------------------------------------------
# ACTION_TYPES 常量测试
# --------------------------------------------------
class TestActionTypes:
    """测试动作类型常量。"""

    def test_action_types_contains_expected(self):
        """ACTION_TYPES 包含预期的动作类型。"""
        assert "生成内容" in ACTION_TYPES
        assert "检索资料" in ACTION_TYPES
        assert "引用知识点" in ACTION_TYPES
        assert "反馈评分" in ACTION_TYPES
        assert "其他" in ACTION_TYPES

    def test_action_types_count(self):
        """ACTION_TYPES 至少有 5 种。"""
        assert len(ACTION_TYPES) >= 5


# --------------------------------------------------
# API 端点测试
# --------------------------------------------------
class TestUsageRecordsAPI:
    """测试 /usage-records API 端点。"""

    def test_api_list_empty(self, client: TestClient):
        """空列表 API。"""
        resp = client.get("/api/v1/guga-knowledge/usage-records")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_api_create_and_list(self, client: TestClient):
        """创建后列表应包含该记录。"""
        payload = {
            "employee_id": "emp-api-1",
            "employee_name": "API测试员",
            "action": "生成内容",
        }
        resp = client.post("/api/v1/guga-knowledge/usage-records", json=payload)
        assert resp.status_code == 200
        created = resp.json()
        assert created["record_id"]
        assert created["employee_id"] == "emp-api-1"

        # 列表应包含
        resp = client.get("/api/v1/guga-knowledge/usage-records")
        assert resp.status_code == 200
        records = resp.json()
        assert len(records) == 1
        assert records[0]["record_id"] == created["record_id"]

    def test_api_create_validation_error(self, client: TestClient):
        """创建时校验错误应返回 400。"""
        payload = {
            "employee_id": "",
            "employee_name": "测试",
            "action": "生成内容",
        }
        resp = client.post("/api/v1/guga-knowledge/usage-records", json=payload)
        assert resp.status_code == 400

    def test_api_create_invalid_action(self, client: TestClient):
        """非法动作应返回 400。"""
        payload = {
            "employee_id": "emp-1",
            "employee_name": "测试",
            "action": "非法动作",
        }
        resp = client.post("/api/v1/guga-knowledge/usage-records", json=payload)
        assert resp.status_code == 400

    def test_api_get_single_record(self, client: TestClient):
        """查询单条记录。"""
        payload = {
            "employee_id": "emp-get-1",
            "employee_name": "查询测试",
            "action": "检索资料",
        }
        created = client.post("/api/v1/guga-knowledge/usage-records", json=payload).json()
        resp = client.get(f"/api/v1/guga-knowledge/usage-records/{created['record_id']}")
        assert resp.status_code == 200
        assert resp.json()["record_id"] == created["record_id"]

    def test_api_get_not_found(self, client: TestClient):
        """查询不存在的记录返回 404。"""
        resp = client.get("/api/v1/guga-knowledge/usage-records/nonexistent")
        assert resp.status_code == 404

    def test_api_update_record(self, client: TestClient):
        """更新记录。"""
        payload = {
            "employee_id": "emp-upd-1",
            "employee_name": "更新测试",
            "action": "生成内容",
        }
        created = client.post("/api/v1/guga-knowledge/usage-records", json=payload).json()
        update_payload = {"feedback": "更新后的反馈", "quality_score": 5}
        resp = client.put(
            f"/api/v1/guga-knowledge/usage-records/{created['record_id']}",
            json=update_payload,
        )
        assert resp.status_code == 200
        updated = resp.json()
        assert updated["feedback"] == "更新后的反馈"
        assert updated["quality_score"] == 5

    def test_api_update_not_found(self, client: TestClient):
        """更新不存在的记录返回 404。"""
        resp = client.put(
            "/api/v1/guga-knowledge/usage-records/nonexistent",
            json={"feedback": "test"},
        )
        assert resp.status_code == 404

    def test_api_delete_record(self, client: TestClient):
        """删除记录。"""
        payload = {
            "employee_id": "emp-del-1",
            "employee_name": "删除测试",
            "action": "其他",
        }
        created = client.post("/api/v1/guga-knowledge/usage-records", json=payload).json()
        resp = client.delete(f"/api/v1/guga-knowledge/usage-records/{created['record_id']}")
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

        # 确认已删除
        resp = client.get(f"/api/v1/guga-knowledge/usage-records/{created['record_id']}")
        assert resp.status_code == 404

    def test_api_delete_not_found(self, client: TestClient):
        """删除不存在的记录返回 404。"""
        resp = client.delete("/api/v1/guga-knowledge/usage-records/nonexistent")
        assert resp.status_code == 404

    def test_api_stats(self, client: TestClient):
        """统计端点。"""
        # 创建几条记录
        client.post(
            "/api/v1/guga-knowledge/usage-records",
            json={"employee_id": "emp-s1", "employee_name": "统计A", "action": "生成内容", "quality_score": 4},
        )
        client.post(
            "/api/v1/guga-knowledge/usage-records",
            json={"employee_id": "emp-s2", "employee_name": "统计B", "action": "检索资料", "quality_score": 5},
        )
        resp = client.get("/api/v1/guga-knowledge/usage-records/stats")
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["total_records"] == 2
        assert stats["scored_count"] == 2
        assert stats["avg_quality_score"] == 4.5

    def test_api_filter_by_action(self, client: TestClient):
        """通过 query 参数按动作过滤。"""
        client.post(
            "/api/v1/guga-knowledge/usage-records",
            json={"employee_id": "emp-f1", "employee_name": "过滤A", "action": "生成内容"},
        )
        client.post(
            "/api/v1/guga-knowledge/usage-records",
            json={"employee_id": "emp-f2", "employee_name": "过滤B", "action": "检索资料"},
        )
        resp = client.get("/api/v1/guga-knowledge/usage-records?action=生成内容")
        assert resp.status_code == 200
        records = resp.json()
        assert len(records) == 1
        assert records[0]["action"] == "生成内容"

    def test_api_filter_by_employee(self, client: TestClient):
        """通过 query 参数按员工过滤。"""
        client.post(
            "/api/v1/guga-knowledge/usage-records",
            json={"employee_id": "emp-fe1", "employee_name": "过滤C", "action": "生成内容"},
        )
        client.post(
            "/api/v1/guga-knowledge/usage-records",
            json={"employee_id": "emp-fe2", "employee_name": "过滤D", "action": "生成内容"},
        )
        resp = client.get("/api/v1/guga-knowledge/usage-records?employee_id=emp-fe1")
        assert resp.status_code == 200
        records = resp.json()
        assert len(records) == 1
        assert records[0]["employee_id"] == "emp-fe1"
