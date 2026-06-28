from pathlib import Path

from app.guga.knowledge_base import KnowledgeBase, UNCATEGORIZED


def test_demo_clothing_material_gets_customer_friendly_category_and_tags(tmp_path: Path) -> None:
    kb = KnowledgeBase(tmp_path / "guga_knowledge")

    doc = kb.create_document(
        title="演示资料：高端女装品牌小红书运营规范",
        content=(
            "品牌定位：高端女装、通勤、轻奢、质感。"
            "目标人群：25-38 岁一二线城市女性。"
            "内容风格：真实试穿、面料细节、通勤搭配、避免夸张促销。"
            "禁用表达：全网最低、暴瘦神器、绝对显瘦。"
            "平台：小红书、抖音。"
        ),
    )

    assert doc["category"] != UNCATEGORIZED
    assert doc["category"] == "产品资料"
    assert {"小红书", "服装", "女装", "轻奢", "通勤", "品牌"}.issubset(set(doc["tags"]))


def test_demo_clothing_material_auto_tags_when_api_sends_empty_tags(tmp_path: Path) -> None:
    kb = KnowledgeBase(tmp_path / "guga_knowledge")

    doc = kb.create_document(
        title="演示资料：高端女装品牌小红书运营规范",
        content="品牌定位：高端女装、通勤、轻奢、质感。平台：小红书、抖音。",
        tags=[],
    )

    assert doc["tags_source"] == "auto"
    assert {"小红书", "女装", "轻奢", "通勤", "品牌"}.issubset(set(doc["tags"]))


def test_demo_search_supports_space_separated_terms(tmp_path: Path) -> None:
    kb = KnowledgeBase(tmp_path / "guga_knowledge")
    kb.create_document(
        title="演示资料：高端女装品牌小红书运营规范",
        content="品牌定位：高端女装、通勤、轻奢、质感。平台：小红书、抖音。",
    )

    hits = kb.search("高端女装 通勤")

    assert len(hits) == 1
    assert hits[0]["source_title"] == "演示资料：高端女装品牌小红书运营规范"
