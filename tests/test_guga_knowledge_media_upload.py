from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_retrieval import KnowledgeRetrieval
from app.guga.media_transcription import TranscriptionResult
from app.guga.research_service import build_research_bundle
from app.guga.account_loader import GugaAccountRules
from app.guga.writer_service import GugaWriterService


@pytest.fixture()
def kb(tmp_path: Path) -> KnowledgeBase:
    instance = KnowledgeBase(tmp_path / "guga_knowledge", workspace_id="media-test")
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
    monkeypatch.setattr(route_module, "knowledge_base_for", lambda workspace_id: kb)
    monkeypatch.setattr(route_module, "knowledge_retrieval_for", lambda workspace_id: retrieval)
    from app.main import app

    return TestClient(app)


def _media_file(filename: str, content: bytes, content_type: str = "audio/wav"):
    return (filename, io.BytesIO(content), content_type)


def test_upload_media_not_configured_saves_original_and_metadata(
    client: TestClient,
    kb: KnowledgeBase,
    monkeypatch,
) -> None:
    from app.api.v1 import guga_knowledge as route_module

    monkeypatch.setattr(
        route_module,
        "transcribe_media_file",
        lambda path: TranscriptionResult(status="not_configured", error="当前电脑还没有配置本地转写工具"),
    )

    resp = client.post(
        "/api/v1/guga-knowledge/upload-media?workspace_id=media-test",
        files={"file": _media_file("客户直播口播.wav", b"RIFF....WAVEfmt ")},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["document_id"]
    assert body["source_type"] == "audio"
    assert body["transcription_status"] == "not_configured"
    assert "未配置" in body["message"] or "配置本地转写工具" in body["message"]

    doc = kb.get_document(body["document_id"])
    assert doc is not None
    assert doc["original_file_name"] == "客户直播口播.wav"
    assert doc["original_file_path"].startswith(f"media/{body['document_id']}/")
    assert doc["transcription_status"] == "not_configured"
    assert kb._media_original_path(body["document_id"], ".wav").exists()


def test_upload_media_completed_transcript_enters_chunks_search_retrieve_bundle_and_writer_prompt(
    client: TestClient,
    kb: KnowledgeBase,
    retrieval: KnowledgeRetrieval,
    monkeypatch,
) -> None:
    from app.api.v1 import guga_knowledge as route_module

    transcript = "客户直播转写：高端女装通勤穿搭要强调轻奢质感、办公室场景和真实面料体验。"
    monkeypatch.setattr(
        route_module,
        "transcribe_media_file",
        lambda path: TranscriptionResult(status="completed", text=transcript),
    )

    resp = client.post(
        "/api/v1/guga-knowledge/upload-media?workspace_id=media-test",
        files={"file": _media_file("高端女装直播.mp4", b"\x00\x00\x00\x18ftypmp42", "video/mp4")},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    doc_id = body["document_id"]
    assert body["source_type"] == "video"
    assert body["transcription_status"] == "completed"
    assert "高端女装通勤穿搭" in body["transcript_preview"]
    assert kb._transcript_path(doc_id).read_text(encoding="utf-8") == transcript

    detail = client.get(f"/api/v1/guga-knowledge/documents/{doc_id}?workspace_id=media-test")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["transcription_status"] == "completed"
    assert "真实面料体验" in detail_body["content"]

    search_hits = kb.search("高端女装 通勤")
    assert search_hits
    assert search_hits[0]["document_id"] == doc_id

    retrieved = retrieval.retrieve("高端女装 通勤", limit=5)
    assert retrieved
    assert retrieved[0]["document_id"] == doc_id

    bundle = build_research_bundle("高端女装 通勤", knowledge_retrieval=retrieval)
    assert bundle["knowledge_hits"]
    assert "高端女装通勤穿搭" in bundle["knowledge_hits"][0]["chunk_text"]

    writer = GugaWriterService(
        GugaAccountRules(
            account_dir=Path("."),
            account_profile="本地演示账号",
            quality_gates="不要编造事实",
            voice_profile={"persona": {"brand_name": "演示品牌"}},
            banned_lexicon={"banned": []},
            content_matrix={},
            task_schema={},
            visual_style={},
        )
    )
    prompt = writer._build_article_prompt(
        {"title": "高端女装通勤内容"},
        json.dumps(bundle, ensure_ascii=False),
    )
    assert "高端女装直播" in prompt
    assert "办公室场景" in prompt


def test_old_document_without_media_fields_still_reads(kb: KnowledgeBase) -> None:
    kb.ensure_dirs()
    doc_id = "oldmedia01"
    (kb.documents_dir / f"{doc_id}.json").write_text(
        json.dumps(
            {
                "document_id": doc_id,
                "title": "旧资料",
                "source_type": "manual",
                "created_at": "2026-01-01T00:00:00+00:00",
                "chunk_count": 0,
                "char_count": 2,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    doc = kb.get_document(doc_id)
    assert doc is not None
    assert doc["original_file_path"] == ""
    assert doc["transcription_status"] == ""
    assert doc["transcription_error"] == ""


def test_upload_media_rejects_unsupported_extension(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/guga-knowledge/upload-media?workspace_id=media-test",
        files={"file": _media_file("evil.exe", b"not media", "application/octet-stream")},
    )
    assert resp.status_code == 415
    assert "不支持" in resp.json()["detail"]


def test_delete_media_document_removes_original_file(kb: KnowledgeBase) -> None:
    doc = kb.create_document(
        title="临时音频",
        content="媒体文件已保存，转写未完成。",
        source_type="audio",
        document_id="media-delete-test",
        extra_metadata={
            "original_file_name": "demo.wav",
            "original_file_path": "media/media-delete-test/original.wav",
            "transcription_status": "not_configured",
        },
    )
    original_path = kb._media_original_path(doc["document_id"], ".wav")
    original_path.parent.mkdir(parents=True, exist_ok=True)
    original_path.write_bytes(b"RIFF....WAVE")

    assert original_path.exists()
    assert kb.delete_document(doc["document_id"]) is True
    assert not original_path.exists()
    assert not original_path.parent.exists()
