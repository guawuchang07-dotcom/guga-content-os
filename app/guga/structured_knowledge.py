"""
结构化知识层（第二层）：实体 / 属性 / 关系管理。
任务包 15 第一版：手动 CRUD，不含自动抽取。

存储位置：复用 KnowledgeBase 的 indexes/ 预留目录
  indexes/entities.json        全部实体
  indexes/relationships.json   全部关系

作用域：Workspace 级别，实体/关系在 workspace 内全局共享，可关联多个文档。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.guga.knowledge_base import KnowledgeBase, KnowledgeBaseError


class StructuredKnowledgeError(Exception):
    """结构化知识层异常"""


# --------------------------------------------------
# 允许的枚举值（第一版用固定列表，后续可扩展）
# --------------------------------------------------
ENTITY_TYPES = {"客户", "产品", "竞品", "行业", "技术", "组织", "其他"}
RELATION_TYPES = {"属于", "竞争", "合作", "包含", "依赖", "其他"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


class StructuredKnowledgeManager:
    """
    结构化知识管理器：实体与关系的 CRUD。

    通过接收 KnowledgeBase 实例，复用其 base_dir / workspace 隔离机制。
    """

    def __init__(self, kb: KnowledgeBase) -> None:
        self.kb = kb
        self.indexes_dir = kb.indexes_dir
        self._entities_path = self.indexes_dir / "entities.json"
        self._relationships_path = self.indexes_dir / "relationships.json"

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
    # 实体 CRUD
    # --------------------------------------------------
    def list_entities(
        self, entity_type: str | None = None
    ) -> list[dict[str, Any]]:
        """列出全部实体，可按类型过滤。"""
        entities = self._read_json(self._entities_path)
        if entity_type:
            entities = [e for e in entities if e.get("type") == entity_type]
        return entities

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        """按 ID 查询单个实体。"""
        for e in self._read_json(self._entities_path):
            if e.get("entity_id") == entity_id:
                return e
        return None

    def create_entity(
        self,
        name: str,
        type: str,
        attributes: dict[str, Any] | None = None,
        source_document_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """创建实体。"""
        name = name.strip()
        if not name:
            raise StructuredKnowledgeError("实体名称不能为空")
        if type not in ENTITY_TYPES:
            raise StructuredKnowledgeError(
                f"实体类型非法：{type}，允许值：{ENTITY_TYPES}"
            )
        entities = self._read_json(self._entities_path)
        entity = {
            "entity_id": _new_id(),
            "name": name,
            "type": type,
            "attributes": attributes or {},
            "source_document_ids": source_document_ids or [],
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        entities.append(entity)
        self._write_json(self._entities_path, entities)
        return entity

    def update_entity(
        self,
        entity_id: str,
        name: str | None = None,
        type: str | None = None,
        attributes: dict[str, Any] | None = None,
        source_document_ids: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """更新实体，仅更新非 None 字段。返回更新后的实体或 None（不存在）。"""
        if type is not None and type not in ENTITY_TYPES:
            raise StructuredKnowledgeError(
                f"实体类型非法：{type}，允许值：{ENTITY_TYPES}"
            )
        if name is not None:
            name = name.strip()
            if not name:
                raise StructuredKnowledgeError("实体名称不能为空")
        entities = self._read_json(self._entities_path)
        for e in entities:
            if e.get("entity_id") == entity_id:
                if name is not None:
                    e["name"] = name
                if type is not None:
                    e["type"] = type
                if attributes is not None:
                    e["attributes"] = attributes
                if source_document_ids is not None:
                    e["source_document_ids"] = source_document_ids
                e["updated_at"] = _now_iso()
                self._write_json(self._entities_path, entities)
                return e
        return None

    def delete_entity(self, entity_id: str) -> bool:
        """删除实体，同时级联删除关联的关系。"""
        entities = self._read_json(self._entities_path)
        before = len(entities)
        entities = [e for e in entities if e.get("entity_id") != entity_id]
        if len(entities) == before:
            return False
        self._write_json(self._entities_path, entities)
        # 级联删除关系
        relationships = self._read_json(self._relationships_path)
        relationships = [
            r
            for r in relationships
            if r.get("source_entity_id") != entity_id
            and r.get("target_entity_id") != entity_id
        ]
        self._write_json(self._relationships_path, relationships)
        return True

    # --------------------------------------------------
    # 关系 CRUD
    # --------------------------------------------------
    def list_relationships(
        self,
        relation_type: str | None = None,
        entity_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """列出全部关系，可按关系类型或涉及实体过滤。"""
        relationships = self._read_json(self._relationships_path)
        if relation_type:
            relationships = [
                r for r in relationships if r.get("relation_type") == relation_type
            ]
        if entity_id:
            relationships = [
                r
                for r in relationships
                if r.get("source_entity_id") == entity_id
                or r.get("target_entity_id") == entity_id
            ]
        return relationships

    def create_relationship(
        self,
        source_entity_id: str,
        target_entity_id: str,
        relation_type: str,
        attributes: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """创建关系。校验 source/target 实体存在且不相同。"""
        if source_entity_id == target_entity_id:
            raise StructuredKnowledgeError("不能创建自环关系（source == target）")
        if relation_type not in RELATION_TYPES:
            raise StructuredKnowledgeError(
                f"关系类型非法：{relation_type}，允许值：{RELATION_TYPES}"
            )
        entities = self._read_json(self._entities_path)
        entity_ids = {e.get("entity_id") for e in entities}
        if source_entity_id not in entity_ids:
            raise StructuredKnowledgeError(
                f"源实体不存在：{source_entity_id}"
            )
        if target_entity_id not in entity_ids:
            raise StructuredKnowledgeError(
                f"目标实体不存在：{target_entity_id}"
            )
        relationships = self._read_json(self._relationships_path)
        relationship = {
            "relationship_id": _new_id(),
            "source_entity_id": source_entity_id,
            "target_entity_id": target_entity_id,
            "relation_type": relation_type,
            "attributes": attributes or {},
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        relationships.append(relationship)
        self._write_json(self._relationships_path, relationships)
        return relationship

    def delete_relationship(self, relationship_id: str) -> bool:
        """删除关系。"""
        relationships = self._read_json(self._relationships_path)
        before = len(relationships)
        relationships = [
            r
            for r in relationships
            if r.get("relationship_id") != relationship_id
        ]
        if len(relationships) == before:
            return False
        self._write_json(self._relationships_path, relationships)
        return True


# --------------------------------------------------
# 单例 & workspace 工厂
# --------------------------------------------------
_structured_cache: dict[str, StructuredKnowledgeManager] = {}


def structured_knowledge_for(workspace_id: str | None) -> StructuredKnowledgeManager:
    """返回指定 workspace 的结构化知识管理器；workspace_id 为空时返回默认单例。"""
    from app.guga.knowledge_base import knowledge_base, knowledge_base_for

    key = workspace_id or ""
    if key in _structured_cache:
        return _structured_cache[key]
    kb = knowledge_base if not key else knowledge_base_for(key)
    manager = StructuredKnowledgeManager(kb)
    _structured_cache[key] = manager
    return manager


# 默认单例
structured_knowledge = structured_knowledge_for(None)
