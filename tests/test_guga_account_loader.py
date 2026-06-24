import json
import tempfile
import unittest
from pathlib import Path

from app.guga.account_loader import GugaAccountLoader, REQUIRED_ACCOUNT_FILES


class GugaAccountLoaderTests(unittest.TestCase):
    def test_loads_rules_and_selects_visual_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            account_dir = Path(tmp)
            self._write_minimal_rules(account_dir)

            rules = GugaAccountLoader(account_dir).load()

        self.assertEqual(rules.brand_name, "咕嘎AI实验室")
        self.assertEqual(rules.persona_reference_path, r"D:\guga-ai-lab\assets\persona\guga_persona_reference.png")
        self.assertEqual(rules.select_cover_style(platform="xiaohongshu"), "social_high_click")
        self.assertEqual(rules.select_cover_style(content_type="workflow"), "premium_infographic")
        self.assertIn("account_profile", rules.to_prompt_context())

    def test_validate_reports_missing_required_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = GugaAccountLoader(tmp).validate()

        self.assertEqual(len(missing), len(REQUIRED_ACCOUNT_FILES))

    def _write_minimal_rules(self, account_dir: Path) -> None:
        (account_dir / "account_profile.md").write_text("profile", encoding="utf-8")
        (account_dir / "quality_gates.md").write_text("quality", encoding="utf-8")
        (account_dir / "voice_profile.json").write_text(
            json.dumps({"persona": {"brand_name": "咕嘎AI实验室"}}, ensure_ascii=False),
            encoding="utf-8",
        )
        for filename in ["banned_lexicon.json", "content_matrix.json", "task_schema.json"]:
            (account_dir / filename).write_text("{}", encoding="utf-8")
        (account_dir / "visual_style.json").write_text(
            json.dumps(
                {
                    "brand": "咕嘎AI实验室",
                    "persona_reference": {
                        "primary_image": r"D:\guga-ai-lab\assets\persona\guga_persona_reference.png"
                    },
                    "cover_style_templates": {
                        "selection_policy": {
                            "default": "premium_infographic",
                            "platform_defaults": {"xiaohongshu": "social_high_click"},
                            "content_type_defaults": {"workflow": "premium_infographic"},
                        }
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()

