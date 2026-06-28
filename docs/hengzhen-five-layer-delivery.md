# Hengzhen Five-Layer Enterprise AI Employee Training System Delivery

## 1. System Positioning

This module is no longer a plain private knowledge base or RAG demo. It is a local, auditable five-layer enterprise AI employee training system:

1. Raw materials layer: stores uploaded files and manually entered text.
2. Structured knowledge layer: classifies, tags, chunks, and manages entities and relationships.
3. AI retrieval layer: retrieves and recommends relevant knowledge for generation context.
4. Employee usage records layer: records how employees use, cite, and rate knowledge.
5. Agent optimization layer: generates rule-based optimization suggestions from usage data, then applies them only after administrator approval.

The current implementation is deterministic and local-first. It does not call real models, embeddings, publishing APIs, OCR, video parsing, or external platform APIs during the local demo path.

## 2. Implemented Capabilities

- Import text documents into the local private knowledge base.
- Upload txt, md, docx, and text-based pdf files.
- Persist original content, document metadata, chunks, indexes, and workspace-isolated data under `static/guga_knowledge`.
- Auto-classify documents and auto-generate tags by local rules.
- List, view, update, reclassify, delete, and export knowledge documents.
- Search chunks by keyword and retrieve ranked knowledge hits.
- Recommend knowledge before content generation.
- Inject `knowledge_hits` into `research_bundle` while preserving older bundle fields.
- Manage structured entities and relationships.
- Record employee usage events, feedback, and quality scores.
- Generate Agent optimization suggestions from usage records by local rules.
- Require administrator review before applying suggestions.
- Apply suggestions into `active_overrides`, list active overrides, and revert applied suggestions.
- Show the knowledge system entry in `/guga-os-preview`.

## 3. Local Startup

Backend:

```powershell
cd C:\Users\ftgjh\Documents\懂王ai
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8201
```

Frontend:

```powershell
cd C:\Users\ftgjh\Documents\懂王ai\frontend
npm run dev -- --host 127.0.0.1 --port 3000
```

Open:

```text
http://127.0.0.1:3000/guga-os-preview
```

## 4. Demo Path

1. Open `/guga-os-preview`.
2. Import or upload a piece of Hengzhen product, case, sales, FAQ, competitor, industry, or company material.
3. Confirm the raw document appears in the document list.
4. Confirm the document has category, tags, quality status, and chunks.
5. Search or retrieve a query such as `数字人 客服 多平台`.
6. Confirm retrieval results include source document, matched terms, category, tags, and score.
7. Use the recommended knowledge as generation context.
8. Confirm `research_bundle.knowledge_hits` is populated when there is a hit and is `[]` when there is no hit.
9. Create employee usage records for retrieval, citation, generation, or feedback.
10. Generate Agent optimization suggestions from usage records.
11. Administrator reviews a suggestion.
12. Apply the approved suggestion and confirm it appears in `active_overrides`.
13. Revert the applied suggestion and confirm the override is inactive.

If a UI step is not complete enough for a scripted demo, the same path is available through these local APIs:

- `POST /api/v1/guga-knowledge/documents`
- `GET /api/v1/guga-knowledge/documents`
- `GET /api/v1/guga-knowledge/documents/{document_id}`
- `GET /api/v1/guga-knowledge/search`
- `GET /api/v1/guga-knowledge/retrieve`
- `GET /api/v1/guga-knowledge/recommend`
- `GET /api/v1/guga-knowledge/layers`
- `POST /api/v1/guga-knowledge/entities`
- `POST /api/v1/guga-knowledge/relationships`
- `POST /api/v1/guga-knowledge/usage-records`
- `POST /api/v1/agent-optimizations/generate`
- `POST /api/v1/agent-optimizations/{suggestion_id}/review`
- `POST /api/v1/agent-optimizations/{suggestion_id}/apply`
- `GET /api/v1/agent-optimizations/active-overrides`
- `POST /api/v1/agent-optimizations/{suggestion_id}/revert`

## 5. Test Commands

```powershell
cd C:\Users\ftgjh\Documents\懂王ai
git status --short
python -m compileall -q app tests
.\.venv\Scripts\python.exe -m pytest tests -v
.\.venv\Scripts\python.exe -m pytest tests\test_image_model_config.py -v
.\.venv\Scripts\python.exe -m pytest tests\test_poster_service.py -v
cd frontend
npm run build
```

## 6. Known Boundaries

- No real model call is required for the demo path.
- No embedding service is used.
- No external platform API is called.
- No real publishing is triggered.
- No Obsidian sync is performed.
- No OCR, audio parsing, or video parsing is performed.
- PDF support is text extraction only; scanned PDFs are not OCRed.
- Suggestions do not automatically change prompts. They must be reviewed, approved, and applied by an administrator.
- Applied suggestions can be reverted, and reverted overrides are no longer active.
- Workspace data is local file data; production should add backup, retention, access control, and audit hardening.

## 7. Productionization Suggestions

- Add role-based access control for knowledge management, usage records, and optimization approval.
- Add a persistent database or managed object storage for multi-user production environments.
- Add scheduled backup and restore for `static/guga_knowledge`.
- Add explicit audit views for document edits, suggestion review, apply, and revert.
- Add optional embedding retrieval behind a feature flag while preserving keyword retrieval as fallback.
- Add integration-only tests for real providers, kept separate from local release regression.
- Add observability for retrieval hit rate, suggestion acceptance rate, and reverted override rate.
