import json
import tempfile
import unittest
from pathlib import Path

from app.guga.account_loader import GugaAccountLoader
from app.guga.visual_planner import (
    ARTICLE_FIRST_COVER_PROMPT_POLICY,
    GugaVisualPlanner,
    PRIMARY_COVER_VISUAL_CONSTRAINT,
)


class GugaCoverPromptTemplateTests(unittest.TestCase):
    def test_xiaohongshu_prompt_uses_source_material_cover_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(rules)
            title = "AI content workflow is not just asking a model to write"
            plan = planner.build_cover_plan(
                title=title,
                platform="xiaohongshu",
                content_type="workflow",
                truth_label="pending",
                article_text=(
                    "Full article body: stable AI content systems need topic selection, "
                    "research, drafting, human review, cover planning, platform adaptation, "
                    "and a pre-publish fact gate."
                ),
            )

        self.assertEqual(plan.cover_style, "social_high_click")
        self.assertEqual(plan.aspect_ratio, "3:4")
        self.assertEqual(plan.title_text, title)
        self.assertIn(ARTICLE_FIRST_COVER_PROMPT_POLICY, plan.prompt)
        self.assertIn("原始素材：", plan.prompt)
        self.assertIn("stable AI content systems", plan.prompt)
        self.assertIn("只生成最终封面图", plan.prompt)
        self.assertIn(PRIMARY_COVER_VISUAL_CONSTRAINT, plan.prompt)
        self.assertIn("建议标题：", plan.prompt)
        self.assertIn("平台可用性要求：", plan.prompt)
        self.assertIn("适合小红书笔记封面", plan.prompt)
        self.assertIn("不要生成流程图", plan.prompt)
        self.assertEqual(sorted(plan.text_pack.keys()), ["badge", "main_title_lines", "source_title", "subtitle"])
        self.assertNotIn("Exact text to render:", plan.prompt)
        self.assertNotIn("Use the SOCIAL_HIGH_CLICK template.", plan.prompt)
        self.assertNotIn("Bottom flow strip:", plan.prompt)
        self.assertNotIn("Layout rules from account config", plan.prompt)

    def test_wechat_prompt_uses_article_context_without_old_module_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(rules)
            plan = planner.build_cover_plan(
                title="How AI creators package a local publish-ready draft",
                platform="wechat",
                content_type="workflow",
                truth_label="confirmed",
                article_text=(
                    "WeChat long article: explain how a creator checks facts, adapts copy, "
                    "and prepares a local package before any real publishing."
                ),
            )

        self.assertEqual(plan.cover_style, "premium_infographic")
        self.assertEqual(plan.aspect_ratio, "2.35:1")
        self.assertEqual(plan.text_pack["badge"], "AI WORKFLOW LAB")
        self.assertIn("WeChat long article", plan.prompt)
        self.assertIn(PRIMARY_COVER_VISUAL_CONSTRAINT, plan.prompt)
        self.assertIn("适合公众号文章横版头图", plan.prompt)
        self.assertIn("清晰醒目的中文标题", plan.prompt)
        self.assertIn("不要生成图标横排", plan.prompt)
        self.assertNotIn("PREMIUM_INFOGRAPHIC", plan.prompt)
        self.assertNotIn("Add compact dashboard modules", plan.prompt)
        self.assertNotIn("Exact text to render:", plan.prompt)

    def test_douyin_prompt_blocks_workflow_diagram_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(rules)
            plan = planner.build_cover_plan(
                title="Turn job knowledge into an AI skill",
                platform="douyin",
                content_type="workflow",
                article_text=(
                    "# 把岗位经验变成 AI Skill，普通人最先该跑通哪一步？\n\n"
                    "普通人应该先跑通生成 skill 候选和冒烟测试。"
                ),
            )

        self.assertEqual(plan.aspect_ratio, "9:16")
        self.assertIn("适合抖音图文第一张封面", plan.prompt)
        self.assertIn("大号中文标题", plan.prompt)
        self.assertIn("不要生成环形工作流", plan.prompt)
        self.assertIn("建议标题：", plan.prompt)
        self.assertIn("把岗位经验变成AI", plan.prompt)
        self.assertNotIn("Bottom flow strip:", plan.prompt)

    def _rules(self, account_dir: Path):
        account_dir.mkdir(parents=True, exist_ok=True)
        (account_dir / "account_profile.md").write_text("profile", encoding="utf-8")
        (account_dir / "quality_gates.md").write_text("quality", encoding="utf-8")
        (account_dir / "voice_profile.json").write_text(
            json.dumps({"persona": {"brand_name": "Guga AI Lab"}}, ensure_ascii=False),
            encoding="utf-8",
        )
        for name in ["banned_lexicon.json", "content_matrix.json", "task_schema.json"]:
            (account_dir / name).write_text("{}", encoding="utf-8")
        (account_dir / "visual_style.json").write_text(
            json.dumps(
                {
                    "brand": "Guga AI Lab",
                    "base_prompt": "anime-style Guga mascot",
                    "negative_prompt": "watermark",
                    "persona_reference": {
                        "primary_image": str(account_dir / "guga_persona_reference.png"),
                        "required_for_character_generation": True,
                        "fallback_policy": "fallback",
                    },
                    "cover_style_templates": {
                        "selection_policy": {
                            "default": "premium_infographic",
                            "platform_defaults": {
                                "xiaohongshu": "social_high_click",
                                "wechat": "premium_infographic",
                                "douyin": "social_high_click",
                                "x-twitter": "social_high_click",
                            },
                            "content_type_defaults": {"workflow": "premium_infographic"},
                        },
                        "social_high_click": {
                            "palette": ["Guga blue", "pink accent"],
                            "layout_logic": ["old bottom flow strip", "pill tags"],
                            "text_policy": ["readable title"],
                        },
                        "premium_infographic": {
                            "palette": ["warm off-white", "black ink", "Guga blue"],
                            "layout_logic": ["dashboard cards", "thin lines"],
                            "text_policy": ["sharp headline"],
                        },
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return GugaAccountLoader(account_dir).load()


if __name__ == "__main__":
    unittest.main()
