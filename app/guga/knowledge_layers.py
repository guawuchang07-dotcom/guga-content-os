"""
五层知识系统元信息
任务包 14：定义五层架构常量，供 API 和前端展示。

五层结构：
1. raw_materials        原始资料层
2. structured_knowledge 结构化知识层
3. ai_retrieval         AI 检索层
4. employee_usage_records 员工使用记录层
5. agent_optimization   Agent 优化层
"""
from __future__ import annotations

from typing import Any


KNOWLEDGE_SYSTEM_LAYERS: list[dict[str, Any]] = [
    {
        "layer_id": "raw_materials",
        "name": "原始资料层",
        "name_en": "Raw Materials",
        "order": 1,
        "description": "企业资料统一收口：上传文件、录入文本，所有原文和文件来源保存在这里。",
        "current_status": "implemented",
        "user_facing_summary": "上传和管理企业的原始资料，支持 txt/md/docx/pdf 文件和手动录入。",
        "fields_belonging": ["content", "source_type", "source_filename", "file_type"],
    },
    {
        "layer_id": "structured_knowledge",
        "name": "结构化知识层",
        "name_en": "Structured Knowledge",
        "order": 2,
        "description": "把原始资料变成一条条可引用的知识点：自动分类、打标签、提取实体和关系。",
        "current_status": "implemented",
        "user_facing_summary": "自动分类、标签、结构化实体与关系（客户/产品/竞品等 7 类实体、6 类关系）的增删改查已可用。",
        "fields_belonging": ["category", "tags", "structured_entities", "structured_relationships"],
    },
    {
        "layer_id": "ai_retrieval",
        "name": "AI 检索层",
        "name_en": "AI Retrieval",
        "order": 3,
        "description": "生成内容时快速找到最相关的知识点：分块、关键词检索、结构化打分、生成前推荐。",
        "current_status": "implemented",
        "user_facing_summary": "关键词检索、结构化打分、生成前推荐并勾选已可用。",
        "fields_belonging": ["chunks", "retrieve", "knowledge_hits", "recommend"],
    },
    {
        "layer_id": "employee_usage_records",
        "name": "员工使用记录层",
        "name_en": "Employee Usage Records",
        "order": 4,
        "description": "记录员工实际使用了哪些资料、引用后效果如何，为优化提供数据依据。",
        "current_status": "implemented",
        "user_facing_summary": "记录员工每次使用（生成/检索/引用/反馈/其他），支持按员工、动作、文档过滤与统计，质量评分 1-5 分。",
        "fields_belonging": ["usage_logs", "feedback", "quality_scores"],
    },
    {
        "layer_id": "agent_optimization",
        "name": "Agent 优化层",
        "name_en": "Agent Optimization",
        "order": 5,
        "description": "基于使用记录自动生成优化建议，管理员审核确认后应用到 prompt 和检索策略。",
        "current_status": "planned",
        "user_facing_summary": "规划中：将自动生成 AI 员工优化建议，管理员确认后应用。",
        "fields_belonging": ["optimization_suggestions", "applied_changes"],
    },
]


def get_layers() -> list[dict[str, Any]]:
    """返回五层元信息列表（深拷贝避免外部修改）。"""
    return [dict(layer) for layer in KNOWLEDGE_SYSTEM_LAYERS]


def get_layer(layer_id: str) -> dict[str, Any] | None:
    """按 layer_id 查询单层信息。"""
    for layer in KNOWLEDGE_SYSTEM_LAYERS:
        if layer["layer_id"] == layer_id:
            return dict(layer)
    return None
