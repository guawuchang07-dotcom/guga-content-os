import json
import tempfile
import unittest
from pathlib import Path

from app.guga.account_loader import GugaAccountLoader
from app.guga.artifacts import GugaArtifactStore
from app.guga.topic_service import GugaTopicService
from app.guga.visual_planner import GugaVisualPlanner


class GugaArtifactStoreTests(unittest.TestCase):
    def test_writes_and_reads_json_and_markdown_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            json_artifact = store.write_json(task_id="task 1", kind="quality report", data={"status": "PASS"})
            md_artifact = store.write_markdown(task_id="task 1", kind="article", content="# Draft")

            self.assertEqual(store.read_json(json_artifact.ref)["status"], "PASS")
            self.assertEqual(store.read_text(md_artifact.ref), "# Draft")
            self.assertTrue(json_artifact.ref.startswith("artifact://task_1/"))


class GugaTopicAndVisualTests(unittest.TestCase):
    def test_topic_service_generates_scored_cards_from_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            service = GugaTopicService(rules)
            candidates = service.generate_candidates("AI 内容工作流")

        self.assertEqual(len(candidates), 5)
        self.assertTrue(candidates[0]["id"].startswith("topic_1_"))
        self.assertIn(candidates[0]["pillar_id"], {"guga_workflow", "guga_test", "guga_playbook"})
        self.assertIn("score_breakdown", candidates[0])
        self.assertGreaterEqual(candidates[0]["score"], 0)

    def test_topic_service_compacts_long_material_before_title_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            service = GugaTopicService(rules)
            long_input = "Please write from this material: " + (
                "skill standardization needs candidates, validation, install, smoke test, and asset library. " * 80
            )
            candidates = service.generate_candidates(long_input)

        self.assertEqual(len(candidates), 5)
        for candidate in candidates:
            self.assertLessEqual(len(candidate["title"]), 140)
            self.assertNotIn("asset library. skill standardization needs candidates", candidate["title"])

    def test_visual_planner_routes_style_and_requires_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self._rules(Path(tmp))
            planner = GugaVisualPlanner(rules)
            plan = planner.build_cover_plan(
                title="别急全自动",
                platform="xiaohongshu",
                content_type="workflow",
            )

        self.assertEqual(plan.cover_style, "social_high_click")
        self.assertEqual(plan.aspect_ratio, "3:4")
        self.assertTrue(plan.requires_reference_image)
        self.assertIn("别急全自动", plan.prompt)
        self.assertTrue(plan.reference_image.endswith("guga_persona_reference.png"))

    def _rules(self, account_dir: Path):
        (account_dir / "account_profile.md").write_text("profile", encoding="utf-8")
        (account_dir / "quality_gates.md").write_text("quality", encoding="utf-8")
        (account_dir / "voice_profile.json").write_text(
            json.dumps({"persona": {"brand_name": "咕嘎AI实验室"}}, ensure_ascii=False),
            encoding="utf-8",
        )
        (account_dir / "banned_lexicon.json").write_text("{}", encoding="utf-8")
        (account_dir / "task_schema.json").write_text("{}", encoding="utf-8")
        (account_dir / "content_matrix.json").write_text(
            json.dumps(
                {
                    "scoring_formula": {
                        "factors": {
                            "E": {"weight": 0.25},
                            "W": {"weight": 0.25},
                            "R": {"weight": 0.2},
                            "D": {"weight": 0.15},
                            "T": {"weight": 0.15},
                        },
                        "decision": [
                            {"min_score": 85, "action": "立刻做，优先发"},
                            {"min_score": 70, "max_score": 84, "action": "放入本周内容池"},
                            {"max_score": 69, "action": "观察"},
                        ],
                    },
                    "pillars": [
                        {
                            "id": "guga_workflow",
                            "name": "咕嘎工作流",
                            "truth_label_required": "实测",
                            "best_platforms": ["公众号", "X/Twitter"],
                        },
                        {
                            "id": "guga_test",
                            "name": "咕嘎实测",
                            "truth_label_required": "实测",
                            "best_platforms": ["小红书"],
                        },
                        {
                            "id": "guga_playbook",
                            "name": "咕嘎玩法",
                            "truth_label_required": "实测",
                            "best_platforms": ["小红书"],
                        },
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (account_dir / "visual_style.json").write_text(
            json.dumps(
                {
                    "brand": "咕嘎AI实验室",
                    "base_prompt": "anime-style Guga mascot",
                    "negative_prompt": "watermark",
                    "persona_reference": {
                        "primary_image": r"D:\guga-ai-lab\assets\persona\guga_persona_reference.png",
                        "required_for_character_generation": True,
                        "fallback_policy": "fallback",
                    },
                    "cover_style_templates": {
                        "selection_policy": {
                            "default": "premium_infographic",
                            "platform_defaults": {"xiaohongshu": "social_high_click"},
                            "content_type_defaults": {"workflow": "premium_infographic"},
                        },
                        "social_high_click": {
                            "palette": ["Guga blue"],
                            "layout_logic": ["big title"],
                            "text_policy": ["readable title"],
                        },
                        "premium_infographic": {
                            "palette": ["warm off-white"],
                            "layout_logic": ["dashboard cards"],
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
