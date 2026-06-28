"""Visual routing and prompt planning for Guga AI Lab covers."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.guga.account_loader import GugaAccountRules
from app.guga.agent_config import build_agent_prompt_summary, normalize_visual_rules


PLATFORM_ASPECT_RATIOS = {
    "xiaohongshu": "3:4",
    "douyin": "9:16",
    "wechat": "2.35:1",
    "x-twitter": "16:9",
    "shipinhao": "9:16",
    "bilibili": "16:9",
}


PLATFORM_COVER_SPECS = {
    "xiaohongshu": {
        "asset_type": "finished 3:4 Xiaohongshu note cover image, ready to publish",
        "canvas": "vertical 3:4 cover, readable as a phone thumbnail",
        "composition": (
            "one strong article-driven key visual with concise Chinese cover text and a recognizable Guga character"
        ),
    },
    "wechat": {
        "asset_type": "finished 2.35:1 WeChat article cover image, ready to publish",
        "canvas": "wide 2.35:1 editorial article header",
        "composition": (
            "wide editorial cover that turns the article thesis into one premium, readable visual idea"
        ),
    },
    "douyin": {
        "asset_type": "finished 9:16 Douyin image-text cover, not a short-video script cover",
        "canvas": "vertical 9:16 image-text post cover with safe margins for mobile UI",
        "composition": (
            "vertical mobile cover with a simple high-impact visual hook and minimal readable title text"
        ),
    },
    "x-twitter": {
        "asset_type": "finished 16:9 X/Twitter thread card image",
        "canvas": "horizontal 16:9 social thread preview card",
        "composition": (
            "horizontal social preview image that expresses the article's main argument without a diagram"
        ),
    },
}


PRIMARY_COVER_VISUAL_CONSTRAINT = "画面只表达一个最核心观点，不要把素材里的所有步骤都画出来。"

ARTICLE_FIRST_COVER_PROMPT_POLICY = (
    "请根据原始素材理解核心观点，生成一张吸人眼球、制作精美的平台封面图。"
    "不要照搬旧模板，不要做流程图，不要做步骤说明图。"
    "封面必须有一个总结型中文标题，不要直接截取原文里的过程句。"
)


PLATFORM_USABILITY_RULES = {
    "xiaohongshu": [
        "封面比例为 3:4，适合小红书笔记封面。",
        "文字只保留一个醒目的中文标题，手机缩略图里也要能看清。",
        "不要生成流程图、环形工作流、密集 UI 面板、时间线箭头、编号步骤图或大段小字。",
    ],
    "wechat": [
        "封面比例为 2.35:1，适合公众号文章横版头图。",
        "必须有一个清晰醒目的中文标题，横版缩略图里也要能看清。",
        "品牌人物可以出现，但不要挡住标题。",
        "不要生成图标横排、箭头流程链、流程说明页、环形流程图、密集仪表盘或看不清的小字。",
    ],
    "douyin": [
        "封面比例为 9:16，适合抖音图文第一张封面。",
        "必须有一个大号中文标题，用户快速划过时也能看清。",
        "画面应该像精致竖版海报，不要像教程页或流程说明页。",
        "不要生成环形工作流、编号步骤循环、很多小图标、UI 面板堆叠或密密麻麻的小标签。",
    ],
    "x-twitter": [
        "封面比例为 16:9，适合 X/Twitter 预览卡片。",
        "只保留一个清晰观点标题，避免小字。",
        "不要生成密集流程地图、微小 UI 面板或多步骤说明图。",
    ],
}


@dataclass(frozen=True)
class CoverTextPack:
    badge: str
    main_title_lines: list[str]
    subtitle: str
    source_title: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "badge": self.badge,
            "main_title_lines": self.main_title_lines,
            "subtitle": self.subtitle,
            "source_title": self.source_title,
        }


@dataclass(frozen=True)
class VisualPlan:
    platform: str
    content_type: str
    cover_style: str
    aspect_ratio: str
    title_text: str
    text_pack: dict[str, Any]
    prompt: str
    reference_image: str
    requires_reference_image: bool
    fallback_policy: str
    style_rules: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "content_type": self.content_type,
            "cover_style": self.cover_style,
            "aspect_ratio": self.aspect_ratio,
            "title_text": self.title_text,
            "text_pack": self.text_pack,
            "prompt": self.prompt,
            "reference_image": self.reference_image,
            "requires_reference_image": self.requires_reference_image,
            "fallback_policy": self.fallback_policy,
            "style_rules": self.style_rules,
        }


class GugaVisualPlanner:
    """Builds detailed Image 2 prompt plans from account visual rules."""

    COVER_PROMPT_SOURCE_PLACEHOLDERS = ("{{原始素材}}", "{{文案}}", "{{文章内容}}", "{{source_material}}")

    def __init__(self, rules: GugaAccountRules, *, agent_config: dict[str, Any] | None = None):
        self.rules = rules
        self.visual_style = rules.visual_style
        self.agent_config = agent_config or {}
        self.agent_prompt_summary = build_agent_prompt_summary(self.agent_config)

    def _cover_prompt_has_source_placeholder(self, cover_prompt: str) -> bool:
        return any(placeholder in cover_prompt for placeholder in self.COVER_PROMPT_SOURCE_PLACEHOLDERS)

    def _render_cover_prompt_template(self, cover_prompt: str, article_context: str) -> str:
        rendered = str(cover_prompt or "")
        for placeholder in self.COVER_PROMPT_SOURCE_PLACEHOLDERS:
            rendered = rendered.replace(placeholder, article_context)
        return rendered.strip()

    def _build_customer_visual_rules_section(self, article_context: str = "") -> str:
        cover_prompt = str(self.agent_config.get("cover_prompt") or "").strip()
        if cover_prompt:
            rendered_cover_prompt = self._render_cover_prompt_template(cover_prompt, article_context)
            return "\n".join(
                [
                    "客户封面总提示词：",
                    rendered_cover_prompt,
                    "",
                    "执行原则：封面必须优先理解原始素材/文章内容，再结合客户封面总提示词；客户提示词是风格偏好和边界，不是固定模板。不要为了套模板强行加入不适合文章的元素。",
                ]
            )
        visual_rules = normalize_visual_rules(self.agent_config.get("visual_rules"))
        if not any(visual_rules.get(key) for key in ("style_tags", "elements", "cover_text_rules", "negative_rules", "prompt_extra")):
            return ""
        lines = ["客户封面与视觉规则："]
        if visual_rules["style_tags"]:
            lines.append(f"- 封面风格：{'、'.join(visual_rules['style_tags'])}")
        if visual_rules["elements"]:
            lines.append(f"- 画面元素：{'、'.join(visual_rules['elements'])}")
        if visual_rules["cover_text_rules"]:
            lines.append(f"- 封面文字规则：{'、'.join(visual_rules['cover_text_rules'])}")
        if visual_rules["negative_rules"]:
            lines.append(f"- 禁止出现：{'、'.join(visual_rules['negative_rules'])}")
        if visual_rules["prompt_extra"]:
            lines.append(f"- 补充视觉提示词：{visual_rules['prompt_extra']}")
        lines.append("这些规则作为客户视觉偏好和边界生效；平台比例、安全边距、封面可读性等基础规则仍然必须遵守。")
        return "\n".join(lines)

    def _build_customer_agent_lines(self, article_context: str = "") -> list[str]:
        cover_prompt = str(self.agent_config.get("cover_prompt") or "").strip()
        if cover_prompt:
            return [
                "客户 Agent 设置参考：",
                f"Agent: {self.agent_config.get('name') or '内容运营 Agent'}",
                f"Industry / Business: {self.agent_config.get('industry') or '未设置'}",
                self._build_customer_visual_rules_section(article_context),
                "",
            ]
        if self.agent_prompt_summary:
            return [
                "\u5ba2\u6237 Agent \u8bbe\u7f6e\u53c2\u8003\uff1a",
                self.agent_prompt_summary,
                "\u89c6\u89c9\u751f\u6210\u4e5f\u5fc5\u987b\u9075\u5b88\u8fd9\u4e9b\u8fb9\u754c\uff1a\u5c01\u9762\u6587\u5b57\u548c\u753b\u9762\u90fd\u4e0d\u8981\u6697\u793a\u7981\u7528\u8868\u8fbe\uff1b\u98ce\u683c\u3001\u884c\u4e1a\u548c\u5185\u5bb9\u89c4\u5219\u8981\u4e0e\u5ba2\u6237\u8bbe\u7f6e\u4e00\u81f4\u3002",
                self._build_customer_visual_rules_section(article_context),
                "",
            ]
        return []

    def build_cover_plan(
        self,
        *,
        title: str,
        platform: str,
        content_type: str,
        subtitle: str = "",
        truth_label: str = "",
        include_persona: bool = True,
        article_text: str = "",
    ) -> VisualPlan:
        cover_style = self.rules.select_cover_style(platform=platform, content_type=content_type)
        templates = self.visual_style.get("cover_style_templates", {})
        style_rules = dict(templates.get(cover_style, {}))
        stored_style_rules = {
            "prompt_policy": "source_material_minimal_cn_cover_prompt",
            "note": "封面提示词使用原始输入素材和中文极简约束，不再发送旧版固定排版模板。",
        }
        persona = self.visual_style.get("persona_reference", {})
        reference_image = str(persona.get("primary_image") or "")
        requires_reference = bool(include_persona and persona.get("required_for_character_generation"))
        aspect_ratio = PLATFORM_ASPECT_RATIOS.get(platform, "3:4")
        article_context = str(article_text or "").strip()
        cover_title = self._cover_title_from_article(article_context, fallback=title)
        text_pack = self._build_text_pack(
            title=cover_title,
            platform=platform,
            content_type=content_type,
            cover_style=cover_style,
            subtitle=subtitle,
            truth_label=truth_label,
        )

        prompt = self._build_prompt(
            title=cover_title,
            article_text=article_text,
            text_pack=text_pack,
            platform=platform,
            cover_style=cover_style,
            style_rules=style_rules,
            aspect_ratio=aspect_ratio,
            include_persona=include_persona,
        )

        return VisualPlan(
            platform=platform,
            content_type=content_type,
            cover_style=cover_style,
            aspect_ratio=aspect_ratio,
            title_text=cover_title,
            text_pack=text_pack.to_dict(),
            prompt=prompt,
            reference_image=reference_image if include_persona else "",
            requires_reference_image=requires_reference,
            fallback_policy=str(persona.get("fallback_policy") or ""),
            style_rules=stored_style_rules,
        )

    def _build_prompt(
        self,
        *,
        title: str,
        article_text: str,
        text_pack: CoverTextPack,
        platform: str,
        cover_style: str,
        style_rules: dict[str, Any],
        aspect_ratio: str,
        include_persona: bool,
    ) -> str:
        base_prompt = (
            self.visual_style.get("base_prompt", "")
            if include_persona
            else "clean AI workflow editorial cover, no mascot character"
        )
        negative_prompt = "水印、logo、假截图、看不清的字、脸部变形、多余手指、模糊字体"
        spec = PLATFORM_COVER_SPECS.get(platform, PLATFORM_COVER_SPECS["xiaohongshu"])
        article_context = str(article_text or "").strip()
        if not article_context:
            article_context = f"只有一个主题标题可参考：{title}"
        suggested_title = self._cover_title_from_article(article_context, fallback=title)
        usability_rules = PLATFORM_USABILITY_RULES.get(platform, PLATFORM_USABILITY_RULES["xiaohongshu"])
        cover_prompt = str(self.agent_config.get("cover_prompt") or "").strip()
        customer_cover_prompt_has_source = self._cover_prompt_has_source_placeholder(cover_prompt)

        lines = [
            "用途：公众号/小红书/抖音图文封面",
            f"平台：{platform}",
            f"比例：{aspect_ratio}",
            f"画布说明：{spec['canvas']}",
            "输入图片：如提供品牌人物参考图，保持人物身份和主要特征一致。" if include_persona else "输入图片：无，直接生成非人物封面。",
            "",
            "任务：",
            ARTICLE_FIRST_COVER_PROMPT_POLICY,
            f"建议标题：{suggested_title}",
            "标题生成规则：请先完整理解原始素材，再概括一个 6-12 个汉字的封面标题。",
            "不要使用“首先我们”“下面是”“请你根据”这类过程句做标题。",
            "如果你判断有更强的标题，可以使用更强的总结型标题，但必须清晰表达文章核心观点。",
            "",
            *(["原始素材：", article_context, ""] if not customer_cover_prompt_has_source else []),
            "平台可用性要求：",
            *[f"- {rule}" for rule in usability_rules],
            "",
            *self._build_customer_agent_lines(article_context),
            "封面要求：",
            "- 画面只表达一个核心观点，不要把原始素材里的流程、步骤全部画出来。",
            "- 不要生成大段小字，不要生成教程页式排版。",
            f"- {PRIMARY_COVER_VISUAL_CONSTRAINT}",
            "",
            "人物与品牌：",
            f"{base_prompt}",
            "保持品牌人物识别度和品牌一致性。如果提供了参考图，请尽量保留同一人物身份。",
            "",
            "风格：",
            "精致 2D 动漫编辑封面，线条干净，质感高级，适合直接用于社媒封面。",
            "",
            "氛围：",
            "明亮、清爽、有科技感，但不要变成流程图或信息图。",
            "",
            "配色：",
            "白色、浅蓝、钴蓝、深色文字，小面积黄色点缀。",
            "",
            "硬约束：",
            "- 只生成最终封面图，不要后期再叠字。",
            "- 严格遵守平台比例。",
            "- 不要平台 logo，不要假截图，不要真实发布元素。",
            "",
            f"{negative_prompt}",
            "不要换人物身份，不要做纯企鹅吉祥物，不要做成人真人风，不要做 3D 塑料感，不要做赛博朋克，不要做重紫色，不要乱加文字，不要做模糊字体，不要做夸张收益暗示。",
        ]
        return "\n".join(line for line in lines if line.strip())

    def _build_text_pack(
        self,
        *,
        title: str,
        platform: str,
        content_type: str,
        cover_style: str,
        subtitle: str,
        truth_label: str,
    ) -> CoverTextPack:
        cleaned = self._clean_title(title)
        inferred_lines = self._infer_main_title_lines(cleaned, content_type=content_type)

        if platform == "wechat" or cover_style == "premium_infographic":
            return CoverTextPack(
                badge="AI WORKFLOW LAB",
                main_title_lines=inferred_lines,
                subtitle=subtitle or "从素材输入到发布前事实检查",
                source_title=cleaned,
            )

        if platform == "douyin":
            return CoverTextPack(
                badge="图文版",
                main_title_lines=inferred_lines,
                subtitle=subtitle or "3秒看懂内容生产流程",
                source_title=cleaned,
            )

        if platform == "x-twitter":
            return CoverTextPack(
                badge="THREAD MAP",
                main_title_lines=inferred_lines,
                subtitle=subtitle or "One workflow, multi-platform drafts",
                source_title=cleaned,
            )

        return CoverTextPack(
            badge="实验笔记",
            main_title_lines=inferred_lines,
            subtitle=subtitle or "选题·资料·审稿·发布包",
            source_title=cleaned,
        )

    def _clean_title(self, title: str) -> str:
        cleaned = re.sub(r"\s+", " ", str(title or "")).strip()
        cleaned = re.sub(r"^[#*\-：:，,\s]+", "", cleaned)
        cleaned = cleaned.replace("“", "").replace("”", "")
        return cleaned or "AI内容工作流"

    def _cover_title_from_article(self, article_text: str, *, fallback: str) -> str:
        source = str(article_text or "").strip() or str(fallback or "").strip()
        for line in source.splitlines():
            cleaned = line.strip()
            if not cleaned:
                continue
            if cleaned.startswith("#"):
                cleaned = cleaned.lstrip("#").strip()
                if cleaned:
                    compact = self._compact_title_candidate(cleaned)[:18]
                    if compact:
                        return compact

        normalized_source = re.sub(r"\s+", "", source).lower()
        if normalized_source:
            keyword_title = self._keyword_cover_title(normalized_source)
            if keyword_title:
                return keyword_title

        return self._compact_title_candidate(fallback)[:18]

    def _keyword_cover_title(self, normalized_source: str) -> str:
        if "skill" in normalized_source and any(word in normalized_source for word in ["岗位", "高频任务", "组织资产", "经验"]):
            if "组织资产" in normalized_source or "入库" in normalized_source or "迁移" in normalized_source:
                return "岗位经验变成组织资产"
            return "把经验封装成Skill"
        if "自媒体" in normalized_source and any(word in normalized_source for word in ["工作流", "内容系统", "多平台", "发布前"]):
            return "AI自媒体不是写稿"
        if ("content" in normalized_source and "workflow" in normalized_source) or "contentsystems" in normalized_source:
            return "内容系统不是写稿"
        if "prompt" in normalized_source and any(word in normalized_source for word in ["流程", "工作流", "workflow"]):
            return "别只靠Prompt"
        if "封面" in normalized_source and any(word in normalized_source for word in ["提示词", "生图", "图片"]):
            return "封面提示词升级"
        if any(word in normalized_source for word in ["事实确认", "事实检查", "factgate", "claim"]):
            return "发布前先过事实关"
        return ""

    def _infer_main_title_lines(self, title: str, *, content_type: str) -> list[str]:
        lowered = title.lower()
        if "自媒体" in title and ("工作流" in title or "流程" in title):
            return ["AI自媒体", "不是写稿"]
        if "工作流" in title or "流程" in title:
            return ["AI工作流", "可复用"]
        if "封面" in title or "生图" in title or "提示词" in title:
            return ["封面提示词", "重新升级"]
        if "审稿" in title or "审核" in title:
            return ["内容审稿", "有证据"]

        candidate = self._compact_title_candidate(title)
        if len(candidate) <= 8:
            return [candidate]
        return [candidate[:8], candidate[8:16].strip() or "看这一步"]

    def _compact_title_candidate(self, title: str) -> str:
        parts = [part.strip() for part in re.split(r"[，,。！？!?：:；;、\n]", title) if part.strip()]
        for part in parts:
            normalized = re.sub(
                r"^(我想写一篇关于|请把这个观点改写成|很多人以为|请你根据下面这个内容来写文章|首先我们|下面是)",
                "",
                part,
            ).strip()
            normalized = normalized.replace(" ", "")
            if normalized.startswith("确定要") or normalized.startswith("要确定"):
                continue
            if 4 <= len(normalized) <= 16:
                return normalized
        return title.replace(" ", "")[:16] or "AI内容工作流"
