"""
员工使用记录层（第四层）：记录员工使用资料、引用效果、反馈评分。

任务包 16 第一版：手动 CRUD + 统计查询，不含自动采集。

存储位置：复用 KnowledgeBase 的 indexes/ 预留目录
  indexes/usage_records.json   全部使用记录

作用域：Workspace 级别，记录在 workspace 内全局共享。

记录字段：
  - record_id        唯一 ID
  - employee_id      员工标识（AI 员工或真实用户）
  - employee_name    员工名称
  - action           使用动作类型
  - document_id      关联的资料文档 ID（可选）
  - knowledge_chunk  引用的知识点文本（可选）
  - generated_content 生成的输出内容摘要（可选）
  - feedback         员工反馈文本（可选）
  - quality_score    质量评分 1-5（可选）
  - created_at       创建时间
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.guga.knowledge_base import KnowledgeBase, KnowledgeBaseError


class UsageRecordsError(Exception):
    """员工使用记录层异常"""


# --------------------------------------------------
# 允许的动作类型（第一版固定列表，后续可扩展）
# --------------------------------------------------
ACTION_TYPES = {"生成内容", "检索资料", "引用知识点", "反馈评分", "其他"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


class UsageRecordsManager:
    """
    员工使用记录管理器：记录的 CRUD + 统计查询。

    通过接收 KnowledgeBase 实例，复用其 base_dir / workspace 隔离机制。
    """

    def __init__(self, kb: KnowledgeBase) -> None:
        self.kb = kb
        self.indexes_dir = kb.indexes_dir
        self._records_path = self.indexes_dir / "usage_records.json"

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
    # 记录 CRUD
    # --------------------------------------------------
    def list_records(
        self,
        employee_id: str | None = None,
        action: str | None = None,
        document_id: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """列出使用记录，可按员工/动作/文档过滤，按时间倒序。"""
        records = self._read_json(self._records_path)
        if employee_id:
            records = [r for r in records if r.get("employee_id") == employee_id]
        if action:
            records = [r for r in records if r.get("action") == action]
        if document_id:
            records = [r for r in records if r.get("document_id") == document_id]
        # 按创建时间倒序
        records.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        if limit is not None and limit > 0:
            records = records[:limit]
        return records

    def get_record(self, record_id: str) -> dict[str, Any] | None:
        """按 ID 查询单条记录。"""
        for r in self._read_json(self._records_path):
            if r.get("record_id") == record_id:
                return r
        return None

    def create_record(
        self,
        employee_id: str,
        employee_name: str,
        action: str,
        document_id: str | None = None,
        knowledge_chunk: str | None = None,
        generated_content: str | None = None,
        feedback: str | None = None,
        quality_score: int | None = None,
    ) -> dict[str, Any]:
        """创建一条使用记录。"""
        employee_id = employee_id.strip()
        employee_name = employee_name.strip()
        if not employee_id:
            raise UsageRecordsError("员工 ID 不能为空")
        if not employee_name:
            raise UsageRecordsError("员工名称不能为空")
        if action not in ACTION_TYPES:
            raise UsageRecordsError(
                f"动作类型非法：{action}，允许值：{ACTION_TYPES}"
            )
        if quality_score is not None:
            if not isinstance(quality_score, int) or quality_score < 1 or quality_score > 5:
                raise UsageRecordsError("质量评分必须为 1-5 的整数")

        records = self._read_json(self._records_path)
        record: dict[str, Any] = {
            "record_id": _new_id(),
            "employee_id": employee_id,
            "employee_name": employee_name,
            "action": action,
            "document_id": document_id,
            "knowledge_chunk": knowledge_chunk,
            "generated_content": generated_content,
            "feedback": feedback,
            "quality_score": quality_score,
            "created_at": _now_iso(),
        }
        records.append(record)
        self._write_json(self._records_path, records)
        return record

    def update_record(
        self,
        record_id: str,
        feedback: str | None = None,
        quality_score: int | None = None,
        generated_content: str | None = None,
    ) -> dict[str, Any] | None:
        """更新记录（主要用于补充反馈和评分）。返回更新后的记录或 None。"""
        if quality_score is not None:
            if not isinstance(quality_score, int) or quality_score < 1 or quality_score > 5:
                raise UsageRecordsError("质量评分必须为 1-5 的整数")
        records = self._read_json(self._records_path)
        for r in records:
            if r.get("record_id") == record_id:
                if feedback is not None:
                    r["feedback"] = feedback
                if quality_score is not None:
                    r["quality_score"] = quality_score
                if generated_content is not None:
                    r["generated_content"] = generated_content
                r["updated_at"] = _now_iso()
                self._write_json(self._records_path, records)
                return r
        return None

    def delete_record(self, record_id: str) -> bool:
        """删除单条记录。"""
        records = self._read_json(self._records_path)
        before = len(records)
        records = [r for r in records if r.get("record_id") != record_id]
        if len(records) == before:
            return False
        self._write_json(self._records_path, records)
        return True

    # --------------------------------------------------
    # 统计查询
    # --------------------------------------------------
    def get_stats(self) -> dict[str, Any]:
        """返回使用记录统计摘要。"""
        records = self._read_json(self._records_path)
        total = len(records)

        # 按动作类型统计
        by_action: dict[str, int] = {}
        for r in records:
            act = r.get("action", "未知")
            by_action[act] = by_action.get(act, 0) + 1

        # 按员工统计
        by_employee: dict[str, dict[str, Any]] = {}
        for r in records:
            eid = r.get("employee_id", "未知")
            if eid not in by_employee:
                by_employee[eid] = {
                    "employee_id": eid,
                    "employee_name": r.get("employee_name", ""),
                    "count": 0,
                    "avg_score": 0.0,
                    "scores": [],
                }
            by_employee[eid]["count"] += 1
            score = r.get("quality_score")
            if score is not None:
                by_employee[eid]["scores"].append(score)

        # 计算平均分
        for emp in by_employee.values():
            scores = emp.pop("scores")
            emp["avg_score"] = round(sum(scores) / len(scores), 2) if scores else 0.0

        # 平均质量评分
        all_scores = [r["quality_score"] for r in records if r.get("quality_score") is not None]
        avg_quality = round(sum(all_scores) / len(all_scores), 2) if all_scores else 0.0

        return {
            "total_records": total,
            "by_action": by_action,
            "by_employee": list(by_employee.values()),
            "avg_quality_score": avg_quality,
            "scored_count": len(all_scores),
        }


# --------------------------------------------------
# 单例 & workspace 工厂
# --------------------------------------------------
_usage_cache: dict[str, UsageRecordsManager] = {}


def usage_records_for(workspace_id: str | None) -> UsageRecordsManager:
    """返回指定 workspace 的使用记录管理器；workspace_id 为空时返回默认单例。"""
    from app.guga.knowledge_base import knowledge_base, knowledge_base_for

    key = workspace_id or ""
    if key in _usage_cache:
        return _usage_cache[key]
    kb = knowledge_base if not key else knowledge_base_for(key)
    manager = UsageRecordsManager(kb)
    _usage_cache[key] = manager
    return manager


# 默认单例
usage_records = usage_records_for(None)
