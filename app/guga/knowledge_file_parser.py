"""
任务包 11：私有知识库文件上传解析模块
第一版只做纯文本提取，不做 OCR、不做图片/视频/音频解析、不调用外部 API。

支持格式：
- .txt  UTF-8 优先，失败回退 gbk
- .md   按文本解析，保留标题和正文
- .docx 使用 python-docx 提取段落文本
- .pdf  使用 pypdf 提取可复制文本（不做 OCR）
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


SUPPORTED_EXTENSIONS: tuple[str, ...] = (".txt", ".md", ".docx", ".pdf")
MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10MB


class KnowledgeFileParseError(Exception):
    """文件解析失败异常，message 面向用户可读。"""


@dataclass
class ParsedKnowledgeFile:
    """文件解析结果。"""

    title: str = ""
    text: str = ""
    file_type: str = ""
    source_filename: str = ""
    warnings: list[str] = field(default_factory=list)


def _get_extension(filename: str) -> str:
    """返回小写扩展名（含点），如 .txt。"""
    name = filename or ""
    # 只取最后一个 . 之后部分
    dot_idx = name.rfind(".")
    if dot_idx < 0:
        return ""
    return name[dot_idx:].lower()


def _decode_text_bytes(content: bytes) -> str:
    """UTF-8 优先，失败回退 gbk，再失败用 errors=replace 兜底。"""
    for encoding in ("utf-8", "gbk", "utf-16"):
        try:
            return content.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return content.decode("utf-8", errors="replace")


def _extract_markdown_title(text: str) -> str:
    """从 markdown 文本第一行 # 标题 提取标题，无则返回空。"""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^#{1,6}\s+(.+?)\s*$", stripped)
        if m:
            return m.group(1).strip()
        # 第一个非空非标题行就停止
        break
    return ""


def _filename_stem(filename: str) -> str:
    """文件名去掉扩展名。"""
    name = filename or ""
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    dot_idx = base.rfind(".")
    if dot_idx > 0:
        return base[:dot_idx]
    return base


def _parse_txt(filename: str, content: bytes, warnings: list[str]) -> tuple[str, str]:
    text = _decode_text_bytes(content)
    if not text.strip():
        raise KnowledgeFileParseError("文件内容为空，无法提取文本")
    title = _filename_stem(filename)
    return title, text


def _parse_md(filename: str, content: bytes, warnings: list[str]) -> tuple[str, str]:
    text = _decode_text_bytes(content)
    if not text.strip():
        raise KnowledgeFileParseError("文件内容为空，无法提取文本")
    md_title = _extract_markdown_title(text)
    title = md_title or _filename_stem(filename)
    if md_title:
        warnings.append("已从 Markdown 首行标题提取文档标题")
    return title, text


def _parse_docx(filename: str, content: bytes, warnings: list[str]) -> tuple[str, str]:
    try:
        import docx  # python-docx
    except ImportError as exc:
        raise KnowledgeFileParseError(
            "解析 .docx 需要安装 python-docx 依赖，当前环境未安装"
        ) from exc
    import io

    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:  # noqa: BLE001
        raise KnowledgeFileParseError(f"docx 文件解析失败：{exc}") from exc

    paragraphs: list[str] = []
    for para in document.paragraphs:
        text = (para.text or "").strip()
        if text:
            paragraphs.append(text)

    full_text = "\n".join(paragraphs)
    if not full_text.strip():
        raise KnowledgeFileParseError("docx 文件未提取到任何文本内容")

    # 优先用第一个非空段落作为标题
    title = paragraphs[0] if paragraphs else _filename_stem(filename)
    # 标题过长则截断
    if len(title) > 100:
        title = title[:100]
    return title, full_text


def _parse_pdf(filename: str, content: bytes, warnings: list[str]) -> tuple[str, str]:
    try:
        import pypdf
    except ImportError as exc:
        raise KnowledgeFileParseError(
            "解析 .pdf 需要安装 pypdf 依赖，当前环境未安装"
        ) from exc
    import io

    try:
        reader = pypdf.PdfReader(io.BytesIO(content))
    except Exception as exc:  # noqa: BLE001
        raise KnowledgeFileParseError(f"PDF 文件解析失败：{exc}") from exc

    if len(reader.pages) == 0:
        raise KnowledgeFileParseError("PDF 文件没有页面内容")

    page_texts: list[str] = []
    for index, page in enumerate(reader.pages):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"第 {index + 1} 页文本提取失败：{exc}")
            continue
        if page_text.strip():
            page_texts.append(page_text)

    full_text = "\n".join(page_texts).strip()
    if not full_text:
        raise KnowledgeFileParseError(
            "PDF 未提取到可复制文本，可能为扫描版/图片版 PDF，暂不支持 OCR"
        )

    title = _filename_stem(filename)
    return title, full_text


def parse_knowledge_file(filename: str, content: bytes) -> ParsedKnowledgeFile:
    """解析上传的文件，返回 ParsedKnowledgeFile。

    参数：
        filename: 原始文件名（含扩展名）
        content:  文件二进制内容

    异常：
        KnowledgeFileParseError: 文件类型不支持 / 内容为空 / 解析失败 / PDF 无可提取文本
    """
    if not filename:
        raise KnowledgeFileParseError("文件名为空")

    ext = _get_extension(filename)
    if ext not in SUPPORTED_EXTENSIONS:
        raise KnowledgeFileParseError(
            f"不支持的文件类型：{ext or '未知'}，仅支持 {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    if not content:
        raise KnowledgeFileParseError("文件内容为空")

    if len(content) > MAX_FILE_SIZE_BYTES:
        raise KnowledgeFileParseError(
            f"文件过大（{len(content)} 字节），上限 {MAX_FILE_SIZE_BYTES // 1024 // 1024}MB"
        )

    warnings: list[str] = []
    file_type = ext.lstrip(".")  # txt / md / docx / pdf

    if ext == ".txt":
        title, text = _parse_txt(filename, content, warnings)
    elif ext == ".md":
        title, text = _parse_md(filename, content, warnings)
    elif ext == ".docx":
        title, text = _parse_docx(filename, content, warnings)
    elif ext == ".pdf":
        title, text = _parse_pdf(filename, content, warnings)
    else:  # pragma: no cover - 已被 SUPPORTED_EXTENSIONS 校验拦截
        raise KnowledgeFileParseError(f"不支持的文件类型：{ext}")

    return ParsedKnowledgeFile(
        title=title,
        text=text,
        file_type=file_type,
        source_filename=filename,
        warnings=warnings,
    )


def is_supported_filename(filename: str) -> bool:
    """文件名扩展名是否受支持。"""
    return _get_extension(filename) in SUPPORTED_EXTENSIONS
