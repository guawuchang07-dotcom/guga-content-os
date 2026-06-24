r"""Load the Guga AI Lab account rules package from disk.

The old project keeps positioning, voice, banned terms, content pillars, quality
rules, task schema, and visual routing as files under ``D:\guga-ai-lab\account``.
This module treats those files as runtime configuration instead of copying their
contents into prompts or Python constants.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from app.core.config import settings


REQUIRED_ACCOUNT_FILES = {
    "account_profile": "account_profile.md",
    "voice_profile": "voice_profile.json",
    "banned_lexicon": "banned_lexicon.json",
    "content_matrix": "content_matrix.json",
    "quality_gates": "quality_gates.md",
    "task_schema": "task_schema.json",
    "visual_style": "visual_style.json",
}


@dataclass(frozen=True)
class GugaAccountRules:
    """Loaded Guga account configuration."""

    account_dir: Path
    account_profile: str
    quality_gates: str
    voice_profile: dict[str, Any]
    banned_lexicon: dict[str, Any]
    content_matrix: dict[str, Any]
    task_schema: dict[str, Any]
    visual_style: dict[str, Any]

    @property
    def brand_name(self) -> str:
        return str(
            self.voice_profile.get("persona", {}).get("brand_name")
            or self.visual_style.get("brand")
            or "咕嘎AI实验室"
        )

    @property
    def persona_reference_path(self) -> str:
        reference = self.visual_style.get("persona_reference", {})
        return str(reference.get("primary_image") or "")

    def select_cover_style(
        self,
        *,
        platform: str | None = None,
        content_type: str | None = None,
        fallback: str | None = None,
    ) -> str:
        """Select ``social_high_click`` or ``premium_infographic`` from visual rules."""

        templates = self.visual_style.get("cover_style_templates", {})
        policy = templates.get("selection_policy", {})
        style = None
        if platform:
            style = (policy.get("platform_defaults") or {}).get(platform)
        if not style and content_type:
            style = (policy.get("content_type_defaults") or {}).get(content_type)
        if not style:
            style = fallback or policy.get("default") or "premium_infographic"
        return str(style)

    def to_prompt_context(self) -> dict[str, Any]:
        """Return the compact rule refs that writer nodes should inject into prompts."""

        return {
            "brand_name": self.brand_name,
            "account_profile": self.account_profile,
            "voice_profile": self.voice_profile,
            "banned_lexicon": self.banned_lexicon,
            "content_matrix": self.content_matrix,
            "quality_gates": self.quality_gates,
            "visual_style": self.visual_style,
        }


class GugaAccountLoader:
    """Filesystem loader for Guga account rules."""

    def __init__(self, account_dir: str | Path | None = None):
        self.account_dir = Path(account_dir or settings.guga_account_dir)

    def validate(self) -> list[str]:
        """Return missing required file paths as strings."""

        missing = []
        for filename in REQUIRED_ACCOUNT_FILES.values():
            path = self.account_dir / filename
            if not path.exists():
                missing.append(str(path))
        return missing

    def load(self) -> GugaAccountRules:
        missing = self.validate()
        if missing:
            missing_text = ", ".join(missing)
            raise FileNotFoundError(f"Guga account rules package is incomplete: {missing_text}")

        return GugaAccountRules(
            account_dir=self.account_dir,
            account_profile=self._read_text(REQUIRED_ACCOUNT_FILES["account_profile"]),
            quality_gates=self._read_text(REQUIRED_ACCOUNT_FILES["quality_gates"]),
            voice_profile=self._read_json(REQUIRED_ACCOUNT_FILES["voice_profile"]),
            banned_lexicon=self._read_json(REQUIRED_ACCOUNT_FILES["banned_lexicon"]),
            content_matrix=self._read_json(REQUIRED_ACCOUNT_FILES["content_matrix"]),
            task_schema=self._read_json(REQUIRED_ACCOUNT_FILES["task_schema"]),
            visual_style=self._read_json(REQUIRED_ACCOUNT_FILES["visual_style"]),
        )

    def _read_text(self, filename: str) -> str:
        return (self.account_dir / filename).read_text(encoding="utf-8")

    def _read_json(self, filename: str) -> dict[str, Any]:
        data = json.loads(self._read_text(filename))
        if not isinstance(data, Mapping):
            raise ValueError(f"Expected JSON object in {self.account_dir / filename}")
        return dict(data)


def load_guga_account_rules(account_dir: str | Path | None = None) -> GugaAccountRules:
    """Convenience function used by graph nodes and tests."""

    return GugaAccountLoader(account_dir).load()
