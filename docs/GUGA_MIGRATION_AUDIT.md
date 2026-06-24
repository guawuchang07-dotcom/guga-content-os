# Guga Content OS Migration Audit

Updated: 2026-06-18

## Scope

This audit covers the local `guga-content-os` branch created from `origin/v1` of `https://gitee.com/mood6666/graph_xiaohongshu.git`, plus the existing Guga AI Lab assets under `D:\guga-ai-lab`.

The goal is not to copy the old script pipeline into the new app. The goal is to keep the new app's FastAPI, Vue, LangGraph, checkpoint, auth, gallery, platform, poster, and calendar foundation, then migrate Guga AI Lab's account rules, model routing, quality gates, visual system, review loop, and publish package workflow into that foundation.

## Current Project Baseline

### Repository

- Workspace: `C:\Users\ftgjh\Documents\懂王ai`
- Branch: `guga-content-os`
- Upstream baseline: `origin/v1`
- Python syntax check: `python -m compileall -q app tests` passed.
- Frontend build: `npm ci && npm run build` in `frontend` passed.
- Python tests: not run because the current Python environment does not have `pytest` installed.

### Backend

- Framework: FastAPI.
- Entry point: `app/main.py`.
- Config: `app/core/config.py`, using pydantic settings and `.env`.
- Database: SQLAlchemy async engine in `app/core/db.py`.
- Checkpointer: `AsyncPostgresSaver` in `app/graph/utils.py`.
- Auth: JWT bearer auth in `app/api/v1/auth.py` and `app/dependencies/auth.py`.
- Static files: mounted at `/static`.

### Registered API Modules

- `auth`: login/register/me.
- `workflow`: current LangGraph workflow.
- `image`: simple image generation endpoint.
- `poster`: poster/image generation and editing.
- `batch`: batch poster jobs.
- `gallery`: generated work library.
- `brand`: user brand kit.
- `user_template`: template CRUD.
- `profile`: profile/preferences.
- `image_model`: shared image model config.
- `platform`: multi-platform copy adaptation.
- `calendar`: content calendar.
- `prompt`: prompt library.

### Current LangGraph Shape

Current graph code is still the early article workflow:

```text
START
-> topic_selection subgraph
   -> plan_topics
   -> human_select_topic interrupt
-> write_draft
-> human_review interrupt
   -> approve: extract_visuals -> generate_images -> END
   -> reject: write_draft
```

Key files:

- Graph: `app/graph/workflow.py`
- State: `app/graph/state.py`
- Topic subgraph: `app/graph/subgraphs/topic_selection.py`
- Planner node: `app/graph/nodes/planner.py`
- Writer node: `app/graph/nodes/writer.py`
- Visual nodes: `app/graph/nodes/visualizer.py`
- Workflow API: `app/api/v1/workflow.py`

Important finding: `v1` already has platform adaptation, poster generation, gallery, templates, brand kit, and calendar APIs, but those capabilities are not integrated into the LangGraph workflow yet. They are separate REST features.

### Current State Schema

Current `AgentState` is small and stores large content inline:

```python
topic_direction: str
generated_topics: list[str]
selected_topic: str
article_content: str
review_feedback: str
review_status: Literal["pending", "approved", "rejected"]
revision_count: int
visual_points: list[str]
image_urls: list[str]
status: str
error: str
node_metrics: list[NodeMetric]
```

For Guga migration, this must evolve toward refs and structured metadata rather than storing all large artifacts directly in checkpoint state.

### Existing Storage That Can Be Reused

- `platform_variants`: can store per-platform drafts and user edits.
- `poster_generations`: can store generated covers and cards.
- `poster_templates`: can store reusable visual templates.
- `style_tags`: can hold reusable visual prompt fragments.
- `brand_kits`: can represent Guga account identity if imported cleanly.
- `calendar_events` and `calendar_plans`: can support content scheduling.
- `prompt_snippets`: can store reusable prompt fragments.
- `image_model_configs`: can store shared provider configs.

### Storage Missing For Guga Workflow

The new app does not yet have first-class tables for:

- Content task records.
- Article draft versions.
- Review decisions and revision history.
- Research bundle references.
- Quality reports.
- Claims-to-verify.
- Visual plans.
- Publish packages and manifests.
- Publish jobs and platform post results.
- Long-term account memory and performance snapshots.

These should not be hidden only inside LangGraph checkpoints.

## Guga Assets Reviewed

### Account Rules

Source directory:

```text
D:\guga-ai-lab\account
```

Reviewed files:

- `account_profile.md`
- `voice_profile.json`
- `banned_lexicon.json`
- `content_matrix.json`
- `quality_gates.md`
- `task_schema.json`
- `visual_style.json`

These should be treated as a dynamic account rules package. Do not hard-code their contents into Python prompts.

### Model Contracts

Current Guga writer script:

```text
D:\guga-ai-lab\scripts\invoke_guga_writer.mjs
```

It calls OpenAI-compatible chat completions:

```text
POST {GUGA_CLAUDE_BASE_URL}/v1/chat/completions
```

Current Guga image script:

```text
D:\guga-ai-lab\scripts\invoke_guga_image.mjs
```

It uses:

```text
LCONAI_BASE_URL
LCONAI_API_KEY
IMAGE_MODEL=gpt-image-2
```

Important gap: the current new app's `poster_service` supports OpenAI-compatible image generation, but not reference-image `/images/edits`. Guga's visual rules require `D:\guga-ai-lab\assets\persona\guga_persona_reference.png` for character-consistent Guga covers. The Image 2 provider adapter must support reference images.

### Proven Guga Pipeline

Reviewed:

- `scripts/run_guga_topic_pipeline.mjs`
- `scripts/check_quality_gates.mjs`
- `scripts/create_visual_pack_config.mjs`
- `scripts/package_publish_package.ps1`
- `scripts/generate_review_page.mjs`
- `scripts/apply_review_notes.mjs`

Reusable design decisions:

- Staged writing works better than one giant call.
- Stage 1 writes the long-form article.
- Stage 2 adapts to X/Twitter and Xiaohongshu.
- Stage 3 produces titles, summary, claims, image suggestions, and platform notes.
- Quality gates are rules-first and do not pretend to prove facts.
- Visual style routes by platform/content type:
  - `social_high_click`
  - `premium_infographic`
- Publish package is the right MVP boundary before true auto-publishing.

## Capability Mapping

| Guga capability | Current v1 support | Migration action |
| --- | --- | --- |
| Account profile and voice rules | Brand kit only, not rule-file based | Add account rules loader and schema validation |
| Topic scoring by content matrix | Not present | Add topic candidate schema and scoring node |
| Human topic choice | Present via interrupt | Extend interrupt payload to rich topic cards |
| Research bundle | Not present | Add research refs and artifact storage |
| Sonnet staged writing | Not present | Add Claude writer provider and writing subgraph |
| Quality gates | Not present in app | Port rules to Python service or invoke script initially |
| Human content review | Present but minimal | Replace preview-only review with structured review payload |
| Platform adaptation | Present as REST API | Integrate into graph and align Guga platform IDs |
| Visual style routing | Partially present as poster styles | Add Guga visual router from `visual_style.json` |
| GPT Image 2 text covers | Partially present | Add LCONAI-compatible adapter and reference-image edits |
| Publish package | Not present | Add publish package service and DB records |
| True platform publish | Not present | Defer; generate publish package first |
| Performance review | Not present | Defer until publish records exist |
| Video | Only in `v2-vedio`, not this branch | Defer to P5 |

## Recommended Target Graph

First implementation should stay smaller than the final dream graph:

```text
load_account_context
-> discover_or_generate_topics
-> score_topics
-> human_select_topic interrupt
-> build_research_bundle
-> writing_subgraph
-> quality_subgraph
-> human_review_content interrupt
-> platform_adaptation_subgraph
-> visual_subgraph
-> human_review_publish_package interrupt
-> build_publish_package
-> END
```

Deferred until later:

- Real multi-platform posting.
- Metrics collection from platforms.
- Long-term performance feedback loop.
- Video subgraph.

## Recommended State

Use a new state instead of extending the current `AgentState` endlessly:

```python
class ContentState(TypedDict, total=False):
    task_id: str
    user_id: str
    account_id: str
    topic_direction: str
    topic_candidates: list[dict]
    selected_topic: dict
    research_bundle_ref: str
    article_ref: str
    platform_draft_refs: dict[str, str]
    quality_report_ref: str
    quality_summary: dict
    claims_to_verify: list[dict]
    review_decision: dict
    visual_plan_ref: str
    generated_assets: list[dict]
    publish_package_ref: str
    publish_targets: list[str]
    token_usage: dict[str, int]
    retry_counts: dict[str, int]
    node_metrics: list[dict]
    errors: list[dict]
    status: str
```

State should store refs, status, and structured summaries. Long articles, raw research, images, and package files should live in DB/file storage.

## Proposed New Backend Modules

### Providers

- `app/providers/claude_writer.py`
  - Reads `GUGA_CLAUDE_BASE_URL`, `GUGA_CLAUDE_MODEL`, `GUGA_CLAUDE_API_KEY`.
  - Calls OpenAI-compatible `/v1/chat/completions`.
  - Returns content and usage.

- `app/providers/guga_image.py`
  - Reads `LCONAI_BASE_URL`, `LCONAI_API_KEY`, `IMAGE_MODEL`.
  - Supports `/images/generations`.
  - Supports `/images/edits` with reference image multipart upload.
  - Returns saved static paths and usage metadata.

### Account

- `app/guga/account_loader.py`
  - Loads account rules from `GUGA_ACCOUNT_DIR`, defaulting to `D:\guga-ai-lab\account`.
  - Validates required files exist.
  - Exposes profile, voice, banned lexicon, content matrix, visual style.

### Workflow Services

- `app/guga/artifacts.py`
  - Creates per-task folders.
  - Writes and reads refs for research, drafts, visual plans, packages.

- `app/guga/quality.py`
  - Ports `check_quality_gates.mjs` logic or wraps it initially.
  - Produces structured quality status and markdown report.

- `app/guga/visual_planner.py`
  - Implements `social_high_click` vs `premium_infographic` routing.
  - Uses `visual_style.json`.
  - Builds detailed Image 2 prompts.

- `app/guga/publish_package.py`
  - Builds publish package manifest.
  - Produces text, image, audit, source refs.

### Graph

- `app/graph/guga_state.py`
- `app/graph/guga_workflow.py`
- `app/graph/subgraphs/research.py`
- `app/graph/subgraphs/writing.py`
- `app/graph/subgraphs/quality.py`
- `app/graph/subgraphs/visual.py`
- `app/graph/subgraphs/distribution.py`

## Proposed New Database Tables

Use migrations or guarded `create_all` additions:

- `content_tasks`
  - task id, user id, account id, title/topic, pillar, truth label, status, current checkpoint thread id.
- `content_artifacts`
  - task id, kind, version, path/url, mime type, metadata.
- `content_reviews`
  - task id, stage, decision, notes, reviewer, created at.
- `content_versions`
  - task id, platform/kind, version, parent version, artifact ref, model/provider metadata.
- `quality_reports`
  - task id, status, summary, report ref, claims JSON.
- `publish_packages`
  - task id, manifest ref, status, created at.
- `publish_jobs`
  - package id, platform, publish job id, status, post URL, idempotency key.

## P0 Findings And Risks

1. `v1` Graph is still narrow. Most advanced product features are outside LangGraph.
2. `BrandKit` exists in `app/models/brand.py`, but `app/models/__init__.py` does not import it. Depending on import order, `brand_kits` may not be created by `Base.metadata.create_all`.
3. The frontend profile functions still contain mock implementations in `frontend/src/api.js`.
4. The image provider names differ between projects:
   - New app: `GPT_IMAGE_API_KEY`, `GPT_IMAGE_BASE_URL`, `GPT_IMAGE_MODEL`.
   - Guga: `LCONAI_API_KEY`, `LCONAI_BASE_URL`, `IMAGE_MODEL`.
5. Current OpenAI-compatible image path lacks reference-image edit support, which Guga covers require.
6. Platform IDs differ:
   - New app: `xiaohongshu`, `douyin`, `wechat`, `bilibili`, `weibo`.
   - Guga schema: `x-twitter`, `xiaohongshu`, `wechat`, `shipinhao`, `bilibili`.
7. Current workflow stores article text inline in checkpoint state. Guga workflow should store artifact refs.
8. True auto-publishing is not implemented and should not be claimed.
9. No `.env.example` exists in the local `v1` tree after checkout, while README shows sample env values.
10. Python test runner is missing in the current environment, so test coverage was not verified.

## Migration Plan

### P1: Foundation

1. Add `.env.example` with placeholders only.
2. Import `BrandKit` in `app/models/__init__.py`.
3. Add Guga config settings:
   - `GUGA_ACCOUNT_DIR`
   - `GUGA_ARTIFACT_ROOT`
   - `GUGA_CLAUDE_BASE_URL`
   - `GUGA_CLAUDE_MODEL`
   - `GUGA_CLAUDE_API_KEY`
   - `LCONAI_BASE_URL`
   - `LCONAI_API_KEY`
   - `IMAGE_MODEL`
4. Add account rules loader.
5. Add Claude writer provider.
6. Add Image 2 provider with reference-image support.

Status update on 2026-06-18:

- Added `app/guga/account_loader.py` for dynamic loading of the Guga account rules package.
- Added `app/providers/claude_writer.py` for the OpenAI-compatible Sonnet writer contract.
- Added `app/providers/guga_image.py` for the LCONAI / GPT Image 2 images contract, including reference-image `/images/edits`.
- Added `.env.example` placeholders for Guga config without real keys.
- Added `GUGA_*` / `LCONAI_*` settings in `app/core/config.py`.
- Imported `BrandKit` in `app/models/__init__.py` so metadata registration includes the brand kit table.

### P2: Guga Graph MVP

1. Add `ContentState`.
2. Add Guga workflow behind new endpoints, leaving current workflow intact initially.
3. Add rich topic cards and topic scoring.
4. Add staged writing subgraph.
5. Add quality subgraph with finite retries.
6. Add structured content review interrupt.

Status update on 2026-06-18:

- Added `app/graph/guga_state.py` with `ContentState`, topic cards, and artifact refs.
- Added `app/guga/artifacts.py` to write large JSON/Markdown artifacts under `static/guga_artifacts` and keep only refs in state.
- Added `app/guga/topic_service.py` for deterministic topic card generation and scoring from `content_matrix.json`.
- Added `app/guga/visual_planner.py` for `social_high_click` / `premium_infographic` routing from `visual_style.json`.
- Added `app/graph/guga_workflow.py`, an additive MVP graph:
  `load_account_context -> generate_topic_candidates -> human_select_topic interrupt -> build_research_bundle -> run_staged_writing -> run_quality_gates -> human_review_content interrupt -> END`.
- Added `app/api/v1/guga_workflow.py` and registered it at `/api/v1/guga-workflow`.
- Added `app/guga/writer_service.py` for the staged writing contract. It calls Sonnet through `ClaudeWriterProvider` when configured and writes explicit placeholder artifacts when not configured.
- Added `app/guga/quality_service.py` for rules-first quality gates. It checks style, structure, banned terms, regex patterns, readability, hook/CTA, claims-to-verify, and research bundle presence. It does not claim factual correctness.
- Existing `/api/v1/workflow` remains unchanged.

Current Guga MVP endpoints:

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/guga-workflow/start` | Start a Guga task and return scored topic cards plus interrupt info |
| GET | `/api/v1/guga-workflow/state/{thread_id}` | Read checkpoint state |
| POST | `/api/v1/guga-workflow/resume/{thread_id}` | Resume topic selection with `selected_topic_id`, or resume content review with `approve`, `request_changes`, or `reject` |

Current MVP boundary:

- Sonnet writing call is wired through a Provider, but falls back to explicit placeholder artifacts when credentials are not configured.
- No Image 2 generation call yet.
- No real platform publishing.
- Research bundle is still a placeholder artifact so the ref-based state shape is validated before adding network search and fact checking.

### P3: Visual And Publish Package

1. Add visual router from `visual_style.json`.
2. Generate cover prompts and visual plan refs.
3. Generate Image 2 cover/card assets with persona reference.
4. Add publish package builder.
5. Add final publish package review interrupt.

Status update on 2026-06-18:

- Added `app/guga/visual_service.py` to create visual plans and optionally call Image 2 through `GugaImageProvider`.
- Visual generation is fail-safe: if the image provider is not configured, or a required persona reference image is missing, the workflow records a `skipped` asset with the reason instead of pretending an image exists.
- Added `app/guga/publish_package.py` to build a local review package with:
  - `text/`
  - `images/`
  - `audit/`
  - `source/`
  - `revision/`
  - `manifest.json`
  - `README.md`
  - `review_notes.md`
- Updated `app/graph/guga_workflow.py` so approved content proceeds to:
  `run_visual_generation -> build_publish_package -> human_review_publish_package interrupt`.
- Updated `/api/v1/guga-workflow/resume/{thread_id}` responses to include `visual_plan_ref`, `generated_assets`, `publish_package_ref`, and `publish_targets`.

Current P3 boundary:

- Image 2 generation is wired but only runs when `LCONAI_API_KEY` and related settings are configured.
- The final publish package review records a decision only. It does not publish to any platform.
- The publish package is the MVP boundary before implementing idempotent platform adapters.

### P4: Product UI

1. Rework `WorkflowPage.vue` around Guga stages.
2. Add review panels for:
   - topic candidates
   - research bundle
   - long article
   - quality report
   - platform drafts
   - visual plan and assets
   - publish package
3. Keep Poster, Gallery, Platform, Calendar pages as secondary tools.

### P5: Distribution And Memory

1. Add publish job records with idempotency keys.
2. Add manual publish status updates first.
3. Add platform adapters only where feasible.
4. Add performance review and long-term memory.
5. Consider video subgraph after the text-image loop is stable.

## First MVP Acceptance Criteria

Do not include real auto-publishing in the first MVP. The first MVP is done when a logged-in user can:

1. Start a Guga content task.
2. Load Guga account rules dynamically from `D:\guga-ai-lab\account`.
3. Generate and score rich topic candidates.
4. Select one topic through a LangGraph interrupt.
5. Build a research bundle ref, even if manual/placeholder at first.
6. Run staged Sonnet writing.
7. Run quality gates and show status.
8. Review/approve/request changes through structured interrupt data.
9. Generate platform drafts.
10. Route visual style and generate at least one Image 2 cover with the persona reference.
11. Build a publish package manifest.
12. Resume from checkpoint after a restart or page refresh.

## Do Not Migrate Yet

- Do not move all historical `experiments/` into the new repo.
- Do not port the video branch yet.
- Do not claim automatic platform publishing.
- Do not paste real keys into docs, logs, frontend, or commits.
- Do not hard-code the account profile into prompts.
- Do not store image base64 or entire research dumps in checkpoint state.
- Do not rely on browser automation for publishing before idempotency records exist.
