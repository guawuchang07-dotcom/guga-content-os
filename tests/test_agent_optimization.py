"""
任务包 17：Agent 优化层（第五层）测试

验证：
1. AgentOptimizationManager.generate_suggestions：基于使用记录生成建议
2. list_suggestions / get_suggestion：列表与查询
3. review_suggestion：审核（approved / rejected）
4. apply_suggestion：应用已批准建议，记录变更日志
5. delete_suggestion：仅允许删除 pending / rejected
6. get_stats / list_applied_changes：统计与变更日志
7. /agent-optimizations API 端点：generate、list、stats、get、review、apply、delete、applied-changes
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.agent_optimization import (
    ALL_STATUSES,
    PRIORITY_LEVELS,
    SUGGESTION_TYPES,
    AgentOptimizationError,
    AgentOptimizationManager,
    agent_optimization_for,
)
from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_retrieval import KnowledgeRetrieval
from app.guga.usage_records import UsageRecordsManager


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
def usage(kb: KnowledgeBase) -> UsageRecordsManager:
    return UsageRecordsManager(kb)


@pytest.fixture()
def retrieval(kb: KnowledgeBase) -> KnowledgeRetrieval:
    return KnowledgeRetrieval(kb)


@pytest.fixture()
def manager(kb: KnowledgeBase, usage: UsageRecordsManager) -> AgentOptimizationManager:
    return AgentOptimizationManager(kb, usage)


@pytest.fixture()
def client(
    kb: KnowledgeBase,
    retrieval: KnowledgeRetrieval,
    usage: UsageRecordsManager,
    manager: AgentOptimizationManager,
    monkeypatch,
) -> TestClient:
    from app.api.v1 import agent_optimization as route_module
    monkeypatch.setattr(route_module, "agent_optimization_for", lambda ws_id=None: manager)
    from app.main import app
    return TestClient(app)


def _seed_usage_records(usage: UsageRecordsManager) -> None:
    """填充若干使用记录供生成建议分析。"""
    usage.create_record(
        employee_id="emp-001",
        employee_name="张三",
        action="生成内容",
        feedback="回复不够详细，缺少步骤",
        quality_score=2,
    )
    usage.create_record(
        employee_id="emp-001",
        employee_name="张三",
        action="生成内容",
        feedback="希望更详细",
        quality_score=3,
    )
    usage.create_record(
        employee_id="emp-002",
        employee_name="李四",
        action="检索资料",
        feedback="找不到相关文档",
        quality_score=2,
    )
    usage.create_record(
        employee_id="emp-003",
        employee_name="王五",
        action="生成内容",
        feedback="不错",
        quality_score=5,
    )


# --------------------------------------------------
# 单元测试：AgentOptimizationManager
# --------------------------------------------------
class TestAgentOptimizationManager:
    """测试 AgentOptimizationManager 的生成、审核、应用、删除、统计功能。"""

    def test_generate_suggestions_returns_list(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """生成建议应返回列表，每条含必要字段。"""
        _seed_usage_records(usage)
        suggestions = manager.generate_suggestions()
        assert isinstance(suggestions, list)
        for s in suggestions:
            assert s["suggestion_id"]
            assert s["type"] in SUGGESTION_TYPES
            assert s["priority"] in PRIORITY_LEVELS
            assert s["status"] == "pending"
            assert s["description"]
            assert s["created_at"]

    def test_generate_with_no_records_returns_empty(self, manager: AgentOptimizationManager):
        """无使用记录时应返回空列表。"""
        suggestions = manager.generate_suggestions()
        assert suggestions == []

    def test_list_suggestions_basic(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """list_suggestions 返回全部建议。"""
        _seed_usage_records(usage)
        manager.generate_suggestions()
        all_suggestions = manager.list_suggestions()
        assert len(all_suggestions) >= 1

    def test_list_suggestions_filter_by_status(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """按状态过滤。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议，跳过过滤测试")
        pending = manager.list_suggestions(status="pending")
        assert all(s["status"] == "pending" for s in pending)

    def test_list_suggestions_filter_by_type(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """按类型过滤。"""
        _seed_usage_records(usage)
        manager.generate_suggestions()
        for stype in SUGGESTION_TYPES:
            filtered = manager.list_suggestions(suggestion_type=stype)
            assert all(s["type"] == stype for s in filtered)

    def test_list_suggestions_filter_by_priority(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """按优先级过滤。"""
        _seed_usage_records(usage)
        manager.generate_suggestions()
        for prio in PRIORITY_LEVELS:
            filtered = manager.list_suggestions(priority=prio)
            assert all(s["priority"] == prio for s in filtered)

    def test_list_suggestions_limit(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """limit 参数限制返回数量。"""
        _seed_usage_records(usage)
        manager.generate_suggestions()
        all_suggestions = manager.list_suggestions()
        if len(all_suggestions) >= 2:
            limited = manager.list_suggestions(limit=1)
            assert len(limited) == 1

    def test_get_suggestion_found(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """get_suggestion 返回指定建议。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        found = manager.get_suggestion(sid)
        assert found is not None
        assert found["suggestion_id"] == sid

    def test_get_suggestion_not_found(self, manager: AgentOptimizationManager):
        """get_suggestion 不存在时返回 None。"""
        assert manager.get_suggestion("nonexistent-id") is None

    def test_review_approve(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """审核批准：状态变为 approved。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        reviewed = manager.review_suggestion(sid, decision="approved", admin_note="同意")
        assert reviewed["status"] == "approved"
        assert reviewed["admin_note"] == "同意"
        assert reviewed["reviewed_at"]

    def test_review_reject(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """审核拒绝：状态变为 rejected。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        reviewed = manager.review_suggestion(sid, decision="rejected")
        assert reviewed["status"] == "rejected"

    def test_review_invalid_decision(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """非法 decision 抛错。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        with pytest.raises(AgentOptimizationError):
            manager.review_suggestion(sid, decision="maybe")

    def test_review_not_found(self, manager: AgentOptimizationManager):
        """审核不存在的建议抛错。"""
        with pytest.raises(AgentOptimizationError):
            manager.review_suggestion("nope", decision="approved")

    def test_apply_approved_suggestion(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """应用已批准建议：状态变为 applied，记录变更日志。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="approved")
        applied = manager.apply_suggestion(sid, applied_config={"prompt": "new prompt"})
        assert applied["status"] == "applied"
        assert applied["applied_at"]
        assert applied["applied_config"] == {"prompt": "new prompt"}

    def test_apply_pending_suggestion_raises(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """应用未批准建议应抛错。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        with pytest.raises(AgentOptimizationError):
            manager.apply_suggestion(sid)

    def test_apply_rejected_suggestion_raises(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """应用已拒绝建议应抛错。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="rejected")
        with pytest.raises(AgentOptimizationError):
            manager.apply_suggestion(sid)

    def test_apply_already_applied_raises(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """重复应用应抛错。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="approved")
        manager.apply_suggestion(sid)
        with pytest.raises(AgentOptimizationError):
            manager.apply_suggestion(sid)

    def test_apply_not_found(self, manager: AgentOptimizationManager):
        """应用不存在的建议抛错。"""
        with pytest.raises(AgentOptimizationError):
            manager.apply_suggestion("nope")

    def test_delete_pending(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """删除 pending 建议成功。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        assert manager.delete_suggestion(sid) is True
        assert manager.get_suggestion(sid) is None

    def test_delete_rejected(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """删除 rejected 建议成功。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="rejected")
        assert manager.delete_suggestion(sid) is True

    def test_delete_approved_raises(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """删除 approved 建议应抛错。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="approved")
        with pytest.raises(AgentOptimizationError):
            manager.delete_suggestion(sid)

    def test_delete_applied_raises(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """删除 applied 建议应抛错。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="approved")
        manager.apply_suggestion(sid)
        with pytest.raises(AgentOptimizationError):
            manager.delete_suggestion(sid)

    def test_delete_not_found(self, manager: AgentOptimizationManager):
        """删除不存在的建议返回 False。"""
        assert manager.delete_suggestion("nope") is False

    def test_list_applied_changes(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """已应用变更日志记录应用过的建议。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="approved")
        manager.apply_suggestion(sid, applied_config={"key": "value"})
        changes = manager.list_applied_changes()
        assert len(changes) >= 1
        assert any(c["suggestion_id"] == sid for c in changes)

    def test_list_applied_changes_limit(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """limit 限制变更日志返回数量。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        # 应用多条
        applied_count = 0
        for s in generated:
            if applied_count >= 3:
                break
            try:
                manager.review_suggestion(s["suggestion_id"], decision="approved")
                manager.apply_suggestion(s["suggestion_id"])
                applied_count += 1
            except AgentOptimizationError:
                continue
        if applied_count >= 2:
            limited = manager.list_applied_changes(limit=1)
            assert len(limited) == 1

    def test_get_stats_empty(self, manager: AgentOptimizationManager):
        """空状态下统计为零。"""
        stats = manager.get_stats()
        assert stats["total_suggestions"] == 0
        assert stats["total_applied_changes"] == 0

    def test_get_stats_after_operations(self, manager: AgentOptimizationManager, usage: UsageRecordsManager):
        """操作后统计反映正确数量。"""
        _seed_usage_records(usage)
        generated = manager.generate_suggestions()
        if not generated:
            pytest.skip("未生成建议")
        sid = generated[0]["suggestion_id"]
        manager.review_suggestion(sid, decision="approved")
        manager.apply_suggestion(sid)
        stats = manager.get_stats()
        assert stats["total_suggestions"] == len(generated)
        assert stats["total_applied_changes"] >= 1
        assert "by_status" in stats
        assert "applied" in stats["by_status"]


# --------------------------------------------------
# API 端点测试
# --------------------------------------------------
class TestAgentOptimizationAPI:
    """测试 /agent-optimizations API 端点。"""

    def test_generate_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """POST /agent-optimizations/generate 返回生成结果。"""
        _seed_usage_records(usage)
        resp = client.post("/api/v1/agent-optimizations/generate")
        assert resp.status_code == 200
        data = resp.json()
        assert "count" in data
        assert "generated" in data
        assert isinstance(data["generated"], list)

    def test_generate_empty_endpoint(self, client: TestClient):
        """无记录时 generate 返回空列表。"""
        resp = client.post("/api/v1/agent-optimizations/generate")
        assert resp.status_code == 200
        assert resp.json()["count"] == 0

    def test_list_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """GET /agent-optimizations 返回建议列表。"""
        _seed_usage_records(usage)
        client.post("/api/v1/agent-optimizations/generate")
        resp = client.get("/api/v1/agent-optimizations")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_list_with_filters(self, client: TestClient, usage: UsageRecordsManager):
        """GET /agent-optimizations 带过滤参数。"""
        _seed_usage_records(usage)
        client.post("/api/v1/agent-optimizations/generate")
        resp = client.get("/api/v1/agent-optimizations", params={"status": "pending"})
        assert resp.status_code == 200
        for item in resp.json():
            assert item["status"] == "pending"

    def test_stats_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """GET /agent-optimizations/stats 返回统计。"""
        _seed_usage_records(usage)
        client.post("/api/v1/agent-optimizations/generate")
        resp = client.get("/api/v1/agent-optimizations/stats")
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["total_suggestions"] >= 1

    def test_get_suggestion_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """GET /agent-optimizations/{id} 返回单条建议。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.get(f"/api/v1/agent-optimizations/{sid}")
        assert resp.status_code == 200
        assert resp.json()["suggestion_id"] == sid

    def test_get_suggestion_not_found(self, client: TestClient):
        """GET 不存在的 ID 返回 404。"""
        resp = client.get("/api/v1/agent-optimizations/nonexistent-id")
        assert resp.status_code == 404

    def test_review_endpoint_approve(self, client: TestClient, usage: UsageRecordsManager):
        """POST /{id}/review 批准。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.post(
            f"/api/v1/agent-optimizations/{sid}/review",
            json={"decision": "approved", "admin_note": "同意"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "approved"

    def test_review_endpoint_reject(self, client: TestClient, usage: UsageRecordsManager):
        """POST /{id}/review 拒绝。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.post(
            f"/api/v1/agent-optimizations/{sid}/review",
            json={"decision": "rejected"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "rejected"

    def test_review_invalid_decision(self, client: TestClient, usage: UsageRecordsManager):
        """非法 decision 返回 400。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.post(
            f"/api/v1/agent-optimizations/{sid}/review",
            json={"decision": "maybe"},
        )
        assert resp.status_code == 400

    def test_apply_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """POST /{id}/apply 应用已批准建议。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        client.post(f"/api/v1/agent-optimizations/{sid}/review", json={"decision": "approved"})
        resp = client.post(
            f"/api/v1/agent-optimizations/{sid}/apply",
            json={"applied_config": {"prompt": "refined"}},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "applied"

    def test_apply_pending_returns_400(self, client: TestClient, usage: UsageRecordsManager):
        """应用未批准建议返回 400。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.post(f"/api/v1/agent-optimizations/{sid}/apply", json={})
        assert resp.status_code == 400

    def test_delete_endpoint_pending(self, client: TestClient, usage: UsageRecordsManager):
        """DELETE pending 建议成功。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.delete(f"/api/v1/agent-optimizations/{sid}")
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

    def test_delete_approved_returns_400(self, client: TestClient, usage: UsageRecordsManager):
        """DELETE approved 建议返回 400。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        client.post(f"/api/v1/agent-optimizations/{sid}/review", json={"decision": "approved"})
        resp = client.delete(f"/api/v1/agent-optimizations/{sid}")
        assert resp.status_code == 400

    def test_applied_changes_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """GET /agent-optimizations/applied-changes 返回变更日志。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        client.post(f"/api/v1/agent-optimizations/{sid}/review", json={"decision": "approved"})
        client.post(f"/api/v1/agent-optimizations/{sid}/apply", json={})
        resp = client.get("/api/v1/agent-optimizations/applied-changes")
        assert resp.status_code == 200
        changes = resp.json()
        assert isinstance(changes, list)
        assert any(c["suggestion_id"] == sid for c in changes)

    # --------------------------------------------------
    # 任务包 18：revert / active-overrides 端点
    # --------------------------------------------------

    def _apply_one(self, client: TestClient, usage: UsageRecordsManager) -> str:
        """辅助：生成 → 批准 → 应用一条建议，返回 suggestion_id。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        client.post(f"/api/v1/agent-optimizations/{sid}/review", json={"decision": "approved"})
        client.post(f"/api/v1/agent-optimizations/{sid}/apply", json={})
        return sid

    def test_revert_endpoint(self, client: TestClient, usage: UsageRecordsManager):
        """POST /{id}/revert 回滚已应用建议。"""
        sid = self._apply_one(client, usage)
        resp = client.post(
            f"/api/v1/agent-optimizations/{sid}/revert",
            json={"reason": "效果不佳"},
        )
        assert resp.status_code == 200
        data = resp.json()
        # 回滚后状态改回 approved，允许重新应用
        assert data["status"] == "approved"
        assert data["reverted_at"] is not None
        assert data["revert_reason"] == "效果不佳"

    def test_revert_applied_only(self, client: TestClient, usage: UsageRecordsManager):
        """回滚非 applied 状态建议返回 400。"""
        _seed_usage_records(usage)
        gen = client.post("/api/v1/agent-optimizations/generate").json()["generated"]
        if not gen:
            pytest.skip("未生成建议")
        sid = gen[0]["suggestion_id"]
        resp = client.post(f"/api/v1/agent-optimizations/{sid}/revert", json={})
        assert resp.status_code == 400

    def test_revert_not_found(self, client: TestClient):
        """回滚不存在的建议返回 400。"""
        resp = client.post("/api/v1/agent-optimizations/nonexistent/revert", json={})
        assert resp.status_code == 400

    def test_active_overrides_empty(self, client: TestClient):
        """无应用建议时 active-overrides 返回空列表。"""
        resp = client.get("/api/v1/agent-optimizations/active-overrides")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_active_overrides_after_apply(self, client: TestClient, usage: UsageRecordsManager):
        """应用建议后 active-overrides 返回对应 override。"""
        sid = self._apply_one(client, usage)
        resp = client.get("/api/v1/agent-optimizations/active-overrides")
        assert resp.status_code == 200
        overrides = resp.json()
        assert isinstance(overrides, list)
        assert len(overrides) >= 1
        ov = overrides[0]
        assert ov["suggestion_id"] == sid
        assert ov["active"] is True
        assert "config" in ov
        assert "override_id" in ov

    def test_active_overrides_after_revert(self, client: TestClient, usage: UsageRecordsManager):
        """回滚后 active-overrides 不再包含该 override。"""
        sid = self._apply_one(client, usage)
        client.post(f"/api/v1/agent-optimizations/{sid}/revert", json={"reason": "测试"})
        resp = client.get("/api/v1/agent-optimizations/active-overrides")
        assert resp.status_code == 200
        overrides = resp.json()
        assert all(ov["suggestion_id"] != sid for ov in overrides)

    def test_active_overrides_filter_by_employee(self, client: TestClient, usage: UsageRecordsManager):
        """按 target_employee 过滤 active-overrides。"""
        sid = self._apply_one(client, usage)
        # 先获取不限过滤的结果，拿到 target_employee
        all_resp = client.get("/api/v1/agent-optimizations/active-overrides")
        overrides = all_resp.json()
        if not overrides or not overrides[0].get("target_employee"):
            pytest.skip("建议无 target_employee，无法测试过滤")
        emp = overrides[0]["target_employee"]
        resp = client.get(
            "/api/v1/agent-optimizations/active-overrides",
            params={"target_employee": emp},
        )
        assert resp.status_code == 200
        filtered = resp.json()
        assert all(ov["target_employee"] == emp for ov in filtered)
        assert len(filtered) >= 1
