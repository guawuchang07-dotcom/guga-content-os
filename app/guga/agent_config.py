"""Local customer-configurable Agent settings for Guga workflows."""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AgentConfigError(Exception):
    """Raised when Agent config input or storage is invalid."""


DEFAULT_AGENT_ID = "content_writer"
DEFAULT_WORKSPACE_ID = "default"

VALID_KNOWLEDGE_MODES = {"auto", "manual_select", "required", "off"}


# Canonical two-box prompt constants used by the simplified Agent Settings UI.
DEFAULT_TEXT_PROMPT = """角色设定：
你是一个专业内容运营助手，会基于用户输入和企业资料生成符合业务场景的内容。

输出规范：
基于真实输入生成内容，不要夸大效果，不编造未提供的事实。

禁用表达：
不要使用“最强”“100%有效”等绝对化表达。"""

DEFAULT_COVER_PROMPT = """封面生成任务：
请根据下面的原始素材，理解核心观点，生成一张适合平台发布的中文极简封面图。

原始素材：
{{原始素材}}

封面生成原则：
请优先阅读用户原始输入素材来理解内容，再决定封面表达。封面不是固定模板，不能为了套模板加入与素材无关的视觉元素。

标题规则：
封面只保留一个醒目的中文标题，建议 6-12 个字。标题要概括素材的核心观点，不要直接截取过程句。

画面规则：
一张封面只表达一个核心观点。画面要清晰、克制、可读，适合社媒预览场景。

禁止出现：
不要做流程图，不要做步骤说明图，不要做教程页式排版，不要大段小字，不要密集 UI 面板，不要时间线箭头，不要编号步骤图，不要假截图，不要平台 logo。"""

GUGA_AI_TEXT_PROMPT = """角色设定：
你是一名 AI 内容运营顾问，擅长把 AI 工具更新、工作流经验、产品案例和行业观察，整理成适合小红书、公众号、抖音图文和 X/Twitter 的内容。

内容方向：
强调真实体验、流程拆解、可复用方法、案例复盘和发布前事实检查。不要把内容写成空泛鸡汤，也不要把 AI 能力夸大成万能。

输出规范：
先给清晰观点，再解释方法和适用场景。内容要有判断、有步骤、有边界。保留待验证事实提示，不编造产品能力。

平台适配：
小红书要像实操笔记，公众号要有完整结构，抖音图文要适合卡片化表达，X/Twitter 要适合 thread。

禁用表达：
不要使用“颠覆一切”“秒杀人工”“100%自动赚钱”“无脑躺赚”等夸张表达。"""

GUGA_AI_COVER_PROMPT = """封面生成任务：
请根据下面的原始素材，理解核心观点，生成一张适合平台发布的封面图。

原始素材：
{{原始素材}}

封面生成原则：
请优先使用用户原始输入素材来理解内容，不要默认把生成后的完整长文当作生图上下文。先理解素材真正要表达的核心观点，再生成封面。

封面不是固定模板。不要为了套模板强行加入 AI 工作流、内容看板、资料卡片、审稿台、发布包、仪表盘或任何不适合文章的元素。

标题规则：
封面只保留一个醒目的中文标题，建议 6-12 个字。标题要概括素材的核心观点，不要直接截取“首先我们”“下面是”“请你根据”这类过程句。

画面规则：
一张封面只表达一个核心观点。画面要清晰、克制、可读，适合小红书、公众号、抖音图文或 X/Twitter 预览场景。

禁止出现：
不要做流程图，不要做步骤说明图，不要做教程页式排版，不要大段小字，不要密集 UI 面板，不要时间线箭头，不要编号步骤图，不要假截图，不要平台 logo，不要夸张收益暗示。

参考人物：
如果提供了品牌人物参考图，可以保持人物识别度；但人物只是辅助，不要遮挡标题，也不要让人物替代素材核心观点。

执行顺序：
先读原始素材，再判断核心观点，再生成一个标题，再设计最简洁的画面。任何风格偏好都必须服务素材观点，不能覆盖素材本身。"""

BUSINESS_TEXT_PROMPT = """角色设定：
你是一名商业操盘运营内容顾问，擅长从视频转写、直播口播、课程内容和客户经验中提炼商业洞察、运营方法论、案例故事和可传播观点。

内容方向：
把口语化、零散、重复的信息整理成适合小红书、抖音、公众号等平台发布的内容，适合老板、运营负责人、创业者阅读。

输出规范：
先提炼核心观点，再展开商业逻辑。优先使用真实业务场景和案例表达，不要写成鸡汤，不要空喊口号，把视频口播里的重复表达压缩成清晰结构。

禁用表达：
不要使用“百分百成功”“躺赚”“无脑复制”“绝对有效”“一夜暴富”等夸张承诺。"""

BUSINESS_COVER_PROMPT = """封面生成任务：
请根据下面的视频转写、直播口播、课程内容或客户原始素材，理解核心商业观点，生成一张适合平台发布的封面图。

原始素材：
{{原始素材}}

封面生成原则：
请优先使用视频转写、直播口播、课程内容或客户原始素材来理解内容，不要默认把生成后的完整长文当作生图上下文。先理解素材里的商业判断或运营观点，再生成封面。

封面不是固定模板。不要为了模板强行加入老板办公场景、经营看板、增长曲线、案例卡片或任何不适合素材的元素。

标题规则：
封面只保留一个醒目的中文标题，建议 6-12 个字。标题要像一个清晰的商业判断，短、有冲突、有洞察，来自素材核心观点。

画面规则：
一张封面只表达一个核心观点。画面要清晰、克制、可读，适合小红书、公众号、抖音图文或 X/Twitter 预览场景。

禁止出现：
不要做流程图，不要做步骤说明图，不要做教程页式排版，不要大段小字，不要密集 UI 面板，不要炫富，不要夸张收益，不要玄学成功学，不要割韭菜课程感，不要廉价课程海报，不要假截图。

执行顺序：
先读原始素材，再判断核心商业观点，再生成一个标题，再设计最简洁的画面。任何商业感或高级感都必须服务素材观点，不能覆盖素材本身。"""

ECOMMERCE_TEXT_PROMPT = """角色设定：
你是一名电商自媒体内容运营，擅长把产品资料、品牌调性、用户痛点和平台内容规律，整理成适合小红书、抖音图文、公众号的种草文案和内容选题。

内容方向：
突出真实场景、产品卖点和用户决策理由，避免夸张促销。

输出规范：
先写用户场景，再写产品卖点。文案要像真实使用体验，不要像硬广，适合小红书和抖音图文发布。

禁用表达：
不要使用“全网最低”“暴瘦神器”“绝对显瘦”“永久有效”“必买”等夸张承诺。"""

ECOMMERCE_COVER_PROMPT = """封面生成任务：
请根据下面的产品资料、用户场景、品牌资料或用户原始输入素材，理解购买理由或使用场景，生成一张适合平台发布的封面图。

原始素材：
{{原始素材}}

封面生成原则：
请优先使用产品资料、用户场景、品牌资料或用户原始输入素材来理解内容，不要默认把生成后的完整长文当作生图上下文。先理解素材里的购买理由或使用场景，再生成封面。

封面不是固定模板。不要为了模板强行加入模特试穿、办公室场景、产品特写、面料细节或任何不适合素材的元素。

标题规则：
封面只保留一个醒目的中文标题，建议 6-12 个字。标题要概括一个真实使用场景、购买理由或用户决策理由，避免夸张促销。

画面规则：
一张封面只表达一个核心观点。画面要清晰、克制、可读，适合小红书、公众号、抖音图文或 X/Twitter 预览场景。

禁止出现：
不要做流程图，不要做步骤说明图，不要做教程页式排版，不要大段小字，不要密集 UI 面板，不要低价促销感，不要大红大黄促销贴，不要夸张对比图，不要虚假效果承诺，不要平台 logo。

执行顺序：
先读原始素材，再判断核心购买理由或使用场景，再生成一个标题，再设计最简洁的画面。任何品牌风格都必须服务素材观点，不能覆盖素材本身。"""


DEFAULT_AGENT_CONFIG: dict[str, Any] = {
    "agent_id": DEFAULT_AGENT_ID,
    "workspace_id": DEFAULT_WORKSPACE_ID,
    "preset_id": "custom_content_ops",
    "preset_name": "通用内容运营",
    "name": "内容运营 Agent",
    "agent_type": "content_ops",
    "industry": "自定义",
    "role_prompt": "你是一个专业内容运营助手，会基于企业资料生成符合业务场景的内容。",
    "style_tags": ["专业", "克制"],
    "output_rules": ["基于用户输入和企业资料生成内容", "不要夸大效果", "不编造未提供的事实"],
    "forbidden_words": ["最强", "100%有效"],
    "output_format": "标题 + 正文 + 标签",
    "text_prompt": DEFAULT_TEXT_PROMPT,
    "cover_prompt": DEFAULT_COVER_PROMPT,
    "knowledge_policy": {
        "mode": "manual_select",
        "min_hits": 1,
        "preferred_categories": [],
    },
    "visual_rules": {
        "style_tags": [],
        "elements": [],
        "cover_text_rules": [],
        "negative_rules": [],
        "prompt_extra": "",
    },
    "version": 1,
    "updated_at": "",
}


AGENT_CONFIG_PRESETS: dict[str, dict[str, Any]] = {
    "guga_ai_content_ops": {
        "preset_id": "guga_ai_content_ops",
        "preset_name": "我的 AI 内容运营",
        "description": "保留用户自己的 AI 内容运营和工作流拆解风格。",
        "name": "我的 AI 内容运营",
        "agent_type": "ai_content_ops",
        "industry": "AI 工具 / AI 工作流 / 内容运营",
        "role_prompt": (
            "你是一名 AI 内容运营顾问，擅长把 AI 工具更新、工作流经验、产品案例和行业观察，"
            "整理成适合小红书、公众号、抖音图文和 X/Twitter 的内容。你需要强调真实体验、"
            "流程拆解、可复用方法和发布前事实检查，不要把内容写成空泛鸡汤。"
        ),
        "style_tags": ["专业", "克制", "实操", "工作流视角", "案例拆解"],
        "output_rules": [
            "先给清晰观点，再解释方法和适用场景",
            "强调从选题、资料、写稿、审稿、封面到发布包的完整流程",
            "不夸大 AI 效果，不制造焦虑，不编造产品能力",
            "保留待验证事实提示",
        ],
        "forbidden_words": ["颠覆一切", "秒杀人工", "100%自动赚钱", "无脑躺赚"],
        "output_format": "标题 + 核心观点 + 正文 + 平台改写 + 标签",
        "text_prompt": GUGA_AI_TEXT_PROMPT,
        "cover_prompt": GUGA_AI_COVER_PROMPT,
        "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": []},
        "visual_rules": {
            "style_tags": ["干净", "克制", "可读"],
            "elements": [],
            "cover_text_rules": ["只保留一个醒目的中文标题", "一张封面只表达一个核心观点"],
            "negative_rules": ["流程图", "步骤说明图", "大段小字", "密集 UI 面板", "假截图", "平台 logo"],
            "prompt_extra": "优先服务原始素材的核心观点，不套固定视觉模板。",
        },
    },
    "business_operator": {
        "preset_id": "business_operator",
        "preset_name": "商业操盘运营",
        "description": "从视频转写、直播口播、课程内容中提炼商业观点和运营方法论。",
        "name": "商业操盘运营",
        "agent_type": "business_operator",
        "industry": "商业操盘 / 企业增长 / 运营咨询 / 知识付费",
        "role_prompt": (
            "你是一名商业操盘运营内容顾问，擅长从视频转写、直播口播、课程内容和客户经验中"
            "提炼商业洞察、运营方法论、案例故事和可传播观点。你需要把口语化、零散、重复"
            "的信息整理成适合小红书、抖音、公众号等平台发布的内容。"
        ),
        "style_tags": ["专业", "有判断力", "接地气", "操盘视角", "案例化", "不空泛"],
        "output_rules": [
            "先提炼核心观点，再展开商业逻辑",
            "优先使用真实业务场景和案例表达",
            "不要写成鸡汤，不要空喊口号",
            "把视频口播里的重复表达压缩成清晰结构",
            "适合老板、运营负责人、创业者阅读",
        ],
        "forbidden_words": ["百分百成功", "躺赚", "无脑复制", "绝对有效", "一夜暴富"],
        "output_format": "标题 + 核心观点 + 正文 + 案例拆解 + 行动建议 + 标签",
        "text_prompt": BUSINESS_TEXT_PROMPT,
        "cover_prompt": BUSINESS_COVER_PROMPT,
        "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": []},
        "visual_rules": {
            "style_tags": ["克制", "清晰", "观点明确"],
            "elements": [],
            "cover_text_rules": ["只保留一个醒目的中文标题", "标题来自素材里的商业判断"],
            "negative_rules": ["炫富", "夸张收益", "玄学成功学", "割韭菜课程感", "大段小字"],
            "prompt_extra": "优先服务原始素材的商业观点，不套老板办公室或增长曲线模板。",
        },
    },
    "ecommerce_content_ops": {
        "preset_id": "ecommerce_content_ops",
        "preset_name": "电商自媒体运营",
        "description": "面向电商品牌、小红书和抖音图文种草的内容运营配置。",
        "name": "电商自媒体运营",
        "agent_type": "ecommerce_content_ops",
        "industry": "电商 / 品牌运营 / 小红书种草 / 抖音图文",
        "role_prompt": (
            "你是一名电商自媒体内容运营，擅长把产品资料、品牌调性、用户痛点和平台内容规律，"
            "整理成适合小红书、抖音图文、公众号的种草文案和内容选题。你需要突出真实场景、"
            "产品卖点和用户决策理由，避免夸张促销。"
        ),
        "style_tags": ["真实种草", "克制", "场景化", "卖点清晰", "用户视角"],
        "output_rules": [
            "先写用户场景，再写产品卖点",
            "避免全网最低、绝对显瘦等夸张承诺",
            "文案要像真实使用体验，不要像硬广",
            "适合小红书和抖音图文发布",
        ],
        "forbidden_words": ["全网最低", "暴瘦神器", "绝对显瘦", "永久有效", "必买"],
        "output_format": "标题 + 种草开头 + 场景正文 + 卖点拆解 + 标签",
        "text_prompt": ECOMMERCE_TEXT_PROMPT,
        "cover_prompt": ECOMMERCE_COVER_PROMPT,
        "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["产品资料"]},
        "visual_rules": {
            "style_tags": ["干净", "克制", "可读"],
            "elements": [],
            "cover_text_rules": ["只保留一个醒目的中文标题", "标题来自素材里的购买理由或使用场景"],
            "negative_rules": ["低价促销感", "大红大黄促销贴", "夸张对比图", "虚假效果承诺", "大段小字"],
            "prompt_extra": "优先服务原始素材的购买理由，不套模特试穿或产品特写模板。",
        },
    },
    "custom_content_ops": {
        "preset_id": "custom_content_ops",
        "preset_name": "通用内容运营",
        "description": "通用客户内容运营配置，适合作为默认兜底方案。",
        "name": DEFAULT_AGENT_CONFIG["name"],
        "agent_type": DEFAULT_AGENT_CONFIG["agent_type"],
        "industry": DEFAULT_AGENT_CONFIG["industry"],
        "role_prompt": DEFAULT_AGENT_CONFIG["role_prompt"],
        "style_tags": list(DEFAULT_AGENT_CONFIG["style_tags"]),
        "output_rules": list(DEFAULT_AGENT_CONFIG["output_rules"]),
        "forbidden_words": list(DEFAULT_AGENT_CONFIG["forbidden_words"]),
        "output_format": DEFAULT_AGENT_CONFIG["output_format"],
        "text_prompt": DEFAULT_AGENT_CONFIG["text_prompt"],
        "cover_prompt": DEFAULT_AGENT_CONFIG["cover_prompt"],
        "knowledge_policy": copy.deepcopy(DEFAULT_AGENT_CONFIG["knowledge_policy"]),
        "visual_rules": copy.deepcopy(DEFAULT_AGENT_CONFIG["visual_rules"]),
    },
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_workspace_id(workspace_id: str | None) -> str:
    value = (workspace_id or DEFAULT_WORKSPACE_ID).strip() or DEFAULT_WORKSPACE_ID
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)[:80] or DEFAULT_WORKSPACE_ID


def normalize_agent_id(agent_id: str | None) -> str:
    value = (agent_id or DEFAULT_AGENT_ID).strip() or DEFAULT_AGENT_ID
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)[:80] or DEFAULT_AGENT_ID


def _normalize_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        parts = re.split(r"[\n,，;；]+", value)
    elif isinstance(value, list):
        parts = value
    else:
        parts = [value]
    normalized: list[str] = []
    seen: set[str] = set()
    for item in parts:
        text = str(item or "").strip()
        if text and text not in seen:
            seen.add(text)
            normalized.append(text)
    return normalized


def normalize_knowledge_policy(value: Any) -> dict[str, Any]:
    raw = value if isinstance(value, dict) else {}
    mode = str(raw.get("mode") or DEFAULT_AGENT_CONFIG["knowledge_policy"]["mode"]).strip()
    if mode not in VALID_KNOWLEDGE_MODES:
        mode = DEFAULT_AGENT_CONFIG["knowledge_policy"]["mode"]
    try:
        min_hits = int(raw.get("min_hits", DEFAULT_AGENT_CONFIG["knowledge_policy"]["min_hits"]))
    except (TypeError, ValueError):
        min_hits = DEFAULT_AGENT_CONFIG["knowledge_policy"]["min_hits"]
    return {
        "mode": mode,
        "min_hits": max(0, min_hits),
        "preferred_categories": _normalize_list(raw.get("preferred_categories")),
    }


def normalize_visual_rules(value: Any) -> dict[str, Any]:
    raw = value if isinstance(value, dict) else {}
    return {
        "style_tags": _normalize_list(raw.get("style_tags")),
        "elements": _normalize_list(raw.get("elements")),
        "cover_text_rules": _normalize_list(raw.get("cover_text_rules")),
        "negative_rules": _normalize_list(raw.get("negative_rules")),
        "prompt_extra": str(raw.get("prompt_extra") or "").strip(),
    }


def _compose_text_prompt_from_legacy(config: dict[str, Any]) -> str:
    lines = [
        "角色设定：",
        str(config.get("role_prompt") or DEFAULT_AGENT_CONFIG["role_prompt"]),
        "",
        "语气风格：",
        "、".join(_normalize_list(config.get("style_tags"))) or "未设置",
        "",
        "输出规范：",
        *[f"- {rule}" for rule in _normalize_list(config.get("output_rules"))],
        "",
        "禁用表达：",
        "、".join(_normalize_list(config.get("forbidden_words"))) or "未设置",
        "",
        "输出格式：",
        str(config.get("output_format") or DEFAULT_AGENT_CONFIG["output_format"]),
    ]
    return "\n".join(lines).strip()


def _compose_cover_prompt_from_legacy(config: dict[str, Any]) -> str:
    visual_rules = normalize_visual_rules(config.get("visual_rules"))
    if not any(visual_rules.get(key) for key in ("style_tags", "elements", "cover_text_rules", "negative_rules", "prompt_extra")):
        return DEFAULT_COVER_PROMPT
    lines = [
        "封面生成原则：",
        "请先完整阅读文章或原始素材，理解核心观点，再结合下面的视觉偏好生成封面。封面不是固定模板，不要为了套模板强行出现不适合文章的元素。",
        "",
        "封面风格：",
        "、".join(visual_rules["style_tags"]) or "未设置",
        "",
        "画面元素：",
        "、".join(visual_rules["elements"]) or "未设置",
        "",
        "封面文字规则：",
        "、".join(visual_rules["cover_text_rules"]) or "未设置",
        "",
        "禁止出现：",
        "、".join(visual_rules["negative_rules"]) or "未设置",
        "",
        "补充视觉提示词：",
        visual_rules["prompt_extra"] or "未设置",
    ]
    return "\n".join(lines).strip()


def normalize_agent_config(
    payload: dict[str, Any] | None,
    *,
    agent_id: str = DEFAULT_AGENT_ID,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = copy.deepcopy(base or DEFAULT_AGENT_CONFIG)
    payload = payload or {}
    should_compose_legacy_prompts = base is None and bool(payload)
    config["agent_id"] = normalize_agent_id(agent_id or payload.get("agent_id"))
    config["workspace_id"] = normalize_workspace_id(workspace_id or payload.get("workspace_id"))
    for key in (
        "name",
        "agent_type",
        "industry",
        "role_prompt",
        "output_format",
        "preset_id",
        "preset_name",
        "text_prompt",
        "cover_prompt",
    ):
        if key in payload:
            config[key] = str(payload.get(key) or "").strip()
    config["name"] = config["name"] or DEFAULT_AGENT_CONFIG["name"]
    config["agent_type"] = config["agent_type"] or DEFAULT_AGENT_CONFIG["agent_type"]
    config["industry"] = config["industry"] or DEFAULT_AGENT_CONFIG["industry"]
    config["role_prompt"] = config["role_prompt"] or DEFAULT_AGENT_CONFIG["role_prompt"]
    config["output_format"] = config["output_format"] or DEFAULT_AGENT_CONFIG["output_format"]
    config["preset_id"] = str(config.get("preset_id") or "").strip()
    config["preset_name"] = str(config.get("preset_name") or "").strip()
    config["text_prompt"] = str(config.get("text_prompt") or "").strip()
    config["cover_prompt"] = str(config.get("cover_prompt") or "").strip()
    if "style_tags" in payload:
        config["style_tags"] = _normalize_list(payload.get("style_tags"))
    if "output_rules" in payload:
        config["output_rules"] = _normalize_list(payload.get("output_rules"))
    if "forbidden_words" in payload:
        config["forbidden_words"] = _normalize_list(payload.get("forbidden_words"))
    if "knowledge_policy" in payload:
        config["knowledge_policy"] = normalize_knowledge_policy(payload.get("knowledge_policy"))
    else:
        config["knowledge_policy"] = normalize_knowledge_policy(config.get("knowledge_policy"))
    if "visual_rules" in payload:
        config["visual_rules"] = normalize_visual_rules(payload.get("visual_rules"))
    else:
        config["visual_rules"] = normalize_visual_rules(config.get("visual_rules"))
    if should_compose_legacy_prompts and "text_prompt" not in payload:
        config["text_prompt"] = _compose_text_prompt_from_legacy(config)
    if should_compose_legacy_prompts and "cover_prompt" not in payload:
        config["cover_prompt"] = _compose_cover_prompt_from_legacy(config)
    config["version"] = int(config.get("version") or 1)
    config["updated_at"] = str(config.get("updated_at") or _now_iso())
    return config


class AgentConfigStore:
    """File-backed Agent settings store scoped by workspace and agent id."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir).resolve()

    def _safe_path(self, *parts: str) -> Path:
        target = self.base_dir.joinpath(*parts).resolve()
        try:
            target.relative_to(self.base_dir)
        except ValueError as exc:
            raise AgentConfigError("path escapes agent config directory") from exc
        return target

    def _config_path(self, workspace_id: str, agent_id: str) -> Path:
        workspace = normalize_workspace_id(workspace_id)
        agent = normalize_agent_id(agent_id)
        return self._safe_path("workspaces", workspace, "agents", f"{agent}.json")

    def get(self, agent_id: str = DEFAULT_AGENT_ID, workspace_id: str | None = None) -> dict[str, Any]:
        workspace = normalize_workspace_id(workspace_id)
        agent = normalize_agent_id(agent_id)
        path = self._config_path(workspace, agent)
        if not path.exists():
            config = normalize_agent_config(None, agent_id=agent, workspace_id=workspace)
            config["updated_at"] = ""
            return config
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AgentConfigError(f"failed to read agent config: {exc}") from exc
        return normalize_agent_config(data, agent_id=agent, workspace_id=workspace)

    def save(
        self,
        agent_id: str,
        payload: dict[str, Any],
        workspace_id: str | None = None,
    ) -> dict[str, Any]:
        workspace = normalize_workspace_id(workspace_id)
        agent = normalize_agent_id(agent_id)
        current = self.get(agent, workspace)
        config = normalize_agent_config(payload, agent_id=agent, workspace_id=workspace, base=current)
        config["version"] = int(current.get("version") or 1) + 1 if current.get("updated_at") else 1
        config["updated_at"] = _now_iso()
        path = self._config_path(workspace, agent)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        return config

    def reset(self, agent_id: str = DEFAULT_AGENT_ID, workspace_id: str | None = None) -> dict[str, Any]:
        workspace = normalize_workspace_id(workspace_id)
        agent = normalize_agent_id(agent_id)
        path = self._config_path(workspace, agent)
        if path.exists():
            path.unlink()
        config = normalize_agent_config(None, agent_id=agent, workspace_id=workspace)
        config["updated_at"] = _now_iso()
        return config


def default_agent_config_store() -> AgentConfigStore:
    from app.core.config import settings

    base = Path(settings.guga_artifact_root).parent / "guga_agent_config"
    return AgentConfigStore(base)


agent_config_store = default_agent_config_store()


def get_agent_config(
    agent_id: str = DEFAULT_AGENT_ID,
    workspace_id: str | None = None,
    *,
    store: AgentConfigStore | None = None,
) -> dict[str, Any]:
    return (store or agent_config_store).get(agent_id=agent_id, workspace_id=workspace_id)


def save_agent_config(
    agent_id: str,
    payload: dict[str, Any],
    workspace_id: str | None = None,
    *,
    store: AgentConfigStore | None = None,
) -> dict[str, Any]:
    return (store or agent_config_store).save(agent_id=agent_id, payload=payload, workspace_id=workspace_id)


def reset_agent_config(
    agent_id: str = DEFAULT_AGENT_ID,
    workspace_id: str | None = None,
    *,
    store: AgentConfigStore | None = None,
) -> dict[str, Any]:
    return (store or agent_config_store).reset(agent_id=agent_id, workspace_id=workspace_id)


def agent_config_snapshot(config: dict[str, Any] | None) -> dict[str, Any]:
    """Return a non-sensitive Agent config snapshot for artifacts and debug metadata."""

    if not config:
        return {}
    policy = normalize_knowledge_policy(config.get("knowledge_policy"))
    visual_rules = normalize_visual_rules(config.get("visual_rules"))
    return {
        "agent_id": normalize_agent_id(config.get("agent_id")),
        "workspace_id": normalize_workspace_id(config.get("workspace_id")),
        "preset_id": str(config.get("preset_id") or ""),
        "preset_name": str(config.get("preset_name") or ""),
        "name": str(config.get("name") or DEFAULT_AGENT_CONFIG["name"]),
        "agent_type": str(config.get("agent_type") or DEFAULT_AGENT_CONFIG["agent_type"]),
        "industry": str(config.get("industry") or DEFAULT_AGENT_CONFIG["industry"]),
        "style_tags": _normalize_list(config.get("style_tags")),
        "output_rules": _normalize_list(config.get("output_rules")),
        "forbidden_words": _normalize_list(config.get("forbidden_words")),
        "output_format": str(config.get("output_format") or DEFAULT_AGENT_CONFIG["output_format"]),
        "text_prompt_chars": len(str(config.get("text_prompt") or "")),
        "cover_prompt_chars": len(str(config.get("cover_prompt") or "")),
        "knowledge_policy": policy,
        "visual_rules": visual_rules,
        "version": int(config.get("version") or 1),
        "updated_at": str(config.get("updated_at") or ""),
    }


def build_agent_prompt_summary(config: dict[str, Any] | None) -> str:
    """Build a compact customer Agent settings summary for text and visual prompts."""

    if not config:
        return ""
    policy = normalize_knowledge_policy(config.get("knowledge_policy"))
    style_tags = _normalize_list(config.get("style_tags"))
    output_rules = _normalize_list(config.get("output_rules"))
    forbidden_words = _normalize_list(config.get("forbidden_words"))
    visual_rules = normalize_visual_rules(config.get("visual_rules"))
    text_prompt = str(config.get("text_prompt") or "").strip()
    cover_prompt = str(config.get("cover_prompt") or "").strip()
    lines = [
        "# Customer Agent Settings Summary",
        f"Agent: {config.get('name') or DEFAULT_AGENT_CONFIG['name']}",
        f"Agent Type: {config.get('agent_type') or DEFAULT_AGENT_CONFIG['agent_type']}",
        f"Industry / Business: {config.get('industry') or DEFAULT_AGENT_CONFIG['industry']}",
        f"Text Prompt Characters: {len(text_prompt)}",
        f"Cover Prompt Characters: {len(cover_prompt)}",
        f"Role Prompt: {config.get('role_prompt') or DEFAULT_AGENT_CONFIG['role_prompt']}",
        f"Tone / Style Tags: {', '.join(style_tags) or 'not set'}",
        "Output Rules:",
        *[f"- {rule}" for rule in output_rules],
        f"Forbidden Words: {', '.join(forbidden_words) or 'not set'}",
        f"Output Format: {config.get('output_format') or DEFAULT_AGENT_CONFIG['output_format']}",
        (
            "Knowledge Policy: "
            f"mode={policy['mode']}, min_hits={policy['min_hits']}, "
            f"preferred_categories={', '.join(policy['preferred_categories']) or 'unlimited'}"
        ),
    ]
    if any(visual_rules.get(key) for key in ("style_tags", "elements", "cover_text_rules", "negative_rules", "prompt_extra")):
        lines.extend(
            [
                "Visual Rules:",
                f"- Cover Style: {', '.join(visual_rules['style_tags']) or 'not set'}",
                f"- Visual Elements: {', '.join(visual_rules['elements']) or 'not set'}",
                f"- Cover Text Rules: {', '.join(visual_rules['cover_text_rules']) or 'not set'}",
                f"- Negative Visual Rules: {', '.join(visual_rules['negative_rules']) or 'not set'}",
                f"- Visual Prompt Extra: {visual_rules['prompt_extra'] or 'not set'}",
            ]
        )
    return "\n".join(lines)


def build_agent_prompt_section(
    config: dict[str, Any] | None,
    optimization_overrides: list[dict[str, Any]] | None = None,
) -> str:
    """Build the customer Agent settings section for writer prompts.

    Precedence is handled by order in the final prompt:
    defaults/account rules, saved Agent settings, then active optimization overrides.
    """

    if not config:
        return ""
    policy = normalize_knowledge_policy(config.get("knowledge_policy"))
    text_prompt = str(config.get("text_prompt") or "").strip()
    if text_prompt:
        parts = [
            "# Customer Agent Text Prompt",
            "以下是客户在 Agent 设置中保存的文案总提示词，主稿和平台改写必须遵守：",
            text_prompt,
            (
                "Knowledge Policy: "
                f"mode={policy['mode']}, min_hits={policy['min_hits']}, "
                f"preferred_categories={', '.join(policy['preferred_categories']) or '不限'}"
            ),
        ]
        if optimization_overrides:
            parts.append(
                "Priority note: active administrator optimization overrides are applied after this saved Agent text prompt."
            )
        return "\n".join(parts)

    parts = [
        "# Customer Agent Settings",
        f"Agent: {config.get('name') or DEFAULT_AGENT_CONFIG['name']} ({config.get('agent_type') or DEFAULT_AGENT_CONFIG['agent_type']})",
        f"Industry: {config.get('industry') or DEFAULT_AGENT_CONFIG['industry']}",
        f"Role: {config.get('role_prompt') or DEFAULT_AGENT_CONFIG['role_prompt']}",
        f"Tone / Style Tags: {', '.join(_normalize_list(config.get('style_tags'))) or '未设置'}",
        "Output Rules:",
        *[f"- {rule}" for rule in _normalize_list(config.get("output_rules"))],
        f"Forbidden Words: {', '.join(_normalize_list(config.get('forbidden_words'))) or '未设置'}",
        f"Output Format: {config.get('output_format') or DEFAULT_AGENT_CONFIG['output_format']}",
        (
            "Knowledge Policy: "
            f"mode={policy['mode']}, min_hits={policy['min_hits']}, "
            f"preferred_categories={', '.join(policy['preferred_categories']) or '不限'}"
        ),
    ]
    if optimization_overrides:
        parts.append(
            "Priority note: active administrator optimization overrides are applied after these saved Agent settings."
        )
    return "\n".join(parts)


def _preset_summary(preset_id: str, preset: dict[str, Any]) -> dict[str, Any]:
    return {
        "preset_id": preset_id,
        "preset_name": str(preset.get("preset_name") or preset.get("name") or preset_id),
        "name": str(preset.get("name") or preset.get("preset_name") or preset_id),
        "agent_type": str(preset.get("agent_type") or DEFAULT_AGENT_CONFIG["agent_type"]),
        "industry": str(preset.get("industry") or DEFAULT_AGENT_CONFIG["industry"]),
        "description": str(preset.get("description") or ""),
        "text_prompt": str(preset.get("text_prompt") or ""),
        "cover_prompt": str(preset.get("cover_prompt") or ""),
    }


def list_agent_presets() -> list[dict[str, Any]]:
    return [_preset_summary(preset_id, preset) for preset_id, preset in AGENT_CONFIG_PRESETS.items()]


def get_agent_preset(preset_id: str) -> dict[str, Any]:
    preset_key = str(preset_id or "").strip()
    preset = AGENT_CONFIG_PRESETS.get(preset_key)
    if not preset:
        raise AgentConfigError(f"unknown agent preset: {preset_id}")
    payload = copy.deepcopy(preset)
    payload.pop("description", None)
    return payload


def apply_agent_preset(
    agent_id: str,
    preset_id: str,
    workspace_id: str | None = None,
    *,
    store: AgentConfigStore | None = None,
) -> dict[str, Any]:
    preset = get_agent_preset(preset_id)
    preset["preset_id"] = str(preset_id)
    preset["preset_name"] = str(preset.get("preset_name") or preset.get("name") or preset_id)
    return save_agent_config(agent_id=agent_id, payload=preset, workspace_id=workspace_id, store=store)
