from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.guga.account_loader import GugaAccountRules
from app.guga.agent_config import (
    DEFAULT_AGENT_ID,
    AgentConfigError,
    AgentConfigStore,
    agent_config_snapshot,
    apply_agent_preset,
    build_agent_prompt_section,
    build_agent_prompt_summary,
    get_agent_config,
    get_agent_preset,
    list_agent_presets,
    reset_agent_config,
    save_agent_config,
)
from app.guga.writer_service import GugaWriterService
from app.main import app


def test_get_default_agent_settings(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")

    config = get_agent_config(DEFAULT_AGENT_ID, "default", store=store)

    assert config["agent_id"] == "content_writer"
    assert config["workspace_id"] == "default"
    assert config["industry"] == "自定义"
    assert config["role_prompt"] == "你是一个专业内容运营助手，会基于企业资料生成符合业务场景的内容。"
    assert config["knowledge_policy"]["mode"] == "manual_select"
    assert config["updated_at"] == ""


def test_save_agent_settings_normalizes_arrays_and_policy(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")

    config = save_agent_config(
        DEFAULT_AGENT_ID,
        {
            "name": "客服 Agent",
            "agent_type": "customer_service",
            "industry": "教育",
            "style_tags": "专业, 口语化\n克制",
            "output_rules": "先回答问题\n不要夸大效果",
            "forbidden_words": "最强，100%有效",
            "knowledge_policy": {
                "mode": "required",
                "min_hits": "2",
                "preferred_categories": "产品资料, 客户案例",
            },
        },
        "school-a",
        store=store,
    )

    assert config["workspace_id"] == "school-a"
    assert config["style_tags"] == ["专业", "口语化", "克制"]
    assert config["output_rules"] == ["先回答问题", "不要夸大效果"]
    assert config["forbidden_words"] == ["最强", "100%有效"]
    assert config["knowledge_policy"] == {
        "mode": "required",
        "min_hits": 2,
        "preferred_categories": ["产品资料", "客户案例"],
    }
    assert config["version"] == 1


def test_workspace_isolation(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")
    save_agent_config(DEFAULT_AGENT_ID, {"industry": "服装"}, "brand-a", store=store)
    save_agent_config(DEFAULT_AGENT_ID, {"industry": "美妆"}, "brand-b", store=store)

    assert get_agent_config(DEFAULT_AGENT_ID, "brand-a", store=store)["industry"] == "服装"
    assert get_agent_config(DEFAULT_AGENT_ID, "brand-b", store=store)["industry"] == "美妆"
    assert get_agent_config(DEFAULT_AGENT_ID, "default", store=store)["industry"] == "自定义"


def test_reset_restores_default(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")
    save_agent_config(DEFAULT_AGENT_ID, {"industry": "服装"}, "brand-a", store=store)

    config = reset_agent_config(DEFAULT_AGENT_ID, "brand-a", store=store)

    assert config["industry"] == "自定义"
    assert config["knowledge_policy"]["mode"] == "manual_select"
    assert config["updated_at"]


def test_agent_config_api_get_save_reset(monkeypatch, tmp_path: Path) -> None:
    import app.guga.agent_config as agent_config_module

    store = AgentConfigStore(tmp_path / "agent_config")
    monkeypatch.setattr(agent_config_module, "agent_config_store", store)
    client = TestClient(app)

    get_resp = client.get("/api/v1/guga-agent-config/content_writer", params={"workspace_id": "api-ws"})
    assert get_resp.status_code == 200
    assert get_resp.json()["industry"] == "自定义"

    put_resp = client.put(
        "/api/v1/guga-agent-config/content_writer",
        params={"workspace_id": "api-ws"},
        json={
            "industry": "本地生活",
            "output_rules": "标题要短\n不要夸大效果",
            "forbidden_words": "最强, 绝对",
            "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["产品资料"]},
        },
    )
    assert put_resp.status_code == 200
    saved = put_resp.json()
    assert saved["industry"] == "本地生活"
    assert saved["output_rules"] == ["标题要短", "不要夸大效果"]
    assert saved["forbidden_words"] == ["最强", "绝对"]
    assert saved["knowledge_policy"]["preferred_categories"] == ["产品资料"]

    reset_resp = client.post("/api/v1/guga-agent-config/content_writer/reset", params={"workspace_id": "api-ws"})
    assert reset_resp.status_code == 200
    assert reset_resp.json()["industry"] == "自定义"


def test_prompt_section_contains_agent_settings_before_overrides() -> None:
    agent_config = {
        "name": "销售 Agent",
        "agent_type": "sales_script",
        "industry": "服装",
        "role_prompt": "你是一个资深导购。",
        "style_tags": ["口语化"],
        "output_rules": ["先讲真实场景"],
        "forbidden_words": ["最强"],
        "output_format": "问答格式",
        "knowledge_policy": {"mode": "required", "min_hits": 2, "preferred_categories": ["客户案例"]},
    }
    overrides = [
        {
            "override_id": "ov-1",
            "active": True,
            "config": {"kind": "prompt_append", "extra_instructions": "管理员确认：优先使用售后案例。"},
        }
    ]

    section = build_agent_prompt_section(agent_config, overrides)

    assert "Customer Agent Settings" in section
    assert "销售 Agent" in section
    assert "Industry: 服装" in section
    assert "Knowledge Policy: mode=required, min_hits=2, preferred_categories=客户案例" in section
    assert "active administrator optimization overrides are applied after" in section


def test_writer_prompt_merges_agent_config_then_active_overrides() -> None:
    rules = GugaAccountRules(
        account_dir=Path("."),
        account_profile="账号定位",
        quality_gates="质量门禁",
        voice_profile={"persona": {"brand_name": "测试品牌"}},
        banned_lexicon={"banned": []},
        content_matrix={},
        task_schema={},
        visual_style={},
    )
    writer = GugaWriterService(
        rules,
        agent_config={
            "name": "内容运营 Agent",
            "agent_type": "content_ops",
            "industry": "服装",
            "role_prompt": "你是服装行业内容运营。",
            "style_tags": ["小红书种草"],
            "output_rules": ["标题要短"],
            "forbidden_words": ["最强"],
            "output_format": "标题 + 正文 + 标签",
            "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["产品资料"]},
        },
        optimization_overrides=[
            {"config": {"kind": "prompt_append", "extra_instructions": "管理员确认：避免绝对化表达。"}}
        ],
    )

    prompt = writer._build_article_prompt({"title": "测试选题"}, "{}")

    assert "Customer Agent Settings" in prompt
    assert "Industry: 服装" in prompt
    assert "管理员确认：避免绝对化表达。" in prompt
    assert prompt.index("Customer Agent Settings") < prompt.index("Optimization Overrides")



def _demo_agent_config() -> dict:
    return {
        "agent_id": "content_writer",
        "workspace_id": "default",
        "preset_id": "",
        "preset_name": "",
        "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
        "agent_type": "content_ops",
        "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
        "role_prompt": "\u4f60\u662f\u4e00\u4e2a\u4e13\u4e1a\u7535\u5546\u5185\u5bb9\u8fd0\u8425\u52a9\u624b\uff0c\u64c5\u957f\u57fa\u4e8e\u4f01\u4e1a\u8d44\u6599\u751f\u6210\u7b26\u5408\u54c1\u724c\u8c03\u6027\u548c\u5e73\u53f0\u8bed\u5883\u7684\u5185\u5bb9\u3002",
        "style_tags": ["\u8f7b\u5962", "\u901a\u52e4", "\u771f\u5b9e\u8bd5\u7a7f"],
        "output_rules": ["\u907f\u514d\u5938\u5f20\u4fc3\u9500", "\u7a81\u51fa\u9762\u6599\u7ec6\u8282\u548c\u901a\u52e4\u642d\u914d"],
        "forbidden_words": ["\u5168\u7f51\u6700\u4f4e", "\u66b4\u7626\u795e\u5668", "\u7edd\u5bf9\u663e\u7626"],
        "output_format": "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e",
        "text_prompt_chars": 0,
        "cover_prompt_chars": 0,
        "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["\u4ea7\u54c1\u8d44\u6599"]},
        "visual_rules": {
            "style_tags": [],
            "elements": [],
            "cover_text_rules": [],
            "negative_rules": [],
            "prompt_extra": "",
        },
        "version": 3,
        "updated_at": "2026-06-28T00:00:00+08:00",
    }


def test_agent_prompt_summary_and_snapshot_are_safe_and_complete() -> None:
    config = _demo_agent_config()

    summary = build_agent_prompt_summary(config)
    snapshot = agent_config_snapshot(config)

    assert "Customer Agent Settings Summary" in summary
    assert "\u9ad8\u7aef\u5973\u88c5\u7535\u5546" in summary
    assert "\u8f7b\u5962" in summary
    assert "\u907f\u514d\u5938\u5f20\u4fc3\u9500" in summary
    assert "\u5168\u7f51\u6700\u4f4e" in summary
    assert "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e" in summary
    assert snapshot == {
        "agent_id": "content_writer",
        "workspace_id": "default",
        "preset_id": "",
        "preset_name": "",
        "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
        "agent_type": "content_ops",
        "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
        "style_tags": ["\u8f7b\u5962", "\u901a\u52e4", "\u771f\u5b9e\u8bd5\u7a7f"],
        "output_rules": ["\u907f\u514d\u5938\u5f20\u4fc3\u9500", "\u7a81\u51fa\u9762\u6599\u7ec6\u8282\u548c\u901a\u52e4\u642d\u914d"],
        "forbidden_words": ["\u5168\u7f51\u6700\u4f4e", "\u66b4\u7626\u795e\u5668", "\u7edd\u5bf9\u663e\u7626"],
        "output_format": "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e",
        "text_prompt_chars": 0,
        "cover_prompt_chars": 0,
        "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["\u4ea7\u54c1\u8d44\u6599"]},
        "visual_rules": {
            "style_tags": [],
            "elements": [],
            "cover_text_rules": [],
            "negative_rules": [],
            "prompt_extra": "",
        },
        "version": 3,
        "updated_at": "2026-06-28T00:00:00+08:00",
    }


def test_platform_prompt_uses_agent_settings_before_overrides() -> None:
    rules = GugaAccountRules(
        account_dir=Path("."),
        account_profile="account profile",
        quality_gates="quality gates",
        voice_profile={"persona": {"brand_name": "test brand"}},
        banned_lexicon={"banned": []},
        content_matrix={},
        task_schema={},
        visual_style={},
    )
    writer = GugaWriterService(
        rules,
        agent_config=_demo_agent_config(),
        optimization_overrides=[
            {"config": {"kind": "prompt_append", "extra_instructions": "\u7ba1\u7406\u5458\u786e\u8ba4\uff1a\u7ee7\u7eed\u4fdd\u6301\u514b\u5236\u8868\u8fbe\u3002"}}
        ],
    )

    prompt = writer._build_platform_prompt("xiaohongshu", "main article", {"title": "\u901a\u52e4\u7a7f\u642d"})

    assert "Customer Agent Settings" in prompt
    assert "\u9ad8\u7aef\u5973\u88c5\u7535\u5546" in prompt
    assert "\u5168\u7f51\u6700\u4f4e" in prompt
    assert "\u907f\u514d\u5938\u5f20\u4fc3\u9500" in prompt
    assert "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e" in prompt
    assert "Platform rewrite must also follow" in prompt
    assert "\u7ba1\u7406\u5458\u786e\u8ba4\uff1a\u7ee7\u7eed\u4fdd\u6301\u514b\u5236\u8868\u8fbe\u3002" in prompt
    assert prompt.index("Customer Agent Settings") < prompt.index("Optimization Overrides")



def test_visual_rules_normalize_save_reset_and_legacy_config(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")

    default_config = get_agent_config(DEFAULT_AGENT_ID, "visual-default", store=store)
    assert default_config["visual_rules"] == {
        "style_tags": [],
        "elements": [],
        "cover_text_rules": [],
        "negative_rules": [],
        "prompt_extra": "",
    }

    saved = save_agent_config(
        DEFAULT_AGENT_ID,
        {
            "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
            "visual_rules": {
                "style_tags": "\u8f7b\u5962, \u901a\u52e4\n\u5e72\u51c0\u9ad8\u7ea7",
                "elements": "\u6a21\u7279\u8bd5\u7a7f\uff0c\u9762\u6599\u7ec6\u8282\n\u529e\u516c\u5ba4\u573a\u666f",
                "cover_text_rules": "\u6807\u9898 8-12 \u4e2a\u5b57\n\u907f\u514d\u5938\u5f20\u4fc3\u9500",
                "negative_rules": "\u4f4e\u4ef7\u4fc3\u9500\u611f, \u5938\u5f20\u5bf9\u6bd4\u56fe",
                "prompt_extra": "\u753b\u9762\u8981\u50cf\u9ad8\u7aef\u54c1\u724c lookbook\uff0c\u4e0d\u8981\u50cf\u76f4\u64ad\u95f4\u4fc3\u9500\u56fe",
            },
        },
        "visual-ws",
        store=store,
    )

    assert saved["visual_rules"]["style_tags"] == ["\u8f7b\u5962", "\u901a\u52e4", "\u5e72\u51c0\u9ad8\u7ea7"]
    assert saved["visual_rules"]["elements"] == ["\u6a21\u7279\u8bd5\u7a7f", "\u9762\u6599\u7ec6\u8282", "\u529e\u516c\u5ba4\u573a\u666f"]
    assert saved["visual_rules"]["cover_text_rules"] == ["\u6807\u9898 8-12 \u4e2a\u5b57", "\u907f\u514d\u5938\u5f20\u4fc3\u9500"]
    assert saved["visual_rules"]["negative_rules"] == ["\u4f4e\u4ef7\u4fc3\u9500\u611f", "\u5938\u5f20\u5bf9\u6bd4\u56fe"]
    assert saved["visual_rules"]["prompt_extra"] == "\u753b\u9762\u8981\u50cf\u9ad8\u7aef\u54c1\u724c lookbook\uff0c\u4e0d\u8981\u50cf\u76f4\u64ad\u95f4\u4fc3\u9500\u56fe"

    loaded = get_agent_config(DEFAULT_AGENT_ID, "visual-ws", store=store)
    assert loaded["visual_rules"] == saved["visual_rules"]

    snapshot = agent_config_snapshot({**loaded, "api_key": "sk-test", "secret": "x", "token": "y"})
    assert snapshot["visual_rules"]["style_tags"] == ["\u8f7b\u5962", "\u901a\u52e4", "\u5e72\u51c0\u9ad8\u7ea7"]
    serialized = str(snapshot)
    assert "sk-test" not in serialized
    assert "secret" not in serialized.lower()
    assert "token" not in serialized.lower()

    reset = reset_agent_config(DEFAULT_AGENT_ID, "visual-ws", store=store)
    assert reset["visual_rules"] == default_config["visual_rules"]

    legacy = save_agent_config(DEFAULT_AGENT_ID, {"industry": "\u6559\u80b2"}, "legacy-ws", store=store)
    assert legacy["visual_rules"] == default_config["visual_rules"]


def test_text_and_cover_prompts_default_save_and_legacy_compat(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")

    default_config = get_agent_config(DEFAULT_AGENT_ID, "prompt-default", store=store)
    assert "角色设定" in default_config["text_prompt"]
    assert "封面生成原则" in default_config["cover_prompt"]

    saved = save_agent_config(
        DEFAULT_AGENT_ID,
        {
            "text_prompt": "角色设定：服务高端女装电商\n禁用表达：全网最低",
            "cover_prompt": "封面生成原则：请先完整阅读文章或原始素材\n封面不是固定模板",
        },
        "prompt-ws",
        store=store,
    )
    assert saved["text_prompt"] == "角色设定：服务高端女装电商\n禁用表达：全网最低"
    assert saved["cover_prompt"] == "封面生成原则：请先完整阅读文章或原始素材\n封面不是固定模板"

    legacy_path = store._config_path("legacy-prompt-ws", DEFAULT_AGENT_ID)
    legacy_path.parent.mkdir(parents=True, exist_ok=True)
    legacy_path.write_text(
        """
{
  "agent_id": "content_writer",
  "workspace_id": "legacy-prompt-ws",
  "name": "旧配置 Agent",
  "agent_type": "content_ops",
  "industry": "高端女装电商",
  "role_prompt": "你是高端女装内容运营。",
  "style_tags": ["轻奢", "通勤"],
  "output_rules": ["避免夸张促销"],
  "forbidden_words": ["全网最低"],
  "output_format": "标题 + 正文 + 标签",
  "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": []},
  "visual_rules": {
    "style_tags": ["轻奢"],
    "elements": ["面料细节"],
    "cover_text_rules": ["标题 8-12 个字"],
    "negative_rules": ["低价促销感"],
    "prompt_extra": "像高端品牌 lookbook"
  },
  "version": 1,
  "updated_at": "2026-06-28T00:00:00+00:00"
}
""".strip(),
        encoding="utf-8",
    )
    legacy = get_agent_config(DEFAULT_AGENT_ID, "legacy-prompt-ws", store=store)
    assert "你是高端女装内容运营" in legacy["text_prompt"]
    assert "全网最低" in legacy["text_prompt"]
    assert "请先完整阅读文章或原始素材" in legacy["cover_prompt"]
    assert "封面不是固定模板" in legacy["cover_prompt"]
    assert "像高端品牌 lookbook" in legacy["cover_prompt"]


def test_agent_presets_list_get_apply_and_workspace_isolation(tmp_path: Path) -> None:
    store = AgentConfigStore(tmp_path / "agent_config")

    presets = list_agent_presets()
    preset_ids = {preset["preset_id"] for preset in presets}

    assert {"guga_ai_content_ops", "business_operator", "ecommerce_content_ops", "custom_content_ops"} <= preset_ids
    assert get_agent_preset("business_operator")["preset_name"] == "商业操盘运营"
    guga_cover_prompt = get_agent_preset("guga_ai_content_ops")["cover_prompt"]
    assert "{{原始素材}}" in guga_cover_prompt
    assert "优先使用用户原始输入素材" in guga_cover_prompt
    assert "不要默认把生成后的完整长文当作生图上下文" in guga_cover_prompt
    assert "封面不是固定模板" in guga_cover_prompt
    assert "不要为了套模板强行加入 AI 工作流" in guga_cover_prompt
    assert "只保留一个醒目的中文标题" in guga_cover_prompt
    assert "不要做流程图" in guga_cover_prompt
    assert "不要做步骤说明图" in guga_cover_prompt
    assert "可以在文章适合时使用 AI 工作流" not in guga_cover_prompt
    assert "内容看板、资料卡片、审稿台、发布包等元素" not in guga_cover_prompt

    business_cover_prompt = get_agent_preset("business_operator")["cover_prompt"]
    assert "{{原始素材}}" in business_cover_prompt
    assert "视频转写" in business_cover_prompt
    assert "商业判断" in business_cover_prompt
    assert "不要为了模板强行加入老板办公场景" in business_cover_prompt
    assert "只保留一个醒目的中文标题" in business_cover_prompt
    assert "不要做流程图" in business_cover_prompt
    assert "不要大段小字" in business_cover_prompt

    ecommerce_cover_prompt = get_agent_preset("ecommerce_content_ops")["cover_prompt"]
    assert "{{原始素材}}" in ecommerce_cover_prompt
    assert "产品资料" in ecommerce_cover_prompt
    assert "购买理由" in ecommerce_cover_prompt
    assert "不要为了模板强行加入模特试穿" in ecommerce_cover_prompt
    assert "只保留一个醒目的中文标题" in ecommerce_cover_prompt
    assert "不要做流程图" in ecommerce_cover_prompt
    assert "不要大段小字" in ecommerce_cover_prompt
    assert get_agent_preset("ecommerce_content_ops")["visual_rules"]["elements"] == []
    assert "{{原始素材}}" in get_agent_preset("custom_content_ops")["cover_prompt"]

    business = apply_agent_preset(DEFAULT_AGENT_ID, "business_operator", "brand-a", store=store)
    guga = apply_agent_preset(DEFAULT_AGENT_ID, "guga_ai_content_ops", "brand-b", store=store)
    ecommerce = apply_agent_preset(DEFAULT_AGENT_ID, "ecommerce_content_ops", "brand-c", store=store)

    assert business["workspace_id"] == "brand-a"
    assert business["preset_id"] == "business_operator"
    assert business["preset_name"] == "商业操盘运营"
    assert "商业操盘运营内容顾问" in business["role_prompt"]
    assert "一夜暴富" in business["forbidden_words"]
    assert business["visual_rules"]["elements"] == []
    assert "不套老板办公室" in business["visual_rules"]["prompt_extra"]
    assert get_agent_config(DEFAULT_AGENT_ID, "brand-a", store=store)["preset_id"] == "business_operator"
    assert get_agent_config(DEFAULT_AGENT_ID, "brand-b", store=store)["preset_id"] == "guga_ai_content_ops"
    assert get_agent_config(DEFAULT_AGENT_ID, "brand-c", store=store)["preset_id"] == "ecommerce_content_ops"
    assert "AI 内容运营顾问" in guga["role_prompt"]
    assert ecommerce["visual_rules"]["elements"] == []
    assert "不套模特试穿" in ecommerce["visual_rules"]["prompt_extra"]

    snapshot = agent_config_snapshot({**business, "api_key": "sk-test", "secret": "x", "token": "y"})
    assert snapshot["preset_id"] == "business_operator"
    assert snapshot["preset_name"] == "商业操盘运营"
    assert "不套老板办公室" in snapshot["visual_rules"]["prompt_extra"]
    serialized = str(snapshot)
    assert "sk-test" not in serialized
    assert "secret" not in serialized.lower()
    assert "token" not in serialized.lower()

    try:
        apply_agent_preset(DEFAULT_AGENT_ID, "missing_preset", "brand-a", store=store)
    except AgentConfigError as exc:
        assert "unknown agent preset" in str(exc)
    else:
        raise AssertionError("missing preset should raise AgentConfigError")


def test_agent_presets_api_list_apply_and_missing(monkeypatch, tmp_path: Path) -> None:
    import app.guga.agent_config as agent_config_module

    store = AgentConfigStore(tmp_path / "agent_config")
    monkeypatch.setattr(agent_config_module, "agent_config_store", store)
    client = TestClient(app)

    list_resp = client.get("/api/v1/guga-agent-config/presets")
    assert list_resp.status_code == 200
    preset_ids = {preset["preset_id"] for preset in list_resp.json()["presets"]}
    assert {"guga_ai_content_ops", "business_operator", "ecommerce_content_ops", "custom_content_ops"} <= preset_ids

    apply_resp = client.post(
        "/api/v1/guga-agent-config/content_writer/apply-preset/business_operator",
        params={"workspace_id": "preset-api-ws"},
    )
    assert apply_resp.status_code == 200
    applied = apply_resp.json()
    assert applied["preset_id"] == "business_operator"
    assert applied["preset_name"] == "商业操盘运营"
    assert "商业操盘运营内容顾问" in applied["role_prompt"]
    assert "商业操盘运营内容顾问" in applied["text_prompt"]
    assert "封面不是固定模板" in applied["cover_prompt"]
    assert applied["visual_rules"]["elements"] == []
    assert "不套老板办公室" in applied["visual_rules"]["prompt_extra"]

    get_resp = client.get("/api/v1/guga-agent-config/content_writer", params={"workspace_id": "preset-api-ws"})
    assert get_resp.status_code == 200
    assert get_resp.json()["preset_id"] == "business_operator"

    missing_resp = client.post(
        "/api/v1/guga-agent-config/content_writer/apply-preset/not_exists",
        params={"workspace_id": "preset-api-ws"},
    )
    assert missing_resp.status_code == 404
