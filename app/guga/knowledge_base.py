"""
客户私有知识库底座服务
第一版：本地文件存储 + 关键词检索，不接 embedding。
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class KnowledgeBaseError(Exception):
    """知识库基础异常"""


# --------------------------------------------------
# 本地规则分类与打标签（不调模型、不用 embedding）
# --------------------------------------------------
# 分类规则：按顺序匹配，命中即止，未命中返回“未分类”。
CATEGORY_RULES: list[dict[str, Any]] = [
    {
        "category": "产品资料",
        "keywords": [
            "产品",
            "功能",
            "参数",
            "规格",
            "特性",
            "使用说明",
            "操作手册",
            "产品介绍",
            "产品说明",
            "品牌定位",
            "运营规范",
            "内容风格",
            "面料",
            "试穿",
            "穿搭",
            "通勤搭配",
        ],
    },
    {
        "category": "客户案例",
        "keywords": ["客户案例", "案例", "客户", "合作", "落地", "实施", "成功案例", "客户故事", "客户反馈"],
    },
    {
        "category": "销售话术",
        "keywords": ["话术", "销售", "推销", "开场白", "逼单", "异议处理", "成交", "跟进", "邀约", "报价"],
    },
    {
        "category": "常见问题",
        "keywords": ["常见问题", "faq", "疑问", "问答", "q&a", "解答", "问题", "怎么办", "如何处理"],
    },
    {
        "category": "竞品资料",
        "keywords": ["竞品", "竞争对手", "对比", "vs", "优劣势", "差异化", "竞品分析", "同类产品"],
    },
    {
        "category": "行业资料",
        "keywords": ["行业", "市场", "趋势", "报告", "白皮书", "研究", "规模", "增长率", "产业", "赛道"],
    },
    {
        "category": "公司介绍",
        "keywords": ["公司", "企业", "团队", "使命", "愿景", "关于我们", "公司简介", "企业文化", "发展历程"],
    },
]

# 标签规则：全部扫描，命中任一关键词即打该标签，可多标签。
TAG_RULES: list[dict[str, Any]] = [
    {"tag": "数字人", "keywords": ["数字人", "虚拟人", "ai人", "虚拟主播", "数字员工"]},
    {"tag": "客服", "keywords": ["客服", "接待", "咨询", "问答", "售后支持", "客户服务"]},
    {"tag": "直播", "keywords": ["直播", "带货", "直播间", "主播", "直播流"]},
    {"tag": "短视频", "keywords": ["短视频", "抖音", "快手", "视频号", "剪辑", "口播"]},
    {"tag": "私域", "keywords": ["私域", "社群", "微信群", "企微", "朋友圈", "私域运营"]},
    {"tag": "降本增效", "keywords": ["降本", "增效", "降低成本", "节省", "效率", "自动化", "替代人工"]},
    {"tag": "多平台", "keywords": ["多平台", "全平台", "跨平台", "一键分发", "多渠道"]},
    {"tag": "转化", "keywords": ["转化", "转化率", "成交", "复购", "留存", "裂变", "引流"]},
    {"tag": "售后", "keywords": ["售后", "退换", "维修", "保修", "投诉", "工单", "售后支持"]},
    {"tag": "小红书", "keywords": ["小红书", "种草", "笔记", "薯店"]},
    {"tag": "服装", "keywords": ["服装", "女装", "男装", "成衣", "面料", "穿搭", "试穿"]},
    {"tag": "女装", "keywords": ["女装", "通勤女装", "高端女装"]},
    {"tag": "轻奢", "keywords": ["轻奢", "高端感", "质感", "高端"]},
    {"tag": "通勤", "keywords": ["通勤", "通勤搭配", "职场穿搭"]},
    {"tag": "品牌", "keywords": ["品牌", "品牌定位", "品牌调性"]},
]

UNCATEGORIZED = "未分类"


def _match_rules(text_lower: str, rules: list[dict[str, Any]]) -> list[str]:
    """通用规则扫描：返回命中的 category/tag 名称列表（保序去重）。"""
    matched: list[str] = []
    seen: set[str] = set()
    for rule in rules:
        name = rule["category"] if "category" in rule else rule["tag"]
        for kw in rule["keywords"]:
            if kw.lower() in text_lower:
                if name not in seen:
                    seen.add(name)
                    matched.append(name)
                break
    return matched


def _match_rules_with_detail(
    text_lower: str, rules: list[dict[str, Any]]
) -> list[tuple[str, list[str]]]:
    """规则扫描并返回命中详情：[(category/tag, [命中的关键词...]), ...]。"""
    matched: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for rule in rules:
        name = rule["category"] if "category" in rule else rule["tag"]
        hit_kws: list[str] = []
        for kw in rule["keywords"]:
            if kw.lower() in text_lower:
                hit_kws.append(kw)
        if hit_kws and name not in seen:
            seen.add(name)
            matched.append((name, hit_kws))
    return matched


class KnowledgeBase:
    """
    本地文件型私有知识库。

    存储布局（全部限制在 base_dir 内）：
      documents/{document_id}.json   文档元数据
      documents/{document_id}.txt    原始正文
      chunks/{document_id}.json      该文档的全部切片
      indexes/                       预留
        uploads/                       预留
      media/{document_id}/original.*   音视频原文件
      transcripts/{document_id}.txt    音视频转写稿
    """

    DEFAULT_CHUNK_SIZE = 500
    DEFAULT_OVERLAP = 50
    MIN_CONTENT_CHARS = 1

    def __init__(self, base_dir: str | Path, workspace_id: str | None = None) -> None:
        self.workspace_id = workspace_id or ""
        self.base_dir = Path(base_dir).resolve()
        # workspace 隔离：每个 workspace 拥有独立子目录
        if self.workspace_id:
            self.base_dir = self.base_dir / "workspaces" / self.workspace_id
        self.documents_dir = self.base_dir / "documents"
        self.chunks_dir = self.base_dir / "chunks"
        self.indexes_dir = self.base_dir / "indexes"
        self.uploads_dir = self.base_dir / "uploads"
        self.media_dir = self.base_dir / "media"
        self.transcripts_dir = self.base_dir / "transcripts"

    # --------------------------------------------------
    # 路径安全
    # --------------------------------------------------
    def _safe_path(self, *parts: str) -> Path:
        """拼接路径并确保仍在 base_dir 内，防止目录穿越。"""
        target = (self.base_dir.joinpath(*parts)).resolve()
        try:
            target.relative_to(self.base_dir)
        except ValueError as exc:
            raise KnowledgeBaseError("path escapes knowledge base directory") from exc
        return target

    def _doc_meta_path(self, document_id: str) -> Path:
        return self._safe_path("documents", f"{document_id}.json")

    def _doc_text_path(self, document_id: str) -> Path:
        return self._safe_path("documents", f"{document_id}.txt")

    def _chunks_path(self, document_id: str) -> Path:
        return self._safe_path("chunks", f"{document_id}.json")

    def _media_document_dir(self, document_id: str) -> Path:
        return self._safe_path("media", document_id)

    def _media_original_path(self, document_id: str, extension: str) -> Path:
        clean_ext = extension.lower().lstrip(".")
        if not re.fullmatch(r"[a-z0-9]{1,12}", clean_ext):
            raise KnowledgeBaseError("invalid media extension")
        return self._safe_path("media", document_id, f"original.{clean_ext}")

    def _transcript_path(self, document_id: str) -> Path:
        return self._safe_path("transcripts", f"{document_id}.txt")

    # --------------------------------------------------
    # 初始化
    # --------------------------------------------------
    def ensure_dirs(self) -> None:
        for d in (
            self.documents_dir,
            self.chunks_dir,
            self.indexes_dir,
            self.uploads_dir,
            self.media_dir,
            self.transcripts_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------
    # 切片
    # --------------------------------------------------
    def split_text(
        self,
        text: str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP,
    ) -> list[str]:
        """
        按字符数滑窗切片。先按段落/换行切，再按 chunk_size 合并，
        保证不会把一个超长段落硬截断时丢失内容。
        """
        if not text:
            return []
        if chunk_size <= 0:
            raise KnowledgeBaseError("chunk_size must be positive")
        if overlap < 0:
            raise KnowledgeBaseError("overlap must be non-negative")
        if overlap >= chunk_size:
            overlap = chunk_size // 2

        # 按换行拆成段落块，保留可读性
        blocks = [b for b in re.split(r"\n+", text) if b.strip()]
        if not blocks:
            return []

        chunks: list[str] = []
        buffer = ""
        for block in blocks:
            if len(buffer) + len(block) + 1 <= chunk_size:
                buffer = f"{buffer}\n{block}".strip() if buffer else block
                continue
            # flush buffer
            if buffer:
                chunks.append(buffer)
            # block 本身超长：硬切
            if len(block) > chunk_size:
                start = 0
                while start < len(block):
                    end = start + chunk_size
                    chunks.append(block[start:end])
                    start = end - overlap if end - overlap > start else end
            else:
                buffer = block
        if buffer:
            chunks.append(buffer)
        return chunks

    # --------------------------------------------------
    # 自动分类与打标签（本地规则）
    # --------------------------------------------------
    @staticmethod
    def classify(title: str, content: str) -> str:
        """按 CATEGORY_RULES 顺序匹配关键词，命中即返回分类，未命中返回“未分类”。"""
        text_lower = f"{title or ''} {content or ''}".lower()
        matched = _match_rules(text_lower, CATEGORY_RULES)
        return matched[0] if matched else UNCATEGORIZED

    @staticmethod
    def classify_reason(title: str, content: str, category: str | None = None) -> str:
        """返回分类原因说明，尽量给出命中的关键词。"""
        text_lower = f"{title or ''} {content or ''}".lower()
        detail = _match_rules_with_detail(text_lower, CATEGORY_RULES)
        if detail:
            name, kws = detail[0]
            return f"命中“{'/'.join(kws)}”，归类为“{name}”"
        if category and category != UNCATEGORIZED:
            return "根据标题和正文关键词自动分类"
        return "未命中任何分类规则，归为“未分类”"

    @staticmethod
    def auto_tags(title: str, content: str) -> list[str]:
        """按 TAG_RULES 扫描，返回去重保序的标签列表；无命中返回 []。"""
        text_lower = f"{title or ''} {content or ''}".lower()
        return _match_rules(text_lower, TAG_RULES)

    @staticmethod
    def auto_tags_reason(title: str, content: str, tags: list[str] | None = None) -> str:
        """返回标签来源说明。"""
        text_lower = f"{title or ''} {content or ''}".lower()
        detail = _match_rules_with_detail(text_lower, TAG_RULES)
        if detail:
            parts = [f"{name}（命中：{'/'.join(kws)}）" for name, kws in detail]
            return "自动打标签：" + "；".join(parts)
        if tags:
            return "未命中标签规则，沿用已有标签"
        return "未命中任何标签规则，暂无标签"

    @staticmethod
    def _normalize_doc(doc: dict[str, Any]) -> dict[str, Any]:
        """旧数据兼容：补默认 category/tags 及资产字段，避免读取老文档报错。"""
        if doc is None:
            return doc
        if not doc.get("category"):
            doc["category"] = UNCATEGORIZED
        if not isinstance(doc.get("tags"), list):
            doc["tags"] = []
        # 任务包 12：资产字段旧数据兼容（不写入磁盘，只在读取时补默认值）
        doc.setdefault("category_source", "auto")
        doc.setdefault("tags_source", "auto")
        doc.setdefault("updated_at", doc.get("created_at", ""))
        doc.setdefault("original_file_name", doc.get("source_filename"))
        doc.setdefault("original_file_path", "")
        doc.setdefault("mime_type", "")
        doc.setdefault("media_duration_seconds", None)
        doc.setdefault("transcription_status", "")
        doc.setdefault("transcription_error", "")
        doc.setdefault("transcript_path", "")
        return doc

    @staticmethod
    def assess_quality(doc: dict[str, Any]) -> tuple[str, list[str]]:
        """
        轻量质量评估，返回 (quality_status, quality_warnings)。
        规则：
          - 内容过短（<30 字）：warning
          - tags 为空：warning
          - category 是“未分类”：warning
          - chunk_count 为 0：warning
          - 其余：ok
        """
        warnings: list[str] = []
        char_count = int(doc.get("char_count", 0) or 0)
        chunk_count = int(doc.get("chunk_count", 0) or 0)
        tags = doc.get("tags", [])
        category = doc.get("category", UNCATEGORIZED)
        if char_count < 30:
            warnings.append("内容过短（少于 30 字）")
        if not tags:
            warnings.append("暂无标签")
        if category == UNCATEGORIZED or not category:
            warnings.append("未分类")
        if chunk_count == 0:
            warnings.append("暂无切片")
        status = "warning" if warnings else "ok"
        return status, warnings

    # --------------------------------------------------
    # 创建文档
    # --------------------------------------------------
    def create_document(
        self,
        *,
        title: str,
        content: str,
        source_type: str = "manual",
        tags: list[str] | None = None,
        category: str | None = None,
        source_filename: str | None = None,
        file_type: str | None = None,
        document_id: str | None = None,
        extra_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.ensure_dirs()
        if title is None or not str(title).strip():
            raise KnowledgeBaseError("title must not be empty")
        if content is None or len(str(content).strip()) < self.MIN_CONTENT_CHARS:
            raise KnowledgeBaseError("content must not be empty")

        title = str(title).strip()
        content = str(content)
        # 自动分类：未传 category 或为空时按规则推断
        if not category or not str(category).strip():
            category = self.classify(title, content)
            category_source = "auto"
        else:
            category = str(category).strip()
            category_source = "manual"
        # 自动标签：未传 tags 或传入空数组时按规则推断；传了非空标签则保留用户标签
        normalized_tags = [str(tag).strip() for tag in (tags or []) if str(tag).strip()]
        if not normalized_tags:
            tags = self.auto_tags(title, content)
            tags_source = "auto"
        else:
            tags = normalized_tags
            tags_source = "manual"
        now = datetime.now(timezone.utc).isoformat()
        if document_id is not None:
            document_id = str(document_id).strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", document_id):
                raise KnowledgeBaseError("invalid document_id")
        else:
            document_id = uuid.uuid4().hex

        chunks_text = self.split_text(content)
        chunk_records: list[dict[str, Any]] = []
        for index, text in enumerate(chunks_text):
            chunk_records.append(
                {
                    "chunk_id": uuid.uuid4().hex,
                    "document_id": document_id,
                    "chunk_index": index,
                    "text": text,
                    "char_count": len(text),
                    "tags": list(tags),
                    "source_title": title,
                    "document_category": category,
                    "usage_count": 0,
                    "last_matched_at": None,
                }
            )

        document = {
            "document_id": document_id,
            "title": title,
            "source_type": source_type,
            "category": category,
            "tags": tags,
            "created_at": now,
            "updated_at": now,
            "chunk_count": len(chunk_records),
            "char_count": len(content),
            "category_source": category_source,
            "tags_source": tags_source,
            "workspace_id": self.workspace_id,
        }
        # 任务包 11：文件上传来源元数据（可选字段，旧数据没有时不报错）
        if source_filename:
            document["source_filename"] = str(source_filename)
        if file_type:
            document["file_type"] = str(file_type)
        if extra_metadata:
            protected_keys = {
                "document_id",
                "title",
                "source_type",
                "category",
                "tags",
                "created_at",
                "updated_at",
                "chunk_count",
                "char_count",
                "category_source",
                "tags_source",
                "workspace_id",
            }
            for key, value in extra_metadata.items():
                if key in protected_keys:
                    continue
                document[key] = value

        self._doc_meta_path(document_id).write_text(
            json.dumps(document, ensure_ascii=False), encoding="utf-8"
        )
        self._doc_text_path(document_id).write_text(content, encoding="utf-8")
        self._chunks_path(document_id).write_text(
            json.dumps(chunk_records, ensure_ascii=False), encoding="utf-8"
        )
        return document

    # --------------------------------------------------
    # 列出文档
    # --------------------------------------------------
    def list_documents(self) -> list[dict[str, Any]]:
        self.ensure_dirs()
        docs: list[dict[str, Any]] = []
        for meta_file in sorted(self.documents_dir.glob("*.json")):
            try:
                docs.append(self._normalize_doc(json.loads(meta_file.read_text(encoding="utf-8"))))
            except (OSError, json.JSONDecodeError):
                continue
        return docs

    # --------------------------------------------------
    # 读取文档详情
    # --------------------------------------------------
    def get_document(self, document_id: str) -> dict[str, Any] | None:
        meta_path = self._doc_meta_path(document_id)
        if not meta_path.exists():
            return None
        return self._normalize_doc(json.loads(meta_path.read_text(encoding="utf-8")))

    def get_chunks(self, document_id: str) -> list[dict[str, Any]]:
        chunks_path = self._chunks_path(document_id)
        if not chunks_path.exists():
            return []
        return json.loads(chunks_path.read_text(encoding="utf-8"))

    def get_document_text(self, document_id: str) -> str | None:
        """读取文档原始正文，不存在返回 None。"""
        text_path = self._doc_text_path(document_id)
        if not text_path.exists():
            return None
        return text_path.read_text(encoding="utf-8")

    # --------------------------------------------------
    # 删除文档
    # --------------------------------------------------
    def delete_document(self, document_id: str) -> bool:
        """删除文档元数据、原文、切片及该文档对应媒体/转写稿。不存在返回 False。"""
        meta_path = self._doc_meta_path(document_id)
        if not meta_path.exists():
            return False
        for path in (
            self._doc_meta_path(document_id),
            self._doc_text_path(document_id),
            self._chunks_path(document_id),
            self._transcript_path(document_id),
        ):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            shutil.rmtree(self._media_document_dir(document_id), ignore_errors=True)
        except OSError:
            pass
        return True

    # --------------------------------------------------
    # 更新文档元信息（title / category / tags）
    # --------------------------------------------------
    def update_document(
        self,
        document_id: str,
        *,
        title: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """
        更新文档元信息并同步 chunks。
        不修改正文 content。返回更新后的文档 dict，不存在返回 None。
        """
        doc = self.get_document(document_id)
        if doc is None:
            return None

        changed = False
        if title is not None:
            title = str(title).strip()
            if not title:
                raise KnowledgeBaseError("title must not be empty")
            if title != doc.get("title"):
                doc["title"] = title
                changed = True
        if category is not None:
            category = str(category).strip()
            if category != doc.get("category"):
                doc["category"] = category
                doc["category_source"] = "manual"
                changed = True
        if tags is not None:
            tags = list(tags)
            if tags != doc.get("tags"):
                doc["tags"] = tags
                doc["tags_source"] = "manual"
                changed = True

        if not changed:
            return doc

        now = datetime.now(timezone.utc).isoformat()
        doc["updated_at"] = now

        # 同步 chunks 的 source_title / document_category / tags
        chunks = self.get_chunks(document_id)
        if chunks:
            for chunk in chunks:
                if title is not None:
                    chunk["source_title"] = doc["title"]
                if category is not None:
                    chunk["document_category"] = doc["category"]
                if tags is not None:
                    chunk["tags"] = list(doc["tags"])
            self._chunks_path(document_id).write_text(
                json.dumps(chunks, ensure_ascii=False), encoding="utf-8"
            )

        self._doc_meta_path(document_id).write_text(
            json.dumps(doc, ensure_ascii=False), encoding="utf-8"
        )
        return doc

    # --------------------------------------------------
    # 重新自动分类 / 打标签
    # --------------------------------------------------
    def reclassify_document(self, document_id: str) -> dict[str, Any] | None:
        """
        根据当前 title + content 重新运行本地 classify/auto_tags，
        更新 document 与 chunks。返回更新后的文档，不存在返回 None。
        """
        doc = self.get_document(document_id)
        if doc is None:
            return None
        content = self.get_document_text(document_id) or ""
        new_category = self.classify(doc.get("title", ""), content)
        new_tags = self.auto_tags(doc.get("title", ""), content)
        updated = self.update_document(
            document_id,
            category=new_category,
            tags=new_tags,
        )
        if updated is None:
            return None
        # reclassify 强制标记为 auto（覆盖 update_document 里设的 manual）
        updated["category_source"] = "auto"
        updated["tags_source"] = "auto"
        self._doc_meta_path(document_id).write_text(
            json.dumps(updated, ensure_ascii=False), encoding="utf-8"
        )
        return updated

    # --------------------------------------------------
    # 关键词搜索
    # --------------------------------------------------
    def search(self, keyword: str, limit: int = 50) -> list[dict[str, Any]]:
        self.ensure_dirs()
        keyword = (keyword or "").strip()
        if not keyword:
            return []
        kw_lower = keyword.lower()
        terms = [term for term in re.split(r"\s+", kw_lower) if term]
        results: list[dict[str, Any]] = []
        for chunks_file in sorted(self.chunks_dir.glob("*.json")):
            try:
                chunks = json.loads(chunks_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for chunk in chunks:
                text = chunk.get("text", "")
                text_lower = text.lower()
                if all(term in text_lower for term in terms):
                    hit = dict(chunk)
                    hit["match_keyword"] = keyword
                    results.append(hit)
                    if len(results) >= limit:
                        return results
        return results

    # --------------------------------------------------
    # 导出整个 workspace 的知识库（用于迁移/备份）
    # --------------------------------------------------
    def export_workspace(self) -> dict[str, Any]:
        """
        导出当前 workspace 的全部文档与 chunks，返回一个可 JSON 序列化的 dict。
        结构：{"workspace_id": ..., "documents": [...], "chunks": {doc_id: [...]}}
        """
        self.ensure_dirs()
        documents: list[dict[str, Any]] = []
        chunks_map: dict[str, list[dict[str, Any]]] = {}
        for meta_file in sorted(self.documents_dir.glob("*.json")):
            try:
                doc = json.loads(meta_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            documents.append(doc)
            doc_id = doc.get("document_id", meta_file.stem)
            try:
                chunk_data = json.loads(
                    self._chunks_path(doc_id).read_text(encoding="utf-8")
                )
                chunks_map[doc_id] = chunk_data
            except (OSError, json.JSONDecodeError):
                chunks_map[doc_id] = []
        return {
            "workspace_id": self.workspace_id,
            "documents": documents,
            "chunks": chunks_map,
        }


# 默认单例，基于 settings.guga_artifact_root 同级目录
def default_knowledge_base() -> KnowledgeBase:
    from app.core.config import settings

    base = Path(settings.guga_artifact_root).parent / "guga_knowledge"
    return KnowledgeBase(base)


def knowledge_base_for(workspace_id: str | None) -> KnowledgeBase:
    """返回指定 workspace 的知识库实例；workspace_id 为空时返回默认单例。"""
    if not workspace_id:
        return knowledge_base
    from app.core.config import settings

    base = Path(settings.guga_artifact_root).parent / "guga_knowledge"
    return KnowledgeBase(base, workspace_id=workspace_id)


knowledge_base = default_knowledge_base()
