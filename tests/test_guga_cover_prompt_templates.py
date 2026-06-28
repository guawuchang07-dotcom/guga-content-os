import json
import tempfile
import unittest
from pathlib import Path

from app.guga.account_loader import GugaAccountLoader
from app.guga.artifacts import GugaArtifactStore
from app.guga.visual_service import GugaVisualService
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
        self.assertEqual(plan.title_text, "内容系统不是写稿")
        self.assertIn(ARTICLE_FIRST_COVER_PROMPT_POLICY, plan.prompt)
        self.assertIn("原始素材：", plan.prompt)
        self.assertIn("stable AI content systems", plan.prompt)
        self.assertIn("只生成最终封面图", plan.prompt)
        self.assertIn(PRIMARY_COVER_VISUAL_CONSTRAINT, plan.prompt)
        self.assertIn("建议标题：", plan.prompt)
        self.assertIn("标题生成规则：", plan.prompt)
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

    def test_skill_material_uses_summary_cover_title_not_first_process_sentence(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(rules)
            plan = planner.build_cover_plan(
                title=(
                    "将 skill 标准化的一套核心的逻辑，首先我们确定要抽取经验的岗位，"
                    "可能是客服，可能是市场或者是设计师"
                ),
                platform="xiaohongshu",
                content_type="workflow",
                article_text=(
                    "请你根据下面这个内容来写文章：将 skill 标准化的一套核心的逻辑，"
                    "首先我们确定要抽取经验的岗位，抽象其中的高频任务，生成 skill candidate，"
                    "经过 smoke test、低风险真实任务、补丁升级、跨电脑迁移测试，最终将成品 skill 入库，"
                    "放进公司的核心资产。"
                ),
            )

        self.assertEqual(plan.title_text, "岗位经验变成组织资产")
        self.assertIn("建议标题：岗位经验变成组织资产", plan.prompt)
        self.assertNotIn("建议标题：首先我们", plan.prompt)
        self.assertIn("岗位经验", "".join(plan.text_pack["main_title_lines"]))


    def test_cover_prompt_uses_customer_agent_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(
                rules,
                agent_config={
                    "agent_id": "content_writer",
                    "workspace_id": "default",
                    "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
                    "agent_type": "content_ops",
                    "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
                    "role_prompt": "\u4f60\u662f\u4e00\u4e2a\u4e13\u4e1a\u7535\u5546\u5185\u5bb9\u8fd0\u8425\u52a9\u624b\u3002",
                    "style_tags": ["\u8f7b\u5962", "\u901a\u52e4", "\u771f\u5b9e\u8bd5\u7a7f"],
                    "output_rules": ["\u907f\u514d\u5938\u5f20\u4fc3\u9500", "\u7a81\u51fa\u9762\u6599\u7ec6\u8282\u548c\u901a\u52e4\u642d\u914d"],
                    "forbidden_words": ["\u5168\u7f51\u6700\u4f4e", "\u66b4\u7626\u795e\u5668", "\u7edd\u5bf9\u663e\u7626"],
                    "output_format": "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e",
                    "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["\u4ea7\u54c1\u8d44\u6599"]},
                },
            )
            plan = planner.build_cover_plan(
                title="\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d",
                platform="xiaohongshu",
                content_type="fashion",
                article_text="\u54c1\u724c\u5b9a\u4f4d\uff1a\u9ad8\u7aef\u5973\u88c5\u3001\u901a\u52e4\u3001\u8f7b\u5962\u3001\u8d28\u611f\u3002\u5185\u5bb9\u98ce\u683c\uff1a\u771f\u5b9e\u8bd5\u7a7f\u3001\u9762\u6599\u7ec6\u8282\u3001\u901a\u52e4\u642d\u914d\u3002",
            )

        self.assertIn("\u5ba2\u6237 Agent \u8bbe\u7f6e\u53c2\u8003", plan.prompt)
        self.assertIn("\u9ad8\u7aef\u5973\u88c5\u7535\u5546", plan.prompt)
        self.assertIn("\u8f7b\u5962", plan.prompt)
        self.assertIn("\u901a\u52e4", plan.prompt)
        self.assertIn("\u5168\u7f51\u6700\u4f4e", plan.prompt)
        self.assertIn("\u66b4\u7626\u795e\u5668", plan.prompt)
        self.assertIn("\u7edd\u5bf9\u663e\u7626", plan.prompt)
        self.assertIn("\u907f\u514d\u5938\u5f20\u4fc3\u9500", plan.prompt)
        self.assertIn("\u89c6\u89c9\u751f\u6210\u4e5f\u5fc5\u987b\u9075\u5b88\u8fd9\u4e9b\u8fb9\u754c", plan.prompt)



    def test_cover_prompt_uses_customer_visual_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(
                rules,
                agent_config={
                    "agent_id": "content_writer",
                    "workspace_id": "default",
                    "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
                    "agent_type": "content_ops",
                    "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
                    "style_tags": ["\u514b\u5236"],
                    "output_rules": ["\u907f\u514d\u5938\u5f20\u4fc3\u9500"],
                    "forbidden_words": ["\u5168\u7f51\u6700\u4f4e"],
                    "output_format": "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e",
                    "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["\u4ea7\u54c1\u8d44\u6599"]},
                    "visual_rules": {
                        "style_tags": ["\u8f7b\u5962", "\u901a\u52e4", "\u5e72\u51c0\u9ad8\u7ea7", "\u771f\u5b9e\u8bd5\u7a7f"],
                        "elements": ["\u6a21\u7279\u8bd5\u7a7f", "\u9762\u6599\u7ec6\u8282", "\u529e\u516c\u5ba4\u573a\u666f", "\u4ea7\u54c1\u7279\u5199"],
                        "cover_text_rules": ["\u6807\u9898 8-12 \u4e2a\u5b57", "\u907f\u514d\u5938\u5f20\u4fc3\u9500", "\u7a81\u51fa\u901a\u52e4\u573a\u666f"],
                        "negative_rules": ["\u4f4e\u4ef7\u4fc3\u9500\u611f", "\u5927\u7ea2\u5927\u9ec4\u4fc3\u9500\u8d34", "\u5938\u5f20\u5bf9\u6bd4\u56fe", "\u865a\u5047\u6548\u679c\u627f\u8bfa"],
                        "prompt_extra": "\u753b\u9762\u8981\u50cf\u9ad8\u7aef\u54c1\u724c lookbook\uff0c\u4e0d\u8981\u50cf\u76f4\u64ad\u95f4\u4fc3\u9500\u56fe",
                    },
                },
            )
            plan = planner.build_cover_plan(
                title="\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d",
                platform="xiaohongshu",
                content_type="fashion",
                article_text="\u9ad8\u7aef\u5973\u88c5\u3001\u901a\u52e4\u3001\u8f7b\u5962\u3001\u771f\u5b9e\u8bd5\u7a7f\u3002",
                include_persona=False,
            )

        self.assertIn("\u5ba2\u6237\u5c01\u9762\u4e0e\u89c6\u89c9\u89c4\u5219", plan.prompt)
        self.assertIn("\u5c01\u9762\u98ce\u683c\uff1a\u8f7b\u5962\u3001\u901a\u52e4\u3001\u5e72\u51c0\u9ad8\u7ea7\u3001\u771f\u5b9e\u8bd5\u7a7f", plan.prompt)
        self.assertIn("\u753b\u9762\u5143\u7d20\uff1a\u6a21\u7279\u8bd5\u7a7f\u3001\u9762\u6599\u7ec6\u8282\u3001\u529e\u516c\u5ba4\u573a\u666f\u3001\u4ea7\u54c1\u7279\u5199", plan.prompt)
        self.assertIn("\u5c01\u9762\u6587\u5b57\u89c4\u5219\uff1a\u6807\u9898 8-12 \u4e2a\u5b57\u3001\u907f\u514d\u5938\u5f20\u4fc3\u9500\u3001\u7a81\u51fa\u901a\u52e4\u573a\u666f", plan.prompt)
        self.assertIn("\u7981\u6b62\u51fa\u73b0\uff1a\u4f4e\u4ef7\u4fc3\u9500\u611f\u3001\u5927\u7ea2\u5927\u9ec4\u4fc3\u9500\u8d34\u3001\u5938\u5f20\u5bf9\u6bd4\u56fe\u3001\u865a\u5047\u6548\u679c\u627f\u8bfa", plan.prompt)
        self.assertIn("\u753b\u9762\u8981\u50cf\u9ad8\u7aef\u54c1\u724c lookbook\uff0c\u4e0d\u8981\u50cf\u76f4\u64ad\u95f4\u4fc3\u9500\u56fe", plan.prompt)
        self.assertIn("\u5e73\u53f0\u6bd4\u4f8b\u3001\u5b89\u5168\u8fb9\u8ddd\u3001\u5c01\u9762\u53ef\u8bfb\u6027", plan.prompt)

    def test_cover_prompt_uses_customer_cover_prompt_before_visual_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(
                rules,
                agent_config={
                    "agent_id": "content_writer",
                    "workspace_id": "default",
                    "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
                    "agent_type": "content_ops",
                    "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
                    "cover_prompt": (
                        "\u5c01\u9762\u751f\u6210\u539f\u5219\uff1a\u8bf7\u5148\u5b8c\u6574\u9605\u8bfb\u6587\u7ae0\u6216\u539f\u59cb\u7d20\u6750\uff0c"
                        "\u5c01\u9762\u4e0d\u662f\u56fa\u5b9a\u6a21\u677f\uff0c\u4e0d\u8981\u4e3a\u4e86\u5957\u6a21\u677f\u5f3a\u884c\u51fa\u73b0\u6a21\u7279\u8bd5\u7a7f\u3002"
                    ),
                    "visual_rules": {
                        "style_tags": ["\u65e7\u98ce\u683c"],
                        "elements": ["\u65e7\u56fa\u5b9a\u5143\u7d20"],
                        "cover_text_rules": [],
                        "negative_rules": [],
                        "prompt_extra": "\u65e7\u89c6\u89c9\u8865\u5145",
                    },
                },
            )
            plan = planner.build_cover_plan(
                title="\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d",
                platform="xiaohongshu",
                content_type="fashion",
                article_text="\u539f\u59cb\u7d20\u6750\uff1a\u9ad8\u7aef\u5973\u88c5\u3001\u901a\u52e4\u3001\u8f7b\u5962\u3001\u9762\u6599\u7ec6\u8282\u3002",
                include_persona=False,
            )

        self.assertIn("\u5ba2\u6237\u5c01\u9762\u603b\u63d0\u793a\u8bcd", plan.prompt)
        self.assertIn("\u8bf7\u5148\u5b8c\u6574\u9605\u8bfb\u6587\u7ae0\u6216\u539f\u59cb\u7d20\u6750", plan.prompt)
        self.assertIn("\u5c01\u9762\u4e0d\u662f\u56fa\u5b9a\u6a21\u677f", plan.prompt)
        self.assertIn("\u4e0d\u8981\u4e3a\u4e86\u5957\u6a21\u677f\u5f3a\u884c\u51fa\u73b0\u6a21\u7279\u8bd5\u7a7f", plan.prompt)
        self.assertIn("\u5ba2\u6237\u63d0\u793a\u8bcd\u662f\u98ce\u683c\u504f\u597d\u548c\u8fb9\u754c\uff0c\u4e0d\u662f\u56fa\u5b9a\u6a21\u677f", plan.prompt)
        self.assertIn("\u539f\u59cb\u7d20\u6750\uff1a\u9ad8\u7aef\u5973\u88c5\u3001\u901a\u52e4\u3001\u8f7b\u5962\u3001\u9762\u6599\u7ec6\u8282", plan.prompt)
        self.assertNotIn("\u65e7\u56fa\u5b9a\u5143\u7d20", plan.prompt)

    def test_cover_prompt_replaces_source_material_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(
                rules,
                agent_config={
                    "agent_id": "content_writer",
                    "workspace_id": "default",
                    "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
                    "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
                    "cover_prompt": (
                        "\u5c01\u9762\u751f\u6210\u4efb\u52a1\uff1a\n"
                        "\u8bf7\u6839\u636e\u4e0b\u9762\u7684\u539f\u59cb\u7d20\u6750\u751f\u6210\u5c01\u9762\u3002\n\n"
                        "\u539f\u59cb\u7d20\u6750\uff1a\n"
                        "{{\u539f\u59cb\u7d20\u6750}}\n\n"
                        "\u5c01\u9762\u8981\u6c42\uff1a\u53ea\u4fdd\u7559\u4e00\u4e2a\u9192\u76ee\u7684\u4e2d\u6587\u6807\u9898\u3002"
                    ),
                },
            )

            plan = planner.build_cover_plan(
                title="\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d",
                platform="xiaohongshu",
                content_type="fashion",
                article_text="\u8fd9\u662f\u4e00\u6bb5\u6d4b\u8bd5\u539f\u59cb\u7d20\u6750\uff1a\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d",
                include_persona=False,
            )

        self.assertIn("\u5ba2\u6237\u5c01\u9762\u603b\u63d0\u793a\u8bcd", plan.prompt)
        self.assertIn("\u539f\u59cb\u7d20\u6750\uff1a", plan.prompt)
        self.assertIn("\u8fd9\u662f\u4e00\u6bb5\u6d4b\u8bd5\u539f\u59cb\u7d20\u6750\uff1a\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d", plan.prompt)
        self.assertNotIn("{{\u539f\u59cb\u7d20\u6750}}", plan.prompt)

    def test_cover_prompt_replaces_source_material_aliases(self):
        for placeholder in ("{{\u6587\u6848}}", "{{source_material}}"):
            with self.subTest(placeholder=placeholder):
                with tempfile.TemporaryDirectory() as tmp:
                    rules = self._rules(Path(tmp))
                    planner = GugaVisualPlanner(
                        rules,
                        agent_config={
                            "agent_id": "content_writer",
                            "workspace_id": "default",
                            "cover_prompt": f"\u539f\u59cb\u7d20\u6750\uff1a\n{placeholder}\n\u5c01\u9762\u4e0d\u662f\u56fa\u5b9a\u6a21\u677f\u3002",
                        },
                    )
                    plan = planner.build_cover_plan(
                        title="\u6d4b\u8bd5\u5c01\u9762",
                        platform="xiaohongshu",
                        content_type="workflow",
                        article_text="\u522b\u540d\u5360\u4f4d\u7b26\u539f\u59cb\u7d20\u6750",
                        include_persona=False,
                    )

                self.assertIn("\u522b\u540d\u5360\u4f4d\u7b26\u539f\u59cb\u7d20\u6750", plan.prompt)
                self.assertNotIn(placeholder, plan.prompt)

    def test_cover_prompt_without_placeholder_keeps_automatic_source_material(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(
                rules,
                agent_config={
                    "agent_id": "content_writer",
                    "workspace_id": "default",
                    "cover_prompt": "\u5c01\u9762\u4e0d\u662f\u56fa\u5b9a\u6a21\u677f\uff0c\u53ea\u4fdd\u7559\u4e00\u4e2a\u9192\u76ee\u7684\u4e2d\u6587\u6807\u9898\u3002",
                },
            )
            plan = planner.build_cover_plan(
                title="\u65e7\u914d\u7f6e\u5c01\u9762",
                platform="xiaohongshu",
                content_type="workflow",
                article_text="\u65e0\u5360\u4f4d\u7b26\u65f6\u7684\u771f\u5b9e\u539f\u59cb\u7d20\u6750",
                include_persona=False,
            )

        self.assertIn("\u539f\u59cb\u7d20\u6750\uff1a", plan.prompt)
        self.assertIn("\u65e0\u5360\u4f4d\u7b26\u65f6\u7684\u771f\u5b9e\u539f\u59cb\u7d20\u6750", plan.prompt)

    def test_visual_service_records_agent_snapshot_in_plan_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            service = GugaVisualService(
                rules,
                artifact_store=store,
                agent_config={
                    "agent_id": "content_writer",
                    "workspace_id": "default",
                    "name": "\u5185\u5bb9\u8fd0\u8425 Agent",
                    "agent_type": "content_ops",
                    "industry": "\u9ad8\u7aef\u5973\u88c5\u7535\u5546",
                    "style_tags": ["\u8f7b\u5962", "\u901a\u52e4"],
                    "output_rules": ["\u907f\u514d\u5938\u5f20\u4fc3\u9500"],
                    "forbidden_words": ["\u5168\u7f51\u6700\u4f4e"],
                    "output_format": "\u6807\u9898 + \u6b63\u6587 + \u6807\u7b7e",
                    "knowledge_policy": {"mode": "manual_select", "min_hits": 1, "preferred_categories": ["\u4ea7\u54c1\u8d44\u6599"]},
                    "version": 2,
                    "updated_at": "2026-06-28T00:00:00+08:00",
                },
            )

            import asyncio
            result = asyncio.run(
                service.create_visuals(
                    task_id="task-agent-visual",
                    selected_topic={"id": "topic-1", "title": "\u9ad8\u7aef\u5973\u88c5\u901a\u52e4\u7a7f\u642d"},
                    platforms=["xiaohongshu"],
                    generate_images=False,
                    article_text="\u54c1\u724c\u5b9a\u4f4d\uff1a\u9ad8\u7aef\u5973\u88c5\u3001\u901a\u52e4\u3001\u8f7b\u5962\u3002",
                )
            )
            payload = store.read_json(result.visual_plan_ref)

        self.assertEqual(payload["agent_config"]["industry"], "\u9ad8\u7aef\u5973\u88c5\u7535\u5546")
        self.assertEqual(payload["agent_config"]["version"], 2)
        self.assertIn("\u9ad8\u7aef\u5973\u88c5\u7535\u5546", payload["plans"][0]["prompt"])
        self.assertEqual(result.generated_assets[0]["agent_config"]["industry"], "\u9ad8\u7aef\u5973\u88c5\u7535\u5546")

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
