"""
客户私有知识库 API 路由
第一版：JSON 导入文档 + 列表 + 关键词搜索，不接 embedding、不做文件上传。
任务包 2：新增 RAG 检索接口 GET /retrieve，输出结构化结果供写作链路消费。
任务包 9：新增文档详情 / 删除 / 更新元信息 / 重新分类 管理接口。
"""
from __future__ import annotations

from pathlib import Path as FsPath
from typing import Any, Optional
import uuid

from fastapi import APIRouter, File, HTTPException, Path, Query, UploadFile, status
from pydantic import BaseModel, Field

from app.guga.knowledge_base import (
    KnowledgeBaseError,
    knowledge_base,
    knowledge_base_for,
)
from app.guga.knowledge_file_parser import (
    MAX_FILE_SIZE_BYTES,
    SUPPORTED_EXTENSIONS,
    KnowledgeFileParseError,
    parse_knowledge_file,
)
from app.guga.knowledge_layers import get_layers
from app.guga.knowledge_retrieval import (
    KnowledgeRetrievalError,
    knowledge_retrieval,
    knowledge_retrieval_for,
)
from app.guga.media_transcription import (
    MAX_MEDIA_FILE_SIZE_BYTES,
    SUPPORTED_MEDIA_EXTENSIONS,
    media_source_type,
    transcribe_media_file,
    validate_media_extension,
)
from app.guga.structured_knowledge import (
    ENTITY_TYPES,
    RELATION_TYPES,
    StructuredKnowledgeError,
    structured_knowledge_for,
)
from app.guga.usage_records import (
    ACTION_TYPES,
    UsageRecordsError,
    usage_records_for,
)

router = APIRouter(prefix="/guga-knowledge", tags=["GugaKnowledge"])


def _resolve_kb(workspace_id: str | None):
    """根据 workspace_id 返回对应的 (knowledge_base, knowledge_retrieval)。"""
    if not workspace_id:
        return knowledge_base, knowledge_retrieval
    return knowledge_base_for(workspace_id), knowledge_retrieval_for(workspace_id)


def _safe_upload_filename(filename: str | None) -> str:
    """只保留文件名，避免浏览器传入的路径片段影响本地保存路径。"""
    raw = (filename or "").replace("\\", "/").split("/")[-1].strip()
    return raw or "uploaded-media"


def _media_status_message(status_value: str) -> str:
    if status_value == "completed":
        return "转写完成，文字已整理进资料库。"
    if status_value == "not_configured":
        return "已保存原文件，当前电脑还没有配置本地转写工具，后续可补转写。"
    if status_value == "failed":
        return "已保存原文件，但转写失败；可重新上传或先上传字幕/文字稿。"
    return "已保存音视频资料。"


# ========== 请求/响应模型 ==========

class CreateDocumentRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    source_type: str = Field(default="manual", max_length=30)
    tags: Optional[list[str]] = None
    category: Optional[str] = None


class UpdateDocumentRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = None
    tags: Optional[list[str]] = None


class DocumentItem(BaseModel):
    document_id: str
    title: str
    source_type: str
    category: str = "未分类"
    tags: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
    chunk_count: int
    char_count: int
    # 任务包 11：文件上传来源元数据（旧数据没有时为空）
    source_filename: Optional[str] = None
    file_type: Optional[str] = None
    # 任务包 12：资产字段
    content_length: int = 0
    quality_status: str = "ok"
    quality_warnings: list[str] = Field(default_factory=list)
    category_source: str = "auto"
    tags_source: str = "auto"
    # 任务包 40：音视频资料来源与转写状态（旧数据为空）
    original_file_name: Optional[str] = None
    original_file_path: str = ""
    mime_type: str = ""
    media_duration_seconds: Optional[float] = None
    transcription_status: str = ""
    transcription_error: str = ""
    transcript_path: str = ""


class ChunkItem(BaseModel):
    chunk_id: str
    document_id: str
    chunk_index: int
    text: str
    char_count: int
    tags: list[str] = Field(default_factory=list)
    source_title: str
    document_category: str = "未分类"


class ChunkDetailItem(BaseModel):
    """详情接口里的切片，字段名对齐前端 chunk_text/document_tags。"""
    chunk_id: str
    chunk_index: int
    chunk_text: str
    chunk_length: int = 0
    char_count: int = 0
    document_category: str = "未分类"
    document_tags: list[str] = Field(default_factory=list)
    usage_count: int = 0
    last_matched_at: Optional[str] = None


class DocumentDetail(BaseModel):
    document_id: str
    title: str
    source_type: str
    category: str = "未分类"
    tags: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
    chunk_count: int
    char_count: int
    content_length: int = 0
    content: str = ""
    chunks: list[ChunkDetailItem] = Field(default_factory=list)
    # 任务包 11：文件上传来源元数据（旧数据没有时为空）
    source_filename: Optional[str] = None
    file_type: Optional[str] = None
    # 任务包 12：资产字段
    category_source: str = "auto"
    tags_source: str = "auto"
    category_reason: str = ""
    tag_reason: str = ""
    quality_status: str = "ok"
    quality_warnings: list[str] = Field(default_factory=list)
    # 任务包 40：音视频资料来源与转写状态（旧数据为空）
    original_file_name: Optional[str] = None
    original_file_path: str = ""
    mime_type: str = ""
    media_duration_seconds: Optional[float] = None
    transcription_status: str = ""
    transcription_error: str = ""
    transcript_path: str = ""


class SearchHitItem(ChunkItem):
    match_keyword: str


class RetrievalResultItem(BaseModel):
    """RAG 检索结构化结果，面向后续写作链路。"""
    document_id: str
    document_title: str
    chunk_id: str
    chunk_text: str
    score: float
    matched_terms: list[str]
    reason: str
    document_category: str = "未分类"
    document_tags: list[str] = Field(default_factory=list)


class RetrievalResponse(BaseModel):
    query: str
    total: int
    results: list[RetrievalResultItem]


class DeleteResponse(BaseModel):
    deleted: bool
    document_id: str


class ReclassifyResponse(BaseModel):
    document_id: str
    title: str
    category: str
    tags: list[str] = Field(default_factory=list)
    updated_at: str
    category_source: str = "auto"
    tags_source: str = "auto"


class RecommendResultItem(RetrievalResultItem):
    """推荐资料结果，复用 RetrievalResultItem 字段，额外标记来源。"""
    selected_by_user: bool = False
    source_type: str = "private_knowledge"


class RecommendResponse(BaseModel):
    query: str
    total: int
    results: list[RecommendResultItem]


class UploadDocumentResponse(BaseModel):
    """任务包 11：文件上传导入知识库的响应。"""
    document_id: str
    title: str
    source_type: str
    source_filename: str
    file_type: str
    category: str = "未分类"
    tags: list[str] = Field(default_factory=list)
    chunk_count: int
    created_at: str
    warnings: list[str] = Field(default_factory=list)


class UploadMediaResponse(BaseModel):
    """任务包 40：音视频资料上传、转写和入库响应。"""
    document_id: str
    title: str
    source_type: str
    original_file_name: str
    original_file_path: str
    mime_type: str = ""
    transcription_status: str
    transcription_error: str = ""
    transcript_path: str = ""
    transcript_preview: str = ""
    category: str = "未分类"
    tags: list[str] = Field(default_factory=list)
    chunk_count: int = 0
    created_at: str = ""
    message: str


# ========== 路由 ==========

@router.post(
    "/documents",
    response_model=DocumentItem,
    summary="创建知识库文档",
    status_code=status.HTTP_201_CREATED,
)
async def create_document(
    request: CreateDocumentRequest,
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DocumentItem:
    kb, _ = _resolve_kb(workspace_id)
    try:
        doc = kb.create_document(
            title=request.title,
            content=request.content,
            source_type=request.source_type,
            tags=request.tags,
            category=request.category,
        )
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    doc["content_length"] = doc.get("char_count", 0)
    qs, qw = kb.assess_quality(doc)
    doc["quality_status"] = qs
    doc["quality_warnings"] = qw
    return DocumentItem(**doc)


@router.get(
    "/documents",
    response_model=list[DocumentItem],
    summary="列出全部知识库文档",
)
async def list_documents(
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[DocumentItem]:
    kb, _ = _resolve_kb(workspace_id)
    items = kb.list_documents()
    result: list[DocumentItem] = []
    for item in items:
        item["content_length"] = item.get("char_count", 0)
        qs, qw = kb.assess_quality(item)
        item["quality_status"] = qs
        item["quality_warnings"] = qw
        result.append(DocumentItem(**item))
    return result


@router.get(
    "/documents/{document_id}",
    response_model=DocumentDetail,
    summary="查看文档详情（含原文与切片）",
)
async def get_document_detail(
    document_id: str = Path(..., description="文档 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DocumentDetail:
    kb, _ = _resolve_kb(workspace_id)
    doc = kb.get_document(document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"document {document_id} not found",
        )
    content = kb.get_document_text(document_id) or ""
    raw_chunks = kb.get_chunks(document_id)
    chunks = [
        ChunkDetailItem(
            chunk_id=c.get("chunk_id", ""),
            chunk_index=int(c.get("chunk_index", 0)),
            chunk_text=c.get("text", ""),
            chunk_length=int(c.get("char_count", len(c.get("text", ""))) or 0),
            char_count=int(c.get("char_count", 0)),
            document_category=c.get("document_category", doc.get("category", "未分类")),
            document_tags=list(c.get("tags", []) or []),
            usage_count=int(c.get("usage_count", 0) or 0),
            last_matched_at=c.get("last_matched_at"),
        )
        for c in raw_chunks
    ]
    # 任务包 12：质量评估 + 分类原因
    quality_status, quality_warnings = kb.assess_quality(doc)
    category_reason = kb.classify_reason(
        doc.get("title", ""), content, doc.get("category")
    )
    tag_reason = kb.auto_tags_reason(
        doc.get("title", ""), content, list(doc.get("tags", []) or [])
    )
    return DocumentDetail(
        document_id=doc["document_id"],
        title=doc.get("title", ""),
        source_type=doc.get("source_type", "manual"),
        category=doc.get("category", "未分类"),
        tags=list(doc.get("tags", []) or []),
        created_at=doc.get("created_at", ""),
        updated_at=doc.get("updated_at", ""),
        chunk_count=int(doc.get("chunk_count", len(chunks))),
        char_count=int(doc.get("char_count", len(content))),
        content_length=len(content),
        content=content,
        chunks=chunks,
        source_filename=doc.get("source_filename"),
        file_type=doc.get("file_type"),
        category_source=doc.get("category_source", "auto"),
        tags_source=doc.get("tags_source", "auto"),
        category_reason=category_reason,
        tag_reason=tag_reason,
        quality_status=quality_status,
        quality_warnings=quality_warnings,
        original_file_name=doc.get("original_file_name"),
        original_file_path=doc.get("original_file_path", ""),
        mime_type=doc.get("mime_type", ""),
        media_duration_seconds=doc.get("media_duration_seconds"),
        transcription_status=doc.get("transcription_status", ""),
        transcription_error=doc.get("transcription_error", ""),
        transcript_path=doc.get("transcript_path", ""),
    )


@router.delete(
    "/documents/{document_id}",
    response_model=DeleteResponse,
    summary="删除知识库文档",
)
async def delete_document(
    document_id: str = Path(..., description="文档 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DeleteResponse:
    kb, _ = _resolve_kb(workspace_id)
    deleted = kb.delete_document(document_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"document {document_id} not found",
        )
    return DeleteResponse(deleted=True, document_id=document_id)


@router.patch(
    "/documents/{document_id}",
    response_model=DocumentItem,
    summary="更新文档元信息（title / category / tags），不改正文",
)
async def update_document(
    request: UpdateDocumentRequest,
    document_id: str = Path(..., description="文档 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DocumentItem:
    kb, _ = _resolve_kb(workspace_id)
    # title 显式传了但为空 -> 422
    if request.title is not None and not str(request.title).strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="title must not be empty",
        )
    try:
        updated = kb.update_document(
            document_id,
            title=request.title,
            category=request.category,
            tags=request.tags,
        )
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"document {document_id} not found",
        )
    updated["content_length"] = updated.get("char_count", 0)
    qs, qw = kb.assess_quality(updated)
    updated["quality_status"] = qs
    updated["quality_warnings"] = qw
    return DocumentItem(**updated)


@router.post(
    "/documents/{document_id}/reclassify",
    response_model=ReclassifyResponse,
    summary="重新自动分类 / 打标签",
)
async def reclassify_document(
    document_id: str = Path(..., description="文档 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> ReclassifyResponse:
    kb, _ = _resolve_kb(workspace_id)
    try:
        updated = kb.reclassify_document(document_id)
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"document {document_id} not found",
        )
    return ReclassifyResponse(
        document_id=updated["document_id"],
        title=updated.get("title", ""),
        category=updated.get("category", "未分类"),
        tags=list(updated.get("tags", []) or []),
        updated_at=updated.get("updated_at", ""),
        category_source=updated.get("category_source", "auto"),
        tags_source=updated.get("tags_source", "auto"),
    )


@router.get(
    "/search",
    response_model=list[SearchHitItem],
    summary="按关键词搜索知识库切片",
)
async def search_chunks(
    q: str = Query(..., min_length=1, description="关键词"),
    limit: int = Query(default=50, ge=1, le=500),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[SearchHitItem]:
    kb, _ = _resolve_kb(workspace_id)
    hits = kb.search(q, limit=limit)
    return [SearchHitItem(**hit) for hit in hits]


@router.get(
    "/retrieve",
    response_model=RetrievalResponse,
    summary="RAG 检索：结构化打分结果，供写作链路消费",
)
async def retrieve(
    q: str = Query(..., min_length=1, description="检索语句，支持多关键词"),
    limit: int = Query(default=20, ge=1, le=200),
    document_id: Optional[str] = Query(default=None, description="限定在单个文档内检索"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> RetrievalResponse:
    _, kr = _resolve_kb(workspace_id)
    try:
        results = kr.retrieve(
            query=q,
            limit=limit,
            document_id=document_id,
        )
    except KnowledgeRetrievalError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return RetrievalResponse(
        query=q,
        total=len(results),
        results=[RetrievalResultItem(**r) for r in results],
    )


@router.get(
    "/recommend",
    response_model=RecommendResponse,
    summary="生成前推荐引用资料：复用 retrieve 检索，返回候选知识库命中",
)
async def recommend(
    q: str = Query(..., min_length=1, description="用户当前写作素材/主题"),
    limit: int = Query(default=10, ge=1, le=50),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> RecommendResponse:
    """任务包 10：生成前推荐资料接口。

    复用 knowledge_retrieval.retrieve 的结构化打分结果，
    额外标注 source_type=private_knowledge，供前端勾选后回传。
    """
    _, kr = _resolve_kb(workspace_id)
    try:
        results = kr.retrieve(query=q, limit=limit)
    except KnowledgeRetrievalError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return RecommendResponse(
        query=q,
        total=len(results),
        results=[
            RecommendResultItem(
                **{k: v for k, v in r.items() if k in RetrievalResultItem.model_fields},
                selected_by_user=False,
                source_type="private_knowledge",
            )
            for r in results
        ],
    )


@router.post(
    "/documents/upload",
    response_model=UploadDocumentResponse,
    summary="上传文件并导入知识库（支持 txt/md/docx/pdf）",
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(..., description="上传文件，支持 .txt/.md/.docx/.pdf"),
    title: Optional[str] = Query(default=None, description="可选标题，不传则用文件名或 Markdown 首行标题"),
    category: Optional[str] = Query(default=None, description="可选分类，不传则自动分类"),
    tags: Optional[str] = Query(
        default=None,
        description="可选标签，逗号分隔字符串，不传则自动打标签",
    ),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> UploadDocumentResponse:
    """任务包 11：文件上传导入知识库。

    第一版只做纯文本提取，不做 OCR / 图片 / 视频 / 音频解析。
    """
    filename = file.filename or ""

    # 读取文件内容并校验大小
    try:
        content_bytes = await file.read()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"读取上传文件失败：{exc}",
        )
    finally:
        await file.close()

    if not content_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件内容为空",
        )
    if len(content_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件过大（{len(content_bytes)} 字节），上限 {MAX_FILE_SIZE_BYTES // 1024 // 1024}MB",
        )

    # 解析文件
    try:
        parsed = parse_knowledge_file(filename, content_bytes)
    except KnowledgeFileParseError as exc:
        # 根据错误信息区分状态码：不支持类型 -> 415，其余 -> 400
        detail_msg = str(exc)
        ext_lower = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
        if f"不支持的文件类型" in detail_msg or (
            ext_lower and f".{ext_lower}" not in SUPPORTED_EXTENSIONS
        ):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=detail_msg,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail_msg,
        )

    # 标题优先级：用户手填 > Markdown 首行标题 > 文件名去扩展名
    final_title = (title or "").strip() or parsed.title
    if not final_title:
        final_title = "未命名文档"

    # 标签：用户传了则用用户标签，否则 None 触发自动打标签
    user_tags: Optional[list[str]] = None
    if tags and tags.strip():
        user_tags = [t.strip() for t in tags.split(",") if t.strip()]

    # 调用现有 create_document，复用自动分类/标签逻辑
    kb, _ = _resolve_kb(workspace_id)
    try:
        doc = kb.create_document(
            title=final_title,
            content=parsed.text,
            source_type="file_upload",
            tags=user_tags,
            category=(category.strip() if category and category.strip() else None),
            source_filename=parsed.source_filename,
            file_type=parsed.file_type,
        )
    except KnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    return UploadDocumentResponse(
        document_id=doc["document_id"],
        title=doc.get("title", final_title),
        source_type=doc.get("source_type", "file_upload"),
        source_filename=parsed.source_filename,
        file_type=parsed.file_type,
        category=doc.get("category", "未分类"),
        tags=list(doc.get("tags", []) or []),
        chunk_count=int(doc.get("chunk_count", 0)),
        created_at=doc.get("created_at", ""),
        warnings=list(parsed.warnings),
    )


@router.post(
    "/upload-media",
    response_model=UploadMediaResponse,
    summary="上传音频/视频资料，保存原文件并尝试本地转写入库",
    status_code=status.HTTP_201_CREATED,
)
async def upload_media(
    file: UploadFile = File(..., description="上传音频/视频，支持 mp3/wav/m4a/aac/flac/ogg/mp4/mov/mkv/webm/avi"),
    title: Optional[str] = Query(default=None, description="可选标题，不传则使用文件名"),
    category: Optional[str] = Query(default=None, description="可选分类，不传则自动分类"),
    tags: Optional[str] = Query(
        default=None,
        description="可选标签，逗号分隔字符串，不传则自动打标签",
    ),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> UploadMediaResponse:
    """任务包 40：音视频资料进入私有资料库。

    只调用本地可选转写工具；没有配置时返回 not_configured，不抛 500。
    """
    safe_filename = _safe_upload_filename(file.filename)
    try:
        extension = validate_media_extension(safe_filename)
    except ValueError as exc:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        )

    try:
        content_bytes = await file.read()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"读取上传媒体失败：{exc}",
        )
    finally:
        await file.close()

    if not content_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="媒体文件内容为空",
        )
    if len(content_bytes) > MAX_MEDIA_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"媒体文件过大（{len(content_bytes)} 字节），上限 {MAX_MEDIA_FILE_SIZE_BYTES // 1024 // 1024}MB",
        )

    document_id = uuid.uuid4().hex
    kb, _ = _resolve_kb(workspace_id)
    kb.ensure_dirs()
    try:
        original_path = kb._media_original_path(document_id, extension)
        original_path.parent.mkdir(parents=True, exist_ok=True)
        original_path.write_bytes(content_bytes)
    except KnowledgeBaseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存媒体文件失败：{str(exc)[:160]}",
        )

    transcription = transcribe_media_file(original_path)
    transcription_status = transcription.status
    transcription_text = transcription.text.strip() if transcription.status == "completed" else ""
    transcription_error = "" if transcription.status == "completed" else transcription.message[:300]
    transcript_path_value = ""
    if transcription_text:
        try:
            transcript_path = kb._transcript_path(document_id)
            transcript_path.parent.mkdir(parents=True, exist_ok=True)
            transcript_path.write_text(transcription_text, encoding="utf-8")
            transcript_path_value = f"transcripts/{document_id}.txt"
        except OSError as exc:
            transcription_status = "failed"
            transcription_error = f"转写文本保存失败：{str(exc)[:160]}"
            transcription_text = ""
            transcript_path_value = ""

    if transcription_text:
        document_content = transcription_text
    else:
        document_content = (
            f"媒体文件已保存，转写未完成。\n"
            f"原文件：{safe_filename}\n"
            f"状态：{transcription_status}\n"
            f"说明：{transcription_error or _media_status_message(transcription_status)}"
        )

    final_title = (title or "").strip() or FsPath(safe_filename).stem or "未命名音视频资料"
    user_tags: Optional[list[str]] = None
    if tags and tags.strip():
        user_tags = [tag.strip() for tag in tags.split(",") if tag.strip()]

    source_type = media_source_type(safe_filename)
    original_file_ref = f"media/{document_id}/original{extension}"
    try:
        doc = kb.create_document(
            document_id=document_id,
            title=final_title,
            content=document_content,
            source_type=source_type,
            tags=user_tags,
            category=(category.strip() if category and category.strip() else None),
            source_filename=safe_filename,
            file_type=extension.lstrip("."),
            extra_metadata={
                "original_file_name": safe_filename,
                "original_file_path": original_file_ref,
                "mime_type": file.content_type or "",
                "media_duration_seconds": None,
                "transcription_status": transcription_status,
                "transcription_error": transcription_error,
                "transcript_path": transcript_path_value,
            },
        )
    except KnowledgeBaseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return UploadMediaResponse(
        document_id=doc["document_id"],
        title=doc.get("title", final_title),
        source_type=source_type,
        original_file_name=safe_filename,
        original_file_path=original_file_ref,
        mime_type=file.content_type or "",
        transcription_status=transcription_status,
        transcription_error=transcription_error,
        transcript_path=transcript_path_value,
        transcript_preview=(transcription_text or document_content)[:240],
        category=doc.get("category", "未分类"),
        tags=list(doc.get("tags", []) or []),
        chunk_count=int(doc.get("chunk_count", 0)),
        created_at=doc.get("created_at", ""),
        message=transcription.message if transcription.status != "completed" else _media_status_message("completed"),
    )


@router.get(
    "/export",
    summary="导出当前 workspace 的全部知识库（文档 + chunks），用于迁移/备份",
)
async def export_workspace(
    workspace_id: str = Query(..., description="要导出的工作空间 ID"),
) -> dict:
    """导出指定 workspace 的全部文档与 chunks，返回 JSON。"""
    kb, _ = _resolve_kb(workspace_id)
    return kb.export_workspace()


@router.get(
    "/layers",
    summary="返回五层知识系统架构说明，供前端展示",
)
async def get_knowledge_layers() -> dict:
    """返回五层知识系统的元信息：名称、描述、当前状态、用户可见摘要。"""
    return {"layers": get_layers()}


# ========== 任务包 15：结构化知识层（实体 / 关系） ==========

class CreateEntityRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="实体名称")
    type: str = Field(..., description=f"实体类型，允许值：{ENTITY_TYPES}")
    attributes: dict[str, Any] = Field(default_factory=dict, description="自由属性键值对")
    source_document_ids: list[str] = Field(default_factory=list, description="关联文档 ID 列表")


class UpdateEntityRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    type: Optional[str] = Field(default=None, description=f"实体类型，允许值：{ENTITY_TYPES}")
    attributes: Optional[dict[str, Any]] = None
    source_document_ids: Optional[list[str]] = None


class EntityItem(BaseModel):
    entity_id: str
    name: str
    type: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    source_document_ids: list[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


class CreateRelationshipRequest(BaseModel):
    source_entity_id: str = Field(..., description="源实体 ID")
    target_entity_id: str = Field(..., description="目标实体 ID")
    relation_type: str = Field(..., description=f"关系类型，允许值：{RELATION_TYPES}")
    attributes: dict[str, Any] = Field(default_factory=dict, description="自由属性键值对")


class RelationshipItem(BaseModel):
    relationship_id: str
    source_entity_id: str
    target_entity_id: str
    relation_type: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""


class DeleteEntityResponse(BaseModel):
    deleted: bool
    entity_id: str


class DeleteRelationshipResponse(BaseModel):
    deleted: bool
    relationship_id: str


def _resolve_sk(workspace_id: str | None):
    """返回指定 workspace 的结构化知识管理器。"""
    return structured_knowledge_for(workspace_id)


@router.get(
    "/entities",
    response_model=list[EntityItem],
    summary="列出实体，可按类型过滤",
)
async def list_entities(
    entity_type: Optional[str] = Query(default=None, description="按实体类型过滤"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[EntityItem]:
    sk = _resolve_sk(workspace_id)
    entities = sk.list_entities(entity_type=entity_type)
    return [EntityItem(**e) for e in entities]


@router.post(
    "/entities",
    response_model=EntityItem,
    summary="创建实体",
)
async def create_entity(
    request: CreateEntityRequest,
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> EntityItem:
    sk = _resolve_sk(workspace_id)
    try:
        entity = sk.create_entity(
            name=request.name,
            type=request.type,
            attributes=request.attributes,
            source_document_ids=request.source_document_ids,
        )
    except StructuredKnowledgeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return EntityItem(**entity)


@router.put(
    "/entities/{entity_id}",
    response_model=EntityItem,
    summary="更新实体",
)
async def update_entity(
    request: UpdateEntityRequest,
    entity_id: str = Path(..., description="实体 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> EntityItem:
    sk = _resolve_sk(workspace_id)
    try:
        updated = sk.update_entity(
            entity_id,
            name=request.name,
            type=request.type,
            attributes=request.attributes,
            source_document_ids=request.source_document_ids,
        )
    except StructuredKnowledgeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"entity {entity_id} not found",
        )
    return EntityItem(**updated)


@router.delete(
    "/entities/{entity_id}",
    response_model=DeleteEntityResponse,
    summary="删除实体（级联删除关联关系）",
)
async def delete_entity(
    entity_id: str = Path(..., description="实体 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DeleteEntityResponse:
    sk = _resolve_sk(workspace_id)
    deleted = sk.delete_entity(entity_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"entity {entity_id} not found",
        )
    return DeleteEntityResponse(deleted=True, entity_id=entity_id)


@router.get(
    "/relationships",
    response_model=list[RelationshipItem],
    summary="列出关系，可按关系类型或涉及实体过滤",
)
async def list_relationships(
    relation_type: Optional[str] = Query(default=None, description="按关系类型过滤"),
    entity_id: Optional[str] = Query(default=None, description="按涉及实体 ID 过滤"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[RelationshipItem]:
    sk = _resolve_sk(workspace_id)
    relationships = sk.list_relationships(
        relation_type=relation_type, entity_id=entity_id
    )
    return [RelationshipItem(**r) for r in relationships]


@router.post(
    "/relationships",
    response_model=RelationshipItem,
    summary="创建关系（校验 source/target 实体存在）",
)
async def create_relationship(
    request: CreateRelationshipRequest,
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> RelationshipItem:
    sk = _resolve_sk(workspace_id)
    try:
        relationship = sk.create_relationship(
            source_entity_id=request.source_entity_id,
            target_entity_id=request.target_entity_id,
            relation_type=request.relation_type,
            attributes=request.attributes,
        )
    except StructuredKnowledgeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return RelationshipItem(**relationship)


@router.delete(
    "/relationships/{relationship_id}",
    response_model=DeleteRelationshipResponse,
    summary="删除关系",
)
async def delete_relationship(
    relationship_id: str = Path(..., description="关系 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DeleteRelationshipResponse:
    sk = _resolve_sk(workspace_id)
    deleted = sk.delete_relationship(relationship_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"relationship {relationship_id} not found",
        )
    return DeleteRelationshipResponse(deleted=True, relationship_id=relationship_id)


# ==================================================
# 员工使用记录层（第四层）API 端点
# ==================================================


class UsageRecordItem(BaseModel):
    record_id: str
    employee_id: str
    employee_name: str
    action: str
    document_id: Optional[str] = None
    knowledge_chunk: Optional[str] = None
    generated_content: Optional[str] = None
    feedback: Optional[str] = None
    quality_score: Optional[int] = None
    created_at: str = ""
    updated_at: str = ""


class CreateUsageRecordRequest(BaseModel):
    employee_id: str = Field(..., description="员工标识")
    employee_name: str = Field(..., description="员工名称")
    action: str = Field(..., description=f"动作类型，允许值：{ACTION_TYPES}")
    document_id: Optional[str] = Field(default=None, description="关联资料文档 ID")
    knowledge_chunk: Optional[str] = Field(default=None, description="引用的知识点文本")
    generated_content: Optional[str] = Field(default=None, description="生成的输出内容摘要")
    feedback: Optional[str] = Field(default=None, description="员工反馈文本")
    quality_score: Optional[int] = Field(default=None, description="质量评分 1-5")


class UpdateUsageRecordRequest(BaseModel):
    feedback: Optional[str] = Field(default=None, description="员工反馈文本")
    quality_score: Optional[int] = Field(default=None, description="质量评分 1-5")
    generated_content: Optional[str] = Field(default=None, description="生成的输出内容摘要")


class UsageStatsItem(BaseModel):
    total_records: int
    by_action: dict[str, int] = Field(default_factory=dict)
    by_employee: list[dict[str, Any]] = Field(default_factory=list)
    avg_quality_score: float = 0.0
    scored_count: int = 0


class DeleteUsageRecordResponse(BaseModel):
    deleted: bool
    record_id: str


def _resolve_ur(workspace_id: str | None):
    """返回指定 workspace 的使用记录管理器。"""
    return usage_records_for(workspace_id)


@router.get(
    "/usage-records",
    response_model=list[UsageRecordItem],
    summary="列出使用记录，可按员工/动作/文档过滤",
)
async def list_usage_records(
    employee_id: Optional[str] = Query(default=None, description="按员工 ID 过滤"),
    action: Optional[str] = Query(default=None, description="按动作类型过滤"),
    document_id: Optional[str] = Query(default=None, description="按关联文档 ID 过滤"),
    limit: Optional[int] = Query(default=None, ge=1, description="返回条数上限"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[UsageRecordItem]:
    ur = _resolve_ur(workspace_id)
    records = ur.list_records(
        employee_id=employee_id,
        action=action,
        document_id=document_id,
        limit=limit,
    )
    return [UsageRecordItem(**r) for r in records]


@router.post(
    "/usage-records",
    response_model=UsageRecordItem,
    summary="创建使用记录",
)
async def create_usage_record(
    request: CreateUsageRecordRequest,
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> UsageRecordItem:
    ur = _resolve_ur(workspace_id)
    try:
        record = ur.create_record(
            employee_id=request.employee_id,
            employee_name=request.employee_name,
            action=request.action,
            document_id=request.document_id,
            knowledge_chunk=request.knowledge_chunk,
            generated_content=request.generated_content,
            feedback=request.feedback,
            quality_score=request.quality_score,
        )
    except UsageRecordsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return UsageRecordItem(**record)


@router.get(
    "/usage-records/stats",
    response_model=UsageStatsItem,
    summary="使用记录统计摘要",
)
async def get_usage_stats(
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> UsageStatsItem:
    ur = _resolve_ur(workspace_id)
    stats = ur.get_stats()
    return UsageStatsItem(**stats)


@router.get(
    "/usage-records/{record_id}",
    response_model=UsageRecordItem,
    summary="查询单条使用记录",
)
async def get_usage_record(
    record_id: str = Path(..., description="记录 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> UsageRecordItem:
    ur = _resolve_ur(workspace_id)
    record = ur.get_record(record_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"usage record {record_id} not found",
        )
    return UsageRecordItem(**record)


@router.put(
    "/usage-records/{record_id}",
    response_model=UsageRecordItem,
    summary="更新使用记录（补充反馈和评分）",
)
async def update_usage_record(
    request: UpdateUsageRecordRequest,
    record_id: str = Path(..., description="记录 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> UsageRecordItem:
    ur = _resolve_ur(workspace_id)
    try:
        record = ur.update_record(
            record_id=record_id,
            feedback=request.feedback,
            quality_score=request.quality_score,
            generated_content=request.generated_content,
        )
    except UsageRecordsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"usage record {record_id} not found",
        )
    return UsageRecordItem(**record)


@router.delete(
    "/usage-records/{record_id}",
    response_model=DeleteUsageRecordResponse,
    summary="删除使用记录",
)
async def delete_usage_record(
    record_id: str = Path(..., description="记录 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DeleteUsageRecordResponse:
    ur = _resolve_ur(workspace_id)
    deleted = ur.delete_record(record_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"usage record {record_id} not found",
        )
    return DeleteUsageRecordResponse(deleted=True, record_id=record_id)
