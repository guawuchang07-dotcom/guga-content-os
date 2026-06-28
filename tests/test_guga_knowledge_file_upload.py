"""
tests for 私有知识库文件上传（任务包 11）
覆盖：txt/md/docx/pdf 上传成功、不支持类型、空文件、超大文件、PDF 无文本、
      自动分类标签、list/detail 返回来源字段、retrieve 检索、原有文本导入不坏。
"""
from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_file_parser import (
    MAX_FILE_SIZE_BYTES,
    KnowledgeFileParseError,
    parse_knowledge_file,
)
from app.guga.knowledge_retrieval import KnowledgeRetrieval


# ========== fixtures ==========

@pytest.fixture()
def kb(tmp_path: Path) -> KnowledgeBase:
    base = tmp_path / "guga_knowledge"
    instance = KnowledgeBase(base)
    instance.ensure_dirs()
    return instance


@pytest.fixture()
def retrieval(kb: KnowledgeBase) -> KnowledgeRetrieval:
    return KnowledgeRetrieval(kb)


@pytest.fixture()
def client(kb: KnowledgeBase, retrieval: KnowledgeRetrieval, monkeypatch) -> TestClient:
    from app.api.v1 import guga_knowledge as route_module
    monkeypatch.setattr(route_module, "knowledge_base", kb)
    monkeypatch.setattr(route_module, "knowledge_retrieval", retrieval)
    from app.main import app
    return TestClient(app)


# ========== 辅助：构造上传文件 ==========

def _make_file(filename: str, content: bytes):
    """构造 Starlette UploadFile 需要的 (filename, file, content_type) 三元组。"""
    return (filename, io.BytesIO(content), "application/octet-stream")


def _docx_bytes(text_paragraphs: list[str]) -> bytes:
    """用 python-docx 构造一个真实 docx 文件字节。"""
    import docx

    buf = io.BytesIO()
    document = docx.Document()
    for para in text_paragraphs:
        document.add_paragraph(para)
    document.save(buf)
    return buf.getvalue()


def _pdf_bytes(text: str) -> bytes:
    """用 pypdf 构造一个带可提取文本的 PDF 文件字节。"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        pytest.skip("reportlab 未安装，跳过 PDF 构造测试")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    # 简单按行写入
    y = 800
    for line in text.splitlines():
        c.drawString(40, y, line)
        y -= 20
        if y < 40:
            c.showPage()
            y = 800
    c.save()
    return buf.getvalue()


def _empty_pdf_bytes() -> bytes:
    """构造一个无文本的 PDF（只有空白页）。"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        pytest.skip("reportlab 未安装，跳过空 PDF 构造测试")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.showPage()
    c.save()
    return buf.getvalue()


# ========== 1. 上传 txt 成功 ==========

def test_upload_txt_success(client: TestClient) -> None:
    content = "这是产品介绍文档。\n我们的产品支持数字人客服，可以全天候接待客户。"
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("产品介绍.txt", content.encode("utf-8"))},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["document_id"]
    assert body["title"] == "产品介绍"
    assert body["source_type"] == "file_upload"
    assert body["source_filename"] == "产品介绍.txt"
    assert body["file_type"] == "txt"
    assert body["chunk_count"] >= 1
    assert body["created_at"]


# ========== 2. 上传 md 成功 ==========

def test_upload_md_success(client: TestClient) -> None:
    content = "# 客服话术指南\n\n开场白：您好，欢迎咨询。\n异议处理：我们的产品支持售后。"
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("客服话术.md", content.encode("utf-8"))},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    # md 首行是 # 标题，应提取为标题
    assert body["title"] == "客服话术指南"
    assert body["file_type"] == "md"
    assert body["source_filename"] == "客服话术.md"
    assert "Markdown" in "".join(body.get("warnings", [])) or not body.get("warnings")


# ========== 3. 上传 docx 成功 ==========

def test_upload_docx_success(client: TestClient) -> None:
    try:
        import docx  # noqa: F401
    except ImportError:
        pytest.skip("python-docx 未安装，跳过 docx 上传测试")

    paragraphs = [
        "数字人产品介绍",
        "我们的数字人客服可以全天候接待客户咨询，支持多平台部署。",
        "有效降低人工成本，提升转化率。",
    ]
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("数字人方案.docx", _docx_bytes(paragraphs))},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["file_type"] == "docx"
    assert body["source_filename"] == "数字人方案.docx"
    assert body["chunk_count"] >= 1
    # docx 第一段作为标题
    assert body["title"] == "数字人产品介绍"


# ========== 4. 上传 pdf 成功 ==========

def test_upload_pdf_success(client: TestClient) -> None:
    pdf_bytes = _pdf_bytes("这是 PDF 产品方案。\n数字人客服支持全天候接待。")
    if not pdf_bytes:
        pytest.skip("无法构造 PDF 测试样本")
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("产品方案.pdf", pdf_bytes)},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["file_type"] == "pdf"
    assert body["source_filename"] == "产品方案.pdf"
    assert body["title"] == "产品方案"
    assert body["chunk_count"] >= 1


# ========== 5. 不支持扩展名返回错误 ==========

def test_upload_unsupported_extension(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("data.csv", b"a,b,c\n1,2,3\n")},
    )
    assert resp.status_code in (400, 415), resp.text
    body = resp.json()
    assert "不支持" in body["detail"] or "csv" in body["detail"].lower()


# ========== 6. 空文件返回错误 ==========

def test_upload_empty_file(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("empty.txt", b"")},
    )
    assert resp.status_code == 400, resp.text
    body = resp.json()
    assert "空" in body["detail"]


# ========== 7. 超大文件返回错误 ==========

def test_upload_oversized_file(client: TestClient) -> None:
    # 构造超过 10MB 的内容
    big_content = b"x" * (MAX_FILE_SIZE_BYTES + 1)
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("big.txt", big_content)},
    )
    assert resp.status_code == 413, resp.text
    body = resp.json()
    assert "过大" in body["detail"] or "MB" in body["detail"]


# ========== 8. PDF 无文本返回可读错误 ==========

def test_upload_pdf_no_text(client: TestClient) -> None:
    empty_pdf = _empty_pdf_bytes()
    if not empty_pdf:
        pytest.skip("无法构造空 PDF 测试样本")
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("scan.pdf", empty_pdf)},
    )
    assert resp.status_code == 400, resp.text
    body = resp.json()
    assert "扫描" in body["detail"] or "OCR" in body["detail"] or "可复制" in body["detail"]


# ========== 9. 上传后自动分类和标签生效 ==========

def test_upload_auto_category_and_tags(client: TestClient) -> None:
    content = "数字人客服产品介绍，支持全天候接待客户，降低人工成本，提升转化率。"
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("数字人客服产品.txt", content.encode("utf-8"))},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    # 应命中"产品资料"分类
    assert body["category"] == "产品资料"
    # 应至少打上"数字人"或"客服"标签
    tags = set(body["tags"])
    assert "数字人" in tags or "客服" in tags


# ========== 10. 上传后 list/detail 返回 source_filename/file_type ==========

def test_upload_list_detail_returns_source(client: TestClient) -> None:
    content = "客户案例：某品牌使用数字人客服后，转化率提升 30%。"
    upload_resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("客户案例.txt", content.encode("utf-8"))},
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["document_id"]

    # list
    list_resp = client.get("/api/v1/guga-knowledge/documents")
    assert list_resp.status_code == 200
    docs = list_resp.json()
    target = [d for d in docs if d["document_id"] == doc_id]
    assert target, "上传的文档未出现在列表中"
    assert target[0]["source_filename"] == "客户案例.txt"
    assert target[0]["file_type"] == "txt"

    # detail
    detail_resp = client.get(f"/api/v1/guga-knowledge/documents/{doc_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["source_filename"] == "客户案例.txt"
    assert detail["file_type"] == "txt"


# ========== 11. 上传后 retrieve 能检索到内容 ==========

def test_upload_retrieve_finds_content(client: TestClient) -> None:
    content = "售后支持：我们的产品提供 7x24 小时售后支持，退换货有保障。"
    upload_resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("售后说明.txt", content.encode("utf-8"))},
    )
    assert upload_resp.status_code == 201

    resp = client.get("/api/v1/guga-knowledge/retrieve", params={"q": "售后"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    # 至少有一条命中包含"售后"
    assert any("售后" in r["chunk_text"] for r in body["results"])


# ========== 12. 原有文本导入仍通过 ==========

def test_text_import_still_works(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/guga-knowledge/documents",
        json={
            "title": "手动导入资料",
            "content": "这是手动粘贴导入的内容，用于验证原有接口不坏。",
            "source_type": "manual",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["title"] == "手动导入资料"
    assert body["source_type"] == "manual"
    # 手动导入没有 source_filename/file_type
    assert body.get("source_filename") is None
    assert body.get("file_type") is None


# ========== 13. 用户手填标题覆盖文件名 ==========

def test_upload_user_title_overrides_filename(client: TestClient) -> None:
    content = "测试用户手填标题优先级。"
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("文件名标题.txt", content.encode("utf-8"))},
        params={"title": "用户自定义标题"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["title"] == "用户自定义标题"
    assert body["source_filename"] == "文件名标题.txt"


# ========== 14. 用户手动指定分类和标签 ==========

def test_upload_user_category_and_tags(client: TestClient) -> None:
    content = "一些普通内容，不包含分类关键词。"
    resp = client.post(
        "/api/v1/guga-knowledge/documents/upload",
        files={"file": _make_file("普通.txt", content.encode("utf-8"))},
        params={"category": "行业资料", "tags": "直播,私域"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["category"] == "行业资料"
    assert set(body["tags"]) == {"直播", "私域"}


# ========== 15. 解析模块单元测试 ==========

def test_parse_txt_gbk_fallback() -> None:
    """txt 文件 UTF-8 失败时回退 gbk。"""
    gbk_content = "产品介绍中文内容".encode("gbk")
    parsed = parse_knowledge_file("产品.txt", gbk_content)
    assert parsed.file_type == "txt"
    assert "产品介绍" in parsed.text


def test_parse_unsupported_raises() -> None:
    with pytest.raises(KnowledgeFileParseError):
        parse_knowledge_file("data.xlsx", b"fake content")


def test_parse_empty_raises() -> None:
    with pytest.raises(KnowledgeFileParseError):
        parse_knowledge_file("empty.txt", b"")
