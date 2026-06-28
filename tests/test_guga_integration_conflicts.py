from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.guga.account_loader import GugaAccountRules
from app.guga.agent_config import agent_config_snapshot, get_agent_preset
from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_retrieval import KnowledgeRetrieval
from app.guga.research_service import build_research_bundle
from app.guga.visual_planner import GugaVisualPlanner
from app.guga.writer_service import GugaWriterService


def _rules() -> GugaAccountRules:
    return GugaAccountRules(
        account_dir=Path("."),
        account_profile="账号基础规则：保持事实准确，不夸大效果。",
        quality_gates="质量门禁",
        voice_profile={"persona": {"brand_name": "本地演示品牌"}},
        banned_lexicon={"banned": []},
        content_matrix={},
        task_schema={},
        visual_style={
            "brand": "本地演示品牌",
            "base_prompt": "clean editorial cover, consistent character reference",
            "cover_style_templates": {
                "selection_policy": {"default": "premium_infographic"},
                "premium_infographic": {},
            },
        },
    )


def _agent_config(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    config: dict[str, Any] = {
        "agent_id": "content_writer",
        "workspace_id": "default",
        "name": "内容运营 Agent",
        "agent_type": "content_ops",
        "industry": "高端女装电商",
        "role_prompt": "你是一个专业电商内容运营助手，服务客户自己的服装行业。",
        "style_tags": ["轻奢", "通勤", "真实试穿"],
        "output_rules": ["避免夸张促销", "突出面料细节和通勤搭配"],
        "forbidden_words": ["全网最低", "暴瘦神器", "绝对显瘦"],
        "output_format": "标题 + 正文 + 标签",
        "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["产品资料"]},
        "version": 7,
        "updated_at": "2026-06-28T00:00:00+08:00",
    }
    if extra:
        config.update(extra)
    return config


def _knowledge_hit(title: str = "演示资料：高端女装品牌小红书运营规范") -> dict[str, Any]:
    return {
        "document_id": "demo-doc",
        "document_title": title,
        "chunk_id": "demo-chunk",
        "chunk_text": "品牌定位：高端女装、通勤、轻奢、质感。内容风格：真实试穿、面料细节、通勤搭配、避免夸张促销。",
        "score": 9.8,
        "matched_terms": ["高端女装", "通勤", "轻奢"],
        "reason": "命中关键词：高端女装、通勤、轻奢",
        "document_category": "产品资料",
        "document_tags": ["小红书", "服装", "女装", "轻奢", "通勤"],
    }


def _writer(overrides: list[dict[str, Any]] | None = None) -> GugaWriterService:
    return GugaWriterService(
        _rules(),
        agent_config=_agent_config(),
        optimization_overrides=overrides or [],
    )


def test_writer_prompt_contains_agent_settings_and_knowledge_hits() -> None:
    overrides = [{"config": {"kind": "prompt_append", "extra_instructions": "管理员确认：所有促销表达必须克制。"}}]
    writer = _writer(overrides)
    research_bundle = json.dumps({"knowledge_hits": [_knowledge_hit()]}, ensure_ascii=False)

    prompt = writer._build_article_prompt({"title": "高端女装通勤穿搭"}, research_bundle)

    assert "Customer Agent Settings" in prompt
    assert "高端女装电商" in prompt
    assert "全网最低" in prompt
    assert "标题 + 正文 + 标签" in prompt
    assert "演示资料：高端女装品牌小红书运营规范" in prompt
    assert "通勤" in prompt
    assert "轻奢" in prompt
    assert "管理员确认：所有促销表达必须克制。" in prompt
    assert prompt.index("Customer Agent Settings") < prompt.index("Optimization Overrides")


def test_platform_prompt_contains_agent_settings() -> None:
    prompt = _writer()._build_platform_prompt("xiaohongshu", "主稿正文", {"title": "通勤穿搭"})

    assert "Customer Agent Settings" in prompt
    assert "高端女装电商" in prompt
    assert "全网最低" in prompt
    assert "避免夸张促销" in prompt
    assert "标题 + 正文 + 标签" in prompt
    assert "Platform rewrite must also follow" in prompt


def test_visual_prompt_contains_agent_settings_without_model_call() -> None:
    planner = GugaVisualPlanner(_rules(), agent_config=_agent_config())

    plan = planner.build_cover_plan(
        title="高端女装通勤穿搭",
        platform="xiaohongshu",
        content_type="article",
        article_text="高端女装、通勤、轻奢、真实试穿，避免夸张促销。",
        include_persona=False,
    )

    assert "客户 Agent 设置参考" in plan.prompt
    assert "高端女装电商" in plan.prompt
    assert "轻奢" in plan.prompt
    assert "通勤" in plan.prompt
    assert "全网最低" in plan.prompt
    assert "暴瘦神器" in plan.prompt
    assert "绝对显瘦" in plan.prompt
    assert "避免夸张促销" in plan.prompt


def test_research_bundle_knowledge_hits_survive_to_writer_prompt(tmp_path: Path) -> None:
    kb = KnowledgeBase(tmp_path / "knowledge")
    kb.create_document(
        title="演示资料：高端女装品牌小红书运营规范",
        content=(
            "品牌定位：高端女装、通勤、轻奢、质感。\n"
            "目标人群：25-38 岁一二线城市女性。\n"
            "内容风格：真实试穿、面料细节、通勤搭配、避免夸张促销。\n"
            "禁用表达：全网最低、暴瘦神器、绝对显瘦。"
        ),
    )
    retrieval = KnowledgeRetrieval(kb)

    bundle = build_research_bundle("高端女装 通勤", knowledge_retrieval=retrieval)
    assert bundle["knowledge_hits"]

    prompt = _writer()._build_article_prompt({"title": "通勤穿搭"}, json.dumps(bundle, ensure_ascii=False))

    assert "演示资料：高端女装品牌小红书运营规范" in prompt
    assert "高端女装" in prompt
    assert "通勤" in prompt
    assert "轻奢" in prompt


class _FakeKnowledgeRetrieval:
    def __init__(self, hits: list[dict[str, Any]] | None = None) -> None:
        self._hits = hits or []
        self.retrieve_called = 0

    def retrieve(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        self.retrieve_called += 1
        return list(self._hits[:limit])


def test_selected_knowledge_hits_and_use_knowledge_priority() -> None:
    auto_hit = _knowledge_hit("自动命中资料")
    selected_hit = _knowledge_hit("用户勾选资料")
    retriever = _FakeKnowledgeRetrieval([auto_hit])

    selected_bundle = build_research_bundle(
        "高端女装 通勤",
        knowledge_retrieval=retriever,
        selected_knowledge_hits=[selected_hit],
    )
    assert retriever.retrieve_called == 0
    assert selected_bundle["knowledge_hits"][0]["document_title"] == "用户勾选资料"
    assert selected_bundle["knowledge_hits"][0]["selected_by_user"] is True

    disabled_bundle = build_research_bundle(
        "高端女装 通勤",
        knowledge_retrieval=retriever,
        use_knowledge=False,
    )
    assert disabled_bundle["knowledge_hits"] == []
    assert retriever.retrieve_called == 0

    auto_bundle = build_research_bundle("高端女装 通勤", knowledge_retrieval=retriever)
    assert retriever.retrieve_called == 1
    assert auto_bundle["knowledge_hits"][0]["document_title"] == "自动命中资料"


def test_agent_config_snapshot_is_non_sensitive() -> None:
    snapshot = agent_config_snapshot(
        _agent_config({
            "api_key": "sk-should-not-leak",
            "secret": "secret-value",
            "token": "token-value",
            "nested": {"api_key": "nested-secret"},
        })
    )

    serialized = json.dumps(snapshot, ensure_ascii=False)
    assert "高端女装电商" in serialized
    assert "sk-should-not-leak" not in serialized
    assert "secret-value" not in serialized
    assert "token-value" not in serialized
    assert "nested-secret" not in serialized
    assert "api_key" not in serialized
    assert "secret" not in serialized.lower()
    assert "token" not in serialized.lower()


def test_business_operator_preset_reaches_writer_platform_and_visual_prompts() -> None:
    preset = get_agent_preset("business_operator")
    writer = GugaWriterService(_rules(), agent_config=preset)

    article_prompt = writer._build_article_prompt(
        {"title": "从一段直播口播提炼商业方法论"},
        json.dumps({"knowledge_hits": []}, ensure_ascii=False),
    )
    platform_prompt = writer._build_platform_prompt(
        "xiaohongshu",
        "主稿：把零散口播整理成商业洞察、案例故事和行动建议。",
        {"title": "老板为什么要重做内容"},
    )
    visual_plan = GugaVisualPlanner(_rules(), agent_config=preset).build_cover_plan(
        title="老板为什么要重做内容",
        platform="xiaohongshu",
        content_type="business",
        article_text="商业操盘、企业增长、运营咨询，避免一夜暴富和无脑复制。",
        include_persona=False,
    )

    assert "商业操盘运营内容顾问" in article_prompt
    assert "一夜暴富" in platform_prompt
    assert "无脑复制" in platform_prompt
    assert "封面不是固定模板" in visual_plan.prompt
    assert "不要为了模板强行加入老板办公场景" in visual_plan.prompt
    assert "只保留一个醒目的中文标题" in visual_plan.prompt
    assert "不要大段小字" in visual_plan.prompt
    assert "可以在文章适合时使用老板办公场景" not in visual_plan.prompt


def test_guga_ai_content_ops_preset_reaches_writer_and_visual_prompts() -> None:
    preset = get_agent_preset("guga_ai_content_ops")
    writer = GugaWriterService(_rules(), agent_config=preset)

    article_prompt = writer._build_article_prompt(
        {"title": "AI 内容工作流不是只让模型写稿"},
        json.dumps({"knowledge_hits": []}, ensure_ascii=False),
    )
    visual_plan = GugaVisualPlanner(_rules(), agent_config=preset).build_cover_plan(
        title="AI 内容工作流不是只让模型写稿",
        platform="xiaohongshu",
        content_type="workflow",
        article_text="AI 工具、工作流经验、内容看板、事实检查。",
        include_persona=False,
    )

    assert "AI 内容运营顾问" in article_prompt
    assert "颠覆一切" in article_prompt
    assert "原始素材：" in visual_plan.prompt
    assert "AI 工具、工作流经验、内容看板、事实检查。" in visual_plan.prompt
    assert "{{原始素材}}" not in visual_plan.prompt
    assert "请根据原始素材理解核心观点" in visual_plan.prompt
    assert "封面不是固定模板" in visual_plan.prompt
    assert "优先使用用户原始输入素材" in visual_plan.prompt
    assert "不要默认把生成后的完整长文当作生图上下文" in visual_plan.prompt
    assert "不要为了套模板强行加入 AI 工作流" in visual_plan.prompt
    assert "只保留一个醒目的中文标题" in visual_plan.prompt
    assert "不要做步骤说明图" in visual_plan.prompt
    assert "可以在文章适合时使用 AI 工作流" not in visual_plan.prompt
    assert "内容看板、资料卡片、审稿台、发布包等元素" not in visual_plan.prompt


def test_text_prompt_takes_priority_in_article_and_platform_prompts() -> None:
    config = _agent_config(
        {
            "text_prompt": "文案总提示词：必须服务高端女装电商，禁用全网最低，输出要先讲通勤场景。",
            "role_prompt": "旧角色设定不应成为主内容。",
        }
    )
    writer = GugaWriterService(
        _rules(),
        agent_config=config,
        optimization_overrides=[
            {"config": {"kind": "prompt_append", "extra_instructions": "管理员覆盖：最后检查禁用词。"}}
        ],
    )

    article_prompt = writer._build_article_prompt({"title": "通勤穿搭"}, "{}")
    platform_prompt = writer._build_platform_prompt("xiaohongshu", "主稿正文", {"title": "通勤穿搭"})

    assert "Customer Agent Text Prompt" in article_prompt
    assert "文案总提示词：必须服务高端女装电商" in article_prompt
    assert "文案总提示词：必须服务高端女装电商" in platform_prompt
    assert article_prompt.index("文案总提示词：必须服务高端女装电商") < article_prompt.index("Optimization Overrides")
    assert platform_prompt.index("文案总提示词：必须服务高端女装电商") < platform_prompt.index("Optimization Overrides")


def test_cover_prompt_takes_priority_without_model_call() -> None:
    config = _agent_config(
        {
            "cover_prompt": (
                "封面生成原则：请先完整阅读文章或原始素材，封面不是固定模板。"
                "不要为了套模板强行出现模特试穿。"
            ),
            "visual_rules": {
                "style_tags": ["旧视觉风格"],
                "elements": ["旧固定元素"],
                "cover_text_rules": [],
                "negative_rules": [],
                "prompt_extra": "旧补充提示词",
            },
        }
    )
    planner = GugaVisualPlanner(_rules(), agent_config=config)

    plan = planner.build_cover_plan(
        title="高端女装通勤穿搭",
        platform="xiaohongshu",
        content_type="fashion",
        article_text="文章原始素材：高端女装、通勤、轻奢、面料细节。",
        include_persona=False,
    )

    assert "客户封面总提示词" in plan.prompt
    assert "请先完整阅读文章或原始素材" in plan.prompt
    assert "封面不是固定模板" in plan.prompt
    assert "不要为了套模板强行出现模特试穿" in plan.prompt
    assert "客户提示词是风格偏好和边界，不是固定模板" in plan.prompt
    assert "文章原始素材：高端女装、通勤、轻奢、面料细节" in plan.prompt
    assert "旧固定元素" not in plan.prompt
