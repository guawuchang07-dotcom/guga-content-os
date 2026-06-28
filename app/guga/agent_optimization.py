"""
Agent 优化层（第五层）：基于员工使用记录自动生成优化建议，
管理员审核确认后应用到 prompt 和检索策略。

任务包 17 第一版：
  - 从 usage_records 统计分析，自动生成优化建议
  - 建议状态流转：pending → approved / rejected → applied
  - 管理员可手动审核、应用、驳回
  - 应用记录持久化，支持回溯

存储位置：复用 KnowledgeBase 的 indexes/ 预留目录
  indexes/agent_optimizations.json   全部优化建议
  indexes/applied_changes.json       已应用变更日志

作用域：Workspace 级别。

建议字段：
  - suggestion_id      唯一 ID
  - type               建议类型（prompt_adjust / retrieval_tweak / content_gap / employee_coaching）
  - title              建议标题
  - description        详细描述
  - evidence           支撑数据（来源记录 ID、统计摘要）
  - target_employee    目标员工 ID（可选，全局建议为 None）
  - priority           优先级 high / medium / low
  - status             状态 pending / approved / rejected / applied
  - admin_note         管理员备注（可选）
  - created_at         生成时间
  - reviewed_at        审核时间
  - applied_at         应用时间
  - applied_config     应用时保存的配置快照
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.guga.knowledge_base import KnowledgeBase, KnowledgeBaseError
from app.guga.usage_records import UsageRecordsManager


class AgentOptimizationError(Exception):
    """Agent 优化层异常"""


# --------------------------------------------------
# 建议类型与优先级
# --------------------------------------------------
SUGGESTION_TYPES = {
    "prompt_adjust",      # 调整 prompt 模板
    "retrieval_tweak",    # 调整检索策略
    "content_gap",        # 知识内容缺口补充
    "employee_coaching",  # 员工使用辅导
}

PRIORITY_LEVELS = {"high", "medium", "low"}

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUS_APPLIED = "applied"

ALL_STATUSES = {STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED, STATUS_APPLIED}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


class AgentOptimizationManager:
    """
    Agent 优化管理器：建议生成 + 审核流转 + 应用记录。

    通过接收 KnowledgeBase 实例，复用其 base_dir / workspace 隔离机制。
    通过接收 UsageRecordsManager 实例，读取使用记录作为分析数据源。
    """

    def __init__(self, kb: KnowledgeBase, usage: UsageRecordsManager) -> None:
        self.kb = kb
        self.usage = usage
        self.indexes_dir = kb.indexes_dir
        self._suggestions_path = self.indexes_dir / "agent_optimizations.json"
        self._applied_path = self.indexes_dir / "applied_changes.json"
        self._overrides_path = self.indexes_dir / "active_overrides.json"

    # --------------------------------------------------
    # 内部读写
    # --------------------------------------------------
    def _ensure_dirs(self) -> None:
        self.kb.ensure_dirs()

    def _read_json(self, path: Path) -> list[dict[str, Any]]:
        """读取 JSON 列表文件，不存在或损坏时返回空列表。"""
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(data, list):
            return []
        return data

    def _write_json(self, path: Path, data: list[dict[str, Any]]) -> None:
        """原子写入 JSON 列表文件。"""
        self._ensure_dirs()
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp.replace(path)

    # --------------------------------------------------
    # 建议生成（自动分析使用记录）
    # --------------------------------------------------
    def generate_suggestions(self) -> list[dict[str, Any]]:
        """
        分析使用记录，自动生成优化建议。

        生成规则（第一版基于规则，不调 LLM）：
        1. 员工平均质量评分 ≤ 2.5 → employee_coaching（高优先级）
        2. 员工平均质量评分 2.5~3.5 → employee_coaching（中优先级）
        3. 某动作频繁但低分 → prompt_adjust（针对该动作调整 prompt）
        4. 反馈中出现高频关键词 → content_gap（补充知识内容）
        5. 检索动作占比过低 → retrieval_tweak（优化检索策略）
        """
        stats = self.usage.get_stats()
        records = self.usage.list_records()
        created: list[dict[str, Any]] = []

        # 规则 1 & 2：按员工平均评分生成辅导建议
        for emp in stats.get("by_employee", []):
            avg = emp.get("avg_score", 0.0)
            count = emp.get("count", 0)
            if count < 2:
                continue  # 样本太少不生成
            if avg <= 2.5:
                priority = "high"
                desc = (
                    f"员工 {emp.get('employee_name', emp.get('employee_id'))} "
                    f"平均质量评分仅 {avg} 分（共 {count} 次使用），"
                    f"建议加强使用培训或调整其常用 prompt。"
                )
            elif avg <= 3.5:
                priority = "medium"
                desc = (
                    f"员工 {emp.get('employee_name', emp.get('employee_id'))} "
                    f"平均质量评分 {avg} 分（共 {count} 次使用），"
                    f"有提升空间，建议提供使用示例或优化 prompt。"
                )
            else:
                continue

            # 查该员工相关记录 ID 作为证据
            emp_records = self.usage.list_records(employee_id=emp.get("employee_id"))
            evidence = {
                "avg_score": avg,
                "usage_count": count,
                "sample_record_ids": [r["record_id"] for r in emp_records[:5]],
            }
            suggestion = self._create_suggestion(
                type="employee_coaching",
                title=f"员工辅导：{emp.get('employee_name', emp.get('employee_id'))}",
                description=desc,
                evidence=evidence,
                target_employee=emp.get("employee_id"),
                priority=priority,
            )
            created.append(suggestion)

        # 规则 3：按动作统计，低分动作生成 prompt 调整建议
        by_action: dict[str, list[dict[str, Any]]] = {}
        for r in records:
            by_action.setdefault(r.get("action", "其他"), []).append(r)
        for action, act_records in by_action.items():
            scores = [r["quality_score"] for r in act_records if r.get("quality_score") is not None]
            if len(scores) < 3:
                continue
            avg = sum(scores) / len(scores)
            if avg <= 3.0 and action == "生成内容":
                suggestion = self._create_suggestion(
                    type="prompt_adjust",
                    title=f"Prompt 调整：{action} 动作低分",
                    description=(
                        f"「{action}」动作平均质量评分 {round(avg, 2)} 分"
                        f"（{len(scores)} 次评分），建议优化生成 prompt 模板。"
                    ),
                    evidence={
                        "action": action,
                        "avg_score": round(avg, 2),
                        "scored_count": len(scores),
                        "total_count": len(act_records),
                    },
                    target_employee=None,
                    priority="high" if avg <= 2.5 else "medium",
                )
                created.append(suggestion)

        # 规则 4：反馈高频关键词 → 内容缺口
        feedback_texts = [r["feedback"] for r in records if r.get("feedback")]
        if feedback_texts:
            keyword_counts: dict[str, int] = {}
            for text in feedback_texts:
                # 简单分词：按空格和标点切分，取长度≥2 的词
                for kw in _tokenize_feedback(text):
                    keyword_counts[kw] = keyword_counts.get(kw, 0) + 1
            # 取出现≥2次的高频词
            hot = [(k, v) for k, v in keyword_counts.items() if v >= 2]
            hot.sort(key=lambda x: x[1], reverse=True)
            if hot:
                top_kw = hot[0][0]
                suggestion = self._create_suggestion(
                    type="content_gap",
                    title=f"知识缺口：反馈高频提及「{top_kw}」",
                    description=(
                        f"员工反馈中「{top_kw}」出现 {hot[0][1]} 次，"
                        f"可能存在相关知识内容缺口，建议补充该主题资料。"
                    ),
                    evidence={
                        "keyword": top_kw,
                        "count": hot[0][1],
                        "hot_keywords": [{"keyword": k, "count": v} for k, v in hot[:5]],
                    },
                    target_employee=None,
                    priority="medium",
                )
                created.append(suggestion)

        # 规则 5：检索动作占比过低 → 检索策略优化
        total = stats.get("total_records", 0)
        by_action_stat = stats.get("by_action", {})
        retrieve_count = by_action_stat.get("检索资料", 0)
        if total >= 10 and retrieve_count / total < 0.1:
            suggestion = self._create_suggestion(
                type="retrieval_tweak",
                title="检索策略优化：检索使用率偏低",
                description=(
                    f"共 {total} 次使用中仅 {retrieve_count} 次检索资料"
                    f"（占比 {round(retrieve_count / total * 100, 1)}%），"
                    f"建议优化检索推荐策略，提升检索可见度。"
                ),
                evidence={
                    "total_records": total,
                    "retrieve_count": retrieve_count,
                    "retrieve_ratio": round(retrieve_count / total, 3),
                },
                target_employee=None,
                priority="low",
            )
            created.append(suggestion)

        return created

    def _create_suggestion(
        self,
        type: str,
        title: str,
        description: str,
        evidence: dict[str, Any],
        target_employee: str | None,
        priority: str,
    ) -> dict[str, Any]:
        """创建并持久化一条建议，返回完整记录。"""
        if type not in SUGGESTION_TYPES:
            raise AgentOptimizationError(f"建议类型非法：{type}")
        if priority not in PRIORITY_LEVELS:
            raise AgentOptimizationError(f"优先级非法：{priority}")

        suggestions = self._read_json(self._suggestions_path)
        suggestion: dict[str, Any] = {
            "suggestion_id": _new_id(),
            "type": type,
            "title": title,
            "description": description,
            "evidence": evidence,
            "target_employee": target_employee,
            "priority": priority,
            "status": STATUS_PENDING,
            "admin_note": None,
            "created_at": _now_iso(),
            "reviewed_at": None,
            "applied_at": None,
            "applied_config": None,
        }
        suggestions.append(suggestion)
        self._write_json(self._suggestions_path, suggestions)
        return suggestion

    # --------------------------------------------------
    # 建议 CRUD / 查询
    # --------------------------------------------------
    def list_suggestions(
        self,
        status: str | None = None,
        suggestion_type: str | None = None,
        target_employee: str | None = None,
        priority: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """列出优化建议，可多条件过滤，按创建时间倒序。"""
        suggestions = self._read_json(self._suggestions_path)
        if status:
            suggestions = [s for s in suggestions if s.get("status") == status]
        if suggestion_type:
            suggestions = [s for s in suggestions if s.get("type") == suggestion_type]
        if target_employee:
            suggestions = [s for s in suggestions if s.get("target_employee") == target_employee]
        if priority:
            suggestions = [s for s in suggestions if s.get("priority") == priority]
        suggestions.sort(key=lambda s: s.get("created_at", ""), reverse=True)
        if limit is not None and limit > 0:
            suggestions = suggestions[:limit]
        return suggestions

    def get_suggestion(self, suggestion_id: str) -> dict[str, Any] | None:
        """按 ID 查询单条建议。"""
        for s in self._read_json(self._suggestions_path):
            if s.get("suggestion_id") == suggestion_id:
                return s
        return None

    def delete_suggestion(self, suggestion_id: str) -> bool:
        """删除单条建议（仅允许删除 pending 或 rejected 状态）。"""
        suggestions = self._read_json(self._suggestions_path)
        target: dict[str, Any] | None = None
        for s in suggestions:
            if s.get("suggestion_id") == suggestion_id:
                target = s
                break
        if target is None:
            return False
        if target.get("status") in (STATUS_APPROVED, STATUS_APPLIED):
            raise AgentOptimizationError(
                f"不允许删除 {target['status']} 状态的建议"
            )
        suggestions = [s for s in suggestions if s.get("suggestion_id") != suggestion_id]
        self._write_json(self._suggestions_path, suggestions)
        return True

    # --------------------------------------------------
    # 审核流转
    # --------------------------------------------------
    def review_suggestion(
        self,
        suggestion_id: str,
        decision: str,
        admin_note: str | None = None,
    ) -> dict[str, Any]:
        """
        管理员审核建议。

        decision: approved / rejected
        返回更新后的建议。
        """
        if decision not in (STATUS_APPROVED, STATUS_REJECTED):
            raise AgentOptimizationError(f"审核决定必须为 approved 或 rejected，当前：{decision}")
        suggestions = self._read_json(self._suggestions_path)
        for s in suggestions:
            if s.get("suggestion_id") == suggestion_id:
                if s.get("status") != STATUS_PENDING:
                    raise AgentOptimizationError(
                        f"仅 pending 状态的建议可审核，当前状态：{s.get('status')}"
                    )
                s["status"] = decision
                s["admin_note"] = admin_note
                s["reviewed_at"] = _now_iso()
                self._write_json(self._suggestions_path, suggestions)
                return s
        raise AgentOptimizationError(f"建议不存在：{suggestion_id}")

    def _build_override_config(self, suggestion: dict[str, Any]) -> dict[str, Any]:
        """
        根据建议类型构建具体的 override 配置。
        该配置将被写入 active_overrides.json，供 WriterService / KnowledgeRetrieval 读取。
        """
        stype = suggestion.get("type", "")
        target_employee = suggestion.get("target_employee")
        evidence = suggestion.get("evidence", {})
        description = suggestion.get("description", "")
        title = suggestion.get("title", "")

        if stype == "prompt_adjust":
            # prompt 调整：附加指令片段，插入到 system prompt 末尾
            return {
                "kind": "prompt_append",
                "target_employee": target_employee,
                "extra_instructions": description.strip(),
                "source_title": title,
            }
        elif stype == "retrieval_tweak":
            # 检索策略调整：修改权重
            # 从 evidence 中提取建议的权重调整
            weight_hints = evidence.get("weight_hints", {})
            return {
                "kind": "retrieval_weights",
                "target_employee": target_employee,
                "weight_overrides": weight_hints,
                "source_title": title,
            }
        elif stype == "content_gap":
            # 知识内容缺口：标记需要补充的知识领域
            gap_topics = evidence.get("gap_topics", [])
            return {
                "kind": "content_gap_flag",
                "target_employee": target_employee,
                "gap_topics": gap_topics,
                "source_title": title,
            }
        elif stype == "employee_coaching":
            # 员工辅导：为目标员工添加使用提示
            return {
                "kind": "coaching_tip",
                "target_employee": target_employee,
                "tip_text": description.strip(),
                "source_title": title,
            }
        else:
            return {
                "kind": "generic",
                "target_employee": target_employee,
                "description": description.strip(),
                "source_title": title,
            }

    def apply_suggestion(
        self,
        suggestion_id: str,
        applied_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        应用已批准的建议：
          1. 将建议状态改为 applied
          2. 构建 override 配置并写入 active_overrides.json
          3. 记录应用变更日志

        applied_config: 可选的自定义配置快照；若为 None 则自动从建议内容构建。
        返回更新后的建议。
        """
        suggestions = self._read_json(self._suggestions_path)
        target: dict[str, Any] | None = None
        for s in suggestions:
            if s.get("suggestion_id") == suggestion_id:
                target = s
                break
        if target is None:
            raise AgentOptimizationError(f"建议不存在：{suggestion_id}")
        if target.get("status") != STATUS_APPROVED:
            raise AgentOptimizationError(
                f"仅 approved 状态的建议可应用，当前状态：{target.get('status')}"
            )

        now = _now_iso()
        # 构建 override 配置
        override_config = applied_config if applied_config is not None else self._build_override_config(target)

        target["status"] = STATUS_APPLIED
        target["applied_at"] = now
        target["applied_config"] = override_config
        self._write_json(self._suggestions_path, suggestions)

        # 写入 active_overrides
        overrides = self._read_json(self._overrides_path)
        override_entry = {
            "override_id": _new_id(),
            "suggestion_id": suggestion_id,
            "type": target.get("type"),
            "target_employee": target.get("target_employee"),
            "config": override_config,
            "applied_at": now,
            "active": True,
        }
        overrides.append(override_entry)
        self._write_json(self._overrides_path, overrides)

        # 写入应用变更日志
        log_entry = {
            "change_id": _new_id(),
            "suggestion_id": suggestion_id,
            "type": target.get("type"),
            "title": target.get("title"),
            "applied_config": override_config,
            "applied_at": now,
            "override_id": override_entry["override_id"],
        }
        applied_log = self._read_json(self._applied_path)
        applied_log.append(log_entry)
        self._write_json(self._applied_path, applied_log)

        return target

    def revert_suggestion(self, suggestion_id: str, reason: str = "") -> dict[str, Any]:
        """
        回滚已应用的建议：
          1. 将建议状态从 applied 改回 approved
          2. 从 active_overrides 中移除对应 override（标记 active=False）
          3. 记录回滚日志

        返回更新后的建议。
        """
        suggestions = self._read_json(self._suggestions_path)
        target: dict[str, Any] | None = None
        for s in suggestions:
            if s.get("suggestion_id") == suggestion_id:
                target = s
                break
        if target is None:
            raise AgentOptimizationError(f"建议不存在：{suggestion_id}")
        if target.get("status") != STATUS_APPLIED:
            raise AgentOptimizationError(
                f"仅 applied 状态的建议可回滚，当前状态：{target.get('status')}"
            )

        now = _now_iso()
        target["status"] = STATUS_APPROVED
        target["reverted_at"] = now
        target["revert_reason"] = reason
        # 保留 applied_config 作为历史记录
        self._write_json(self._suggestions_path, suggestions)

        # 从 active_overrides 中停用对应条目
        overrides = self._read_json(self._overrides_path)
        for ov in overrides:
            if ov.get("suggestion_id") == suggestion_id and ov.get("active"):
                ov["active"] = False
                ov["reverted_at"] = now
                ov["revert_reason"] = reason
        self._write_json(self._overrides_path, overrides)

        # 写入回滚日志
        log_entry = {
            "change_id": _new_id(),
            "suggestion_id": suggestion_id,
            "type": "revert",
            "title": target.get("title"),
            "revert_reason": reason,
            "reverted_at": now,
        }
        applied_log = self._read_json(self._applied_path)
        applied_log.append(log_entry)
        self._write_json(self._applied_path, applied_log)

        return target

    def list_active_overrides(self, target_employee: str | None = None) -> list[dict[str, Any]]:
        """
        列出当前生效的 override 列表。
        可按 target_employee 过滤（None 表示全局 override）。
        """
        overrides = self._read_json(self._overrides_path)
        result = [ov for ov in overrides if ov.get("active")]
        if target_employee is not None:
            # 匹配特定员工的 override 或全局 override（target_employee 为 None）
            result = [
                ov for ov in result
                if ov.get("target_employee") == target_employee
                or ov.get("target_employee") is None
            ]
        result.sort(key=lambda o: o.get("applied_at", ""), reverse=True)
        return result

    def get_active_overrides_for(self, target_employee: str | None = None) -> list[dict[str, Any]]:
        """
        获取对指定员工生效的全部 active override（含全局 + 员工专属）。
        供 WriterService / KnowledgeRetrieval 调用。
        """
        return self.list_active_overrides(target_employee)

    # --------------------------------------------------
    # 应用记录查询
    # --------------------------------------------------
    def list_applied_changes(self, limit: int | None = None) -> list[dict[str, Any]]:
        """列出已应用变更日志，按时间倒序。"""
        changes = self._read_json(self._applied_path)
        changes.sort(key=lambda c: c.get("applied_at", ""), reverse=True)
        if limit is not None and limit > 0:
            changes = changes[:limit]
        return changes

    # --------------------------------------------------
    # 统计摘要
    # --------------------------------------------------
    def get_stats(self) -> dict[str, Any]:
        """返回优化建议统计摘要。"""
        suggestions = self._read_json(self._suggestions_path)
        applied = self._read_json(self._applied_path)

        by_status: dict[str, int] = {}
        by_type: dict[str, int] = {}
        by_priority: dict[str, int] = {}
        for s in suggestions:
            st = s.get("status", "unknown")
            by_status[st] = by_status.get(st, 0) + 1
            tp = s.get("type", "unknown")
            by_type[tp] = by_type.get(tp, 0) + 1
            pr = s.get("priority", "unknown")
            by_priority[pr] = by_priority.get(pr, 0) + 1

        return {
            "total_suggestions": len(suggestions),
            "total_applied_changes": len(applied),
            "by_status": by_status,
            "by_type": by_type,
            "by_priority": by_priority,
        }


# --------------------------------------------------
# 辅助函数
# --------------------------------------------------
def _tokenize_feedback(text: str) -> list[str]:
    """简单分词：按空格和常见标点切分，取长度≥2 的片段。"""
    import re
    tokens = re.split(r"[\s，。、！？；：,.!?;:\n\r\t]+", text)
    return [t for t in tokens if len(t) >= 2]


# --------------------------------------------------
# 单例 & workspace 工厂
# --------------------------------------------------
_optimization_cache: dict[str, AgentOptimizationManager] = {}


def agent_optimization_for(workspace_id: str | None) -> AgentOptimizationManager:
    """返回指定 workspace 的优化管理器；workspace_id 为空时返回默认单例。"""
    from app.guga.knowledge_base import knowledge_base, knowledge_base_for
    from app.guga.usage_records import usage_records, usage_records_for

    key = workspace_id or ""
    if key in _optimization_cache:
        return _optimization_cache[key]
    kb = knowledge_base if not key else knowledge_base_for(key)
    usage = usage_records if not key else usage_records_for(key)
    manager = AgentOptimizationManager(kb, usage)
    _optimization_cache[key] = manager
    return manager


# 默认单例
agent_optimization = agent_optimization_for(None)
