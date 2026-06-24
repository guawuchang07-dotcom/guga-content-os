"""Topic candidate generation and deterministic scoring for Guga AI Lab."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from app.guga.account_loader import GugaAccountRules


KEYWORD_HINTS = {
    "guga_test": ["工具", "模型", "插件", "网站", "功能", "测试", "实测", "测评"],
    "guga_playbook": ["玩法", "prompt", "提示词", "生图", "视频", "自动化", "组合"],
    "guga_workflow": ["工作流", "系统", "搭建", "流程", "自动化", "发布包", "质量闸门"],
    "guga_case": ["案例", "账号", "爆款", "增长", "拆解", "复盘", "传播"],
    "guga_risk": ["翻车", "风险", "避坑", "离谱", "争议", "骗局", "夸大"],
}

DEFAULT_CONTENT_TYPES = {
    "guga_test": "tool_test",
    "guga_playbook": "short_note",
    "guga_workflow": "workflow",
    "guga_case": "case_study",
    "guga_risk": "weird_event",
}


@dataclass(frozen=True)
class TopicScore:
    total: int
    breakdown: dict[str, int]
    decision: str
    reasons: list[str]
    risks: list[str]


class GugaTopicService:
    """Build rich topic cards from rough directions or external candidates."""

    def __init__(self, rules: GugaAccountRules):
        self.rules = rules
        self.content_matrix = rules.content_matrix
        self.pillars = self.content_matrix.get("pillars", [])

    def generate_candidates(self, direction: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """Generate deterministic MVP topic cards from a rough direction."""

        direction = direction.strip() or "AI 内容工作流"
        templates = [
            ("{direction}，普通人最先该跑通哪一步？", "从最小可复现步骤切入"),
            ("我把 {direction} 拆成一个可执行工作流", "从输入输出协议和质量闸门切入"),
            ("别急着全自动，{direction} 先检查这 5 个坑", "从风险边界和失败原因切入"),
            ("用咕嘎方法复盘一个 {direction} 案例", "从案例拆解和可复用路径切入"),
            ("拿 {direction} 做一次 30 分钟实测", "从短周期实验结果切入"),
        ]

        candidates = []
        direction = self._compact_direction(direction)
        for index, (template, angle) in enumerate(templates[:limit], start=1):
            title = template.format(direction=direction)
            candidates.append(self.build_candidate(title=title, angle=angle, ordinal=index))
        return candidates

    def build_candidate(
        self,
        *,
        title: str,
        angle: str = "",
        ordinal: int = 1,
        raw: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        pillar = self.select_pillar(f"{title} {angle}")
        truth_label = str(pillar.get("truth_label_required") or "待验证")
        score = self.score_topic(title=title, angle=angle, pillar=pillar)
        content_type = DEFAULT_CONTENT_TYPES.get(str(pillar.get("id")), "short_note")

        return {
            "id": self._candidate_id(title, ordinal),
            "title": title,
            "angle": angle,
            "pillar_id": pillar.get("id", ""),
            "pillar_name": pillar.get("name", ""),
            "truth_label": truth_label,
            "score": score.total,
            "score_breakdown": score.breakdown,
            "decision": score.decision,
            "reasons": score.reasons,
            "risks": score.risks,
            "suggested_platforms": pillar.get("best_platforms", []),
            "content_type": content_type,
            "raw": raw or {},
        }

    def select_pillar(self, text: str) -> dict[str, Any]:
        lowered = text.lower()
        best_pillar = self.pillars[0] if self.pillars else {}
        best_score = -1
        for pillar in self.pillars:
            pillar_id = str(pillar.get("id", ""))
            hints = KEYWORD_HINTS.get(pillar_id, [])
            score = sum(1 for hint in hints if hint.lower() in lowered)
            if score > best_score:
                best_score = score
                best_pillar = pillar
        return dict(best_pillar)

    def score_topic(self, *, title: str, angle: str, pillar: dict[str, Any]) -> TopicScore:
        text = f"{title} {angle}"
        has_experiment = self._has_any(text, ["实测", "跑", "测试", "验证", "30 分钟", "过程"])
        has_workflow = self._has_any(text, ["工作流", "流程", "系统", "自动化", "发布包", "质量闸门"])
        has_reproducible = self._has_any(text, ["普通人", "步骤", "可执行", "怎么", "清单", "最小"])
        has_difference = self._has_any(text, ["拆", "复盘", "坑", "别急", "真正", "咕嘎"])
        has_spread = self._has_any(text, ["翻车", "离谱", "爆款", "案例", "5 个", "最先"])

        breakdown = {
            "E": 85 if has_experiment else 65,
            "W": 88 if has_workflow else 68,
            "R": 86 if has_reproducible else 62,
            "D": 80 if has_difference else 60,
            "T": 78 if has_spread else 58,
        }

        formula = self.content_matrix.get("scoring_formula", {}).get("factors", {})
        weights = {
            factor: float(config.get("weight", 0))
            for factor, config in formula.items()
            if isinstance(config, dict)
        } or {"E": 0.25, "W": 0.25, "R": 0.2, "D": 0.15, "T": 0.15}
        total = round(sum(breakdown[key] * weights.get(key, 0) for key in breakdown))
        decision = self._decision_for_score(total)

        reasons = []
        if has_experiment:
            reasons.append("具备实验或验证角度")
        if has_workflow:
            reasons.append("能接入工作流叙事")
        if has_reproducible:
            reasons.append("适合拆成普通人可执行步骤")
        if not reasons:
            reasons.append("需要补充实测过程或资料来源")

        risks = []
        if "实测" in title and pillar.get("truth_label_required") != "实测":
            risks.append("标题含实测，但内容支柱不一定满足实测证据要求")
        if not has_experiment and pillar.get("truth_label_required") == "实测":
            risks.append("需要补充截图、输入输出或测试日期，否则不能标为实测")
        if self._has_any(text, ["赚钱", "暴富", "必爆", "躺赚"]):
            risks.append("疑似营销或收益夸大表达，需要降调")

        return TopicScore(total=total, breakdown=breakdown, decision=decision, reasons=reasons, risks=risks)

    def _decision_for_score(self, score: int) -> str:
        decisions = self.content_matrix.get("scoring_formula", {}).get("decision", [])
        for rule in decisions:
            min_score = rule.get("min_score")
            max_score = rule.get("max_score")
            if min_score is not None and score < int(min_score):
                continue
            if max_score is not None and score > int(max_score):
                continue
            return str(rule.get("action") or "人工判断")
        return "人工判断"

    def _candidate_id(self, title: str, ordinal: int) -> str:
        digest = hashlib.sha1(title.encode("utf-8")).hexdigest()[:8]
        return f"topic_{ordinal}_{digest}"

    def _compact_direction(self, direction: str, *, max_chars: int = 72) -> str:
        clean = re.sub(r"https?://\S+", "", direction or "")
        clean = re.sub(r"\s+", " ", clean).strip(" \t\r\n:：,，.。")
        for marker in (":", "："):
            if marker in clean:
                prefix, rest = clean.split(marker, 1)
                if len(prefix) <= 40 and len(rest.strip()) >= 20:
                    clean = rest.strip()
                    break

        parts = [part.strip(" \t\r\n:：,，.。") for part in re.split(r"[。！？!?；;\n]+", clean)]
        parts = [part for part in parts if len(part) >= 8]
        if parts:
            signal_terms = ["skill", "ai", "prompt", "workflow"]
            clean = max(
                parts[:6],
                key=lambda part: (
                    any(term in part.lower() for term in signal_terms),
                    min(len(part), max_chars),
                ),
            )

        if len(clean) > max_chars:
            clean = clean[:max_chars].rstrip(" \t\r\n,，、。:：") + "..."
        return clean or "AI content workflow"

    def _has_any(self, text: str, terms: list[str]) -> bool:
        normalized = re.sub(r"\s+", " ", text.lower())
        return any(term.lower() in normalized for term in terms)
