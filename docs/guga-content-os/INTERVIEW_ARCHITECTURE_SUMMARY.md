# Guga Content OS Interview And Architecture Summary

Updated: 2026-06-22

## One Sentence

这是一个基于 FastAPI、Vue 和 LangGraph 的 AI 自媒体运营工作台，把账号规则、选题评分、写稿、质量闸门、视觉路由、人工审稿、发布包和版本回滚做成可恢复、可审计的人机协作流程。

对外展示名建议使用：

```text
AI 自媒体运营工作台
```

`Guga Content OS` 只作为内部项目记忆和账号规则代号，不建议放在前端第一屏标题里。

## What This Project Solves

传统自媒体自动化脚本的问题是：流程不可恢复、产物不可追踪、人工修改容易丢、模型调用成本不可控、发布前缺少安全闸门。

这个项目的目标不是做一个“全自动发文脚本”，而是做一个内容生产操作系统：

- 一个任务从选题到发布包形成完整状态流。
- 大正文、JSON、图片和发布包落到 artifact 文件，而不是塞进 LangGraph state。
- 关键节点用人工 interrupt 控制：选题、内容审稿、最终发布审核。
- 所有 artifact 支持查看、编辑、保存、历史快照、diff、回滚。
- 真实发布前只生成本地 publish package，避免副作用和重复发布。

## Current Demo Capabilities

当前 `/guga-os-preview` 已经不是纯 mock 页面，也不是纯技术调试台，而是接入真实 Guga API 的产品化演示工作台。

页面分工：

```text
/guga-os-preview    面向面试和作品集的 AI 自媒体运营工作台
/guga-os-technical  面向开发和深度审稿的技术审稿台
```

本地地址：

```text
Frontend: http://127.0.0.1:3000/guga-os-preview
Backend:  http://127.0.0.1:8201
```

已完成能力：

- `/guga-os-preview` 第一屏已经改成三栏：
  - 左侧任务进度。
  - 中间 Agent 对话和长文本输入。
  - 右侧生成结果预览。
- 技术细节默认隐藏，通过左右两侧 hover panel 展开。
- 启动 Guga workflow。
- 生成 topic candidates 并展示评分。
- 通过 `resume` 完成人工选题。
- 生成并展示 `research_bundle_ref`、`article_ref`、`platform_draft_refs`、`quality_report_ref`、`visual_plan_ref`、`publish_package_ref`。
- `research_bundle_ref` 不再只是 TODO 占位，已包含输入摘要、URL 来源、网页标题/描述/正文片段、用户粘贴资料、初步事实、待核查事实和抓取失败记录。
- URL 抓取只允许普通 `http/https`，有超时和响应大小限制，不执行 JS，并阻止 localhost、内网 IP、`file://` 和明显本地域名。
- 规则式 claim extraction 已接入，优先标记数字、日期、公司/模型名、绝对化判断和明确结论句。
- 默认生成 4 个平台草稿：
  - 小红书。
  - 公众号。
  - 抖音图文。
  - X/Twitter。
- 默认生成 4 个平台封面方案；真实图片 provider 未配置时展示 skipped asset。
- 内容审核支持 `approve / request_changes / reject`。
- 最终发布包审核支持 `approve`，但不触发真实平台发布。
- Artifact viewer 可读取 `.md / .txt / .json` 内容。
- Article、平台草稿、视觉计划、质量报告、发布包 manifest 可编辑保存。
- 写回 artifact 前会创建 `.history/*.bak`。
- 可重建本地 publish package。
- 可查看 artifact 历史版本、diff，并回滚到历史版本。
- 可查看 artifact 审计时间线，记录保存、回滚、重建发布包、版本标记等操作。
- 可给版本打标签，例如“初稿”“人工精修版”“发布前版本”“回滚版本”。
- 可对任意两个版本做 diff，不再只能比较“历史版本 vs 当前版本”。
- 前端支持 API 错误展示，不会因为后端未启动直接白屏。
- 右侧生成结果预览已经按平台使用不同审稿展示：主稿长文、小红书笔记、公众号文章、抖音图文文案、X/Twitter thread、封面方案、发布包分组。
- 质量报告已从技术字段改成白话卡片，覆盖总体状态、AI 腔、禁用词、Hook、CTA、事实核查和可读性风险；事实核查部分会显示待人工确认数量、仅由用户输入支撑的事实、抓取失败链接。
- `/guga-os-technical` 打开 research bundle 时可结构化查看来源摘要、事实清单、待核查清单和抓取失败，而不是只看原始 JSON。
- `/guga-os-technical` 打开 research bundle 后还可以逐条审核 claim：标记为待确认、已确认、有争议或已移除，填写审核备注，保存后写入 `.history` 和 `.audit`。
- 来源会显示 `source_type` 和可信度提示，例如官方文档、用户粘贴、抓取失败；这只是风险提示，不等于系统自动判断事实真假。
- `/guga-os-preview` 只展示白话事实确认摘要，例如待确认、已确认、有争议、已移除和高风险来源数量，不把 claim 表格摊在产品第一屏。
- publish package manifest 已包含 `audit.fact_review_summary`，记录本地发布包生成时的事实确认摘要；它不代表已经真实发布。
- publish package manifest 已包含 `pre_publish_gate`：有争议 claim 会让闸门进入 blocked，待确认 claim 会进入 review，已移除但仍残留在正文或平台草稿里的事实会被拦截。
- 最终发布包审核时，如果 `pre_publish_gate.status = blocked`，`POST /api/v1/guga-workflow/resume/{thread_id}` 的 approve 会返回 409，并写入 `blocked_publish_attempt` 审计记录；review 状态仍允许人工继续本地审核。
- `/guga-os-preview` 会用白话展示发布前确认摘要；`/guga-os-technical` 会展示具体 disputed / pending / removed 残留 claim 和 `pre_publish_gate_evaluated` 审计时间线。
- 稳定演示包已接入：产品台可以点击「载入演示案例」，技术台可以点击「打开最新演示」或「重新生成演示」。
- 稳定演示通过 `POST /api/v1/guga-workflow/demo/seed` 和 `GET /api/v1/guga-workflow/demo/latest` 创建或读取 demo workflow state，返回结构与普通 `/state/{thread_id}` 一致。
- 稳定演示固定写入 research bundle、claims、主稿、平台草稿、质量报告、封面方案、skipped assets、publish package、audit log 和 version label；它不抓实时网页、不依赖真实模型 key、不触发真实平台发布。
- 真实 provider 最小样本路径已接入：provider adapter 可以做受控真实写稿或生图验证；普通 workflow 默认不自动调用真实 provider，除非显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`。
- Task Package 15 已把 provider 状态和 workflow 真实调用开关拆开：`configured=true` 只代表 key 和 base_url 可用，不代表普通 workflow 一定会真实调用；`workflow_real_provider_enabled` / `workflow_mode` / `workflow_mode_label` 才是普通 workflow 的真实调用状态。
- Task Package 16 已做受控真实调用演示：临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 后，普通 workflow 只跑了 1 次 Sonnet 写稿尝试和 1 次 GPT Image 2 / LCONAI 生图；写稿请求失败并记录了错误，图片样本成功生成，验证后又恢复默认 `false`。
- Task Package 17 已修复 Sonnet writer smoke test：最小 HTTP 直连确认上游可用，provider 增加 `stream=false`、`Connection: close`、禁用 keep-alive 和结构化错误；技术台 writer smoke test 已成功返回中文正文、response_id 和 usage。
- Task Package 20 已新增“一键真实长文”入口：产品台在用户二次确认额度后，可通过 `POST /api/v1/guga-workflow/start-real-article` 单次调用 Sonnet 生成真实主稿；该入口不调用图片模型、不生成真实平台发布，普通 workflow 默认仍不自动扣费。
- Task Package 21 已新增“一键真实内容包”入口：产品台在用户确认额度后，可通过 `POST /api/v1/guga-workflow/start-real-content-package` 生成真实主稿、小红书、公众号、X/Twitter 和 GPT Image 2 / LCONAI 封面；最终产物是 `manual_copy_ready / not_published` 的本地发布就绪包，不需要平台账号登录，也不会自动发布到平台。
- Task Package 22 已把封面链路升级为纯提示词四平台封面包：`visual_plan` 写入 `text_pack`、平台比例、风格路线和结构化 prompt；真实内容包入口现在会在确认额度后请求小红书、公众号、抖音图文、X/Twitter 四张 GPT Image 2 / LCONAI 封面图。仍然不做本地文字贴图、不登录平台、不真实发布。
- Task Package 24 已把产品台右侧结果区改成“先看成品，再看审核”的产品化结构：主稿和各平台版本以成品卡片展示，质量报告、事实风险和发布前确认下移，raw JSON、artifact refs、history/diff/rollback/audit 继续留在技术台。
- Task Package 25 已把生成前理解步骤产品化为「分析素材和写作方向」：点击后只生成创作方案卡片，不写正文、不生图、不发布；卡片里展示核心观点、推荐角度、主稿结构、平台策略、封面方向、事实风险和待确认问题。
- Task Package 29 已完成第一版产品闭环最终验收：产品台覆盖输入素材、分析方向、生成内容包、多平台成品预览、文案/封面反馈修改和本地发布包；技术台继续覆盖 artifact、history、diff、rollback、audit、claim review、pre_publish_gate 和 provider smoke test。
- Task Package 30 已完成 V1 自用交付收口：新增本地启动/健康检查脚本，产品台「发布包」tab 改成按平台人工复制的交付面板，可查看并复制标题、正文、标签、Thread 和封面路径；它仍然不登录平台、不自动发布。
- Task Package 35 已把产品台左侧升级为本地任务库：支持搜索、按状态筛选、打开、改名、复制、归档和软删除；这些操作只更新本地 workflow metadata，不触发真实模型或真实发布。
- Task Package 36 已补齐本地任务库重启恢复：workflow state 快照会写入 `static/guga_artifacts/.task_library/workflows.json`；后端重启后，`/list` 和 `/state/{thread_id}` 可以从本地索引恢复任务列表和 artifact 引用。它仍是本地 JSON 索引，不是生产数据库。
- Task Package 37 已补齐本地任务库健康检查和备份导出：产品台可显示索引状态，后端可把 `workflows.json` 复制到 `.task_library/backups/`；这只备份任务索引，不等于完整 artifact 迁移包。
- Task Package 38 已补齐单任务完整本地导出：`POST /task/{thread_id}/export` 会生成 ZIP，包含 workflow state、manifest、README、artifact 文件和可安全解析的本地静态图片；外部路径会 skipped，不读取 `.env`，不发布平台。
- Task Package 39 已把产品台低频入口收纳：导出和备份不再出现在日常创作界面，复制/归档/删除收进“更多”，产品台继续聚焦输入、生成、修改和本地发布包。
- 无 key 时 workflow 不崩，产品台显示“写稿：placeholder / 生图：skipped”，技术台和 artifact metadata 可看到 provider 状态、模型名、usage 或错误原因。
- Provider smoke test 安全入口已接入：`/guga-os-technical` 可手动检查配置，并在二次确认后只运行一次写稿或生图连通性测试；状态接口和结果 artifact 不返回任何 API key。
- Agent 对话区会在生成后展示理解总结：核心观点、改写角度、已生成平台版本。
- 面试包装材料已整理完成：
  - `INTERVIEW_PACKAGE.md`：主说明、架构图、讲稿、亮点和风险。
  - `RESUME_COPY.md`：简历和作品集可复制文案。
  - `DEMO_SCRIPT.md`：产品台和技术台演示脚本。
  - `DEMO_STABLE_FLOW.md`：稳定演示入口、API、固定内容和边界话术。
  - `INTERVIEW_QA.md`：常见面试问答。
- 简历网站集成已完成第一版：`candidate-profile-website-01` 的 `/resume` 项目经历区已新增“AI 自媒体运营工作台”案例，profile 项目入口也可跳转到该案例；网站展示系统流程、截图、能力亮点和当前边界，不夸大真实发布或真实模型能力。
- 简历网站已新增独立项目详情页 `/projects/ai-content-ops`：页面面向面试官展示一句话说明、解决问题、系统流程、已验证真实能力、技术亮点、当前边界、证据截图和本地演示入口；`/resume` 的项目卡可直接进入详情页。

## Target Frontend Product Direction

这一目标已经完成第一版。当前页面已经从“技术状态面板”改成更像真实产品的“内容生产桌面”。

目标第一屏：

```text
左侧：任务进度
中间：Agent 对话窗口
右侧：生成结果预览
```

左侧任务进度展示用户能看懂的步骤，例如：

- 识别输入素材。
- 提炼核心观点。
- 生成主稿。
- 改写多个平台版本。
- 生成封面方案。
- 等待人工审核。

中间 Agent 对话窗口是主入口。用户通常不会只输入一句话，而是可能直接粘贴一篇推特帖子、文章、截图识别文字或自己的长段想法。Agent 应该先理解这段材料，再自动进入内容生成流程。

默认规则：

- 默认生成多个平台版本，不再询问目标平台。
- 默认生成封面，不再询问是否要封面。
- 暂时不做短视频脚本，短视频放到后续阶段。
- 只有输入内容太短、主题冲突或关键信息缺失时，Agent 才继续追问。

右侧生成结果预览已经开始突出“文章本身”，而不是技术状态。当前使用平台切换：

```text
主稿 | 小红书 | 公众号 | 抖音图文 | X/Twitter | 封面 | 发布包
```

点击哪个平台，就展示哪个平台的生成内容。这样面试官第一眼能看到“同一个素材被改写成了多个平台版本”。

技术信息仍然保留，但默认隐藏。隐藏内容包括：

- 工作流节点。
- 质量报告。
- 版本历史。
- diff 对比。
- 回滚。
- artifact refs。
- API 状态。

隐藏方式按用户原始设想执行：鼠标悬浮到指定区域时展开（hover panel），鼠标移开后隐藏。不要把这些技术细节长期摊在主界面上。

注意：

```text
抖音当前只做图文版文案，不做短视频脚本。短视频子图后续再接。
```

当前主要 API：

```text
GET  /health
GET  /api/v1/guga-workflow/list
POST /api/v1/guga-workflow/start
GET  /api/v1/guga-workflow/state/{thread_id}
POST /api/v1/guga-workflow/resume/{thread_id}
POST /api/v1/guga-workflow/demo/seed
GET  /api/v1/guga-workflow/demo/latest

GET  /api/v1/guga-workflow/providers/status
POST /api/v1/guga-workflow/providers/smoke-test
GET  /api/v1/guga-workflow/providers/smoke-tests

GET  /api/v1/guga-workflow/artifact?ref=artifact://...
PUT  /api/v1/guga-workflow/artifact
GET  /api/v1/guga-workflow/artifact/history?ref=artifact://...
GET  /api/v1/guga-workflow/artifact/history/{version}?ref=artifact://...
GET  /api/v1/guga-workflow/artifact/diff?ref=artifact://...&version=...
GET  /api/v1/guga-workflow/artifact/diff-versions?ref=artifact://...&before_version=...&after_version=...
GET  /api/v1/guga-workflow/artifact/audit?ref=artifact://...
GET  /api/v1/guga-workflow/artifact/claims?ref=artifact://...
PUT  /api/v1/guga-workflow/artifact/version-label
PUT  /api/v1/guga-workflow/artifact/claim-review
POST /api/v1/guga-workflow/artifact/rollback
POST /api/v1/guga-workflow/rebuild-package/{thread_id}
```

## High-Level Architecture

```mermaid
flowchart TD
    UI["Vue /guga-os-preview"] --> API["FastAPI Guga Workflow API"]
    API --> Graph["LangGraph Guga Workflow"]
    Graph --> Account["Account Rules Loader"]
    Graph --> Topic["Topic Service"]
    Graph --> Research["Research Service / claim extraction"]
    Graph --> Writer["Writer Service"]
    Graph --> Quality["Quality Gates"]
    Graph --> Visual["Visual Planner / Image Provider"]
    Graph --> Package["Publish Package Service"]
    Graph --> Artifacts["Artifact Store"]
    API --> ArtifactAPI["Artifact Read / Write / History / Diff / Rollback"]
    ArtifactAPI --> Artifacts
    Research --> Artifacts
    Research --> Quality
    Writer --> Claude["Claude/Sonnet Provider optional"]
    Visual --> Image2["GPT Image 2 / LCONAI Provider optional"]
```

核心链路：

```text
load_account_context
-> generate_topic_candidates
-> human_select_topic interrupt
-> build_research_bundle
-> run_staged_writing
-> run_quality_gates
-> human_review_content interrupt
-> run_visual_generation
-> build_publish_package
-> human_review_publish_package interrupt
-> END
```

## State Design

Guga workflow 使用独立 `ContentState`，重点是只保存结构化状态和 artifact 引用。

典型字段：

```python
task_id: str
user_id: str
topic_candidates: list[dict]
selected_topic: dict
research_bundle_ref: str
article_ref: str
platform_draft_refs: dict[str, str]
quality_report_ref: str
visual_plan_ref: str
generated_assets: list[dict]
publish_package_ref: str
review_decision: dict
publish_targets: list[str]
errors: list[dict]
status: str
```

这样做的价值：

- Checkpoint 只保存工作流进度和小型状态。
- 大正文、JSON、图片和发布包都在 artifact 层。
- 任务恢复、人工中断、审稿回滚更容易做。
- 不会把图片 base64 或大段正文塞进 LangGraph state。

## Architecture Strengths

### 1. 面试展示价值强

这个项目能讲清楚 AI 工程里真正重要的东西：不是“调用一个模型生成文案”，而是持久化工作流、人机协作、状态恢复、质量控制、版本审计和副作用边界。

### 2. LangGraph 用得有实际意义

LangGraph 不是装饰。它负责：

- 长流程编排。
- `interrupt` 人工确认。
- `resume` 后继续执行。
- checkpoint 状态恢复。
- 把失败、重试和审核节点显式化。

### 3. 人工中断设计合理

当前有三个关键人工点：

- 选题选择。
- 内容审稿。
- 最终发布包审核。

这比“伪全自动”更真实，也更适合实际运营。最终发布前不做外部副作用，降低重复发布风险。

### 4. Artifact 体系已经有工程闭环

当前 artifact 层已经支持：

- 安全读取。
- 安全写回。
- JSON 校验。
- 200KB 写入上限。
- `.history` 快照。
- diff 对比。
- rollback 回滚。
- publish package rebuild。
- `.audit` 审计日志。
- 版本标签。
- 任意两个版本 diff。
- claim 审核没有直接声称“真假判断”，而是把 claim、source、review_status 和 audit 分开管理，让人可以修改、回收和追踪。

这让系统具备可审计性，面试时可以重点讲“AI 生成内容不是一次性黑盒，而是可追踪的生产物料”。

### 5. 安全边界清楚

Artifact API 做了重要限制：

- 只接受 `artifact://` ref。
- resolve 后必须在 `static/guga_artifacts` 内。
- 只允许写 `.md / .txt / .json`。
- 图片、`.py`、`.env`、越界路径会被拒绝。
- JSON 保存前后端会校验合法性。
- publish package manifest 有结构校验。
- history、audit 和 version label 文件都必须 resolve 到 artifact root 内。
- version 参数只作为 hash 匹配对应 artifact 的历史内容，不能作为路径读取。

### 6. 多模型路由预留清楚

项目已经区分：

- Claude/Sonnet provider：长文和平台文案。
- GPT Image 2 / LCONAI provider：封面和视觉资产。
- 规则脚本：禁用词、结构、句长、质量门禁。
- 低成本模型：后续可做分类、标签、结构抽取。

这能体现成本治理，而不是所有节点都调用最贵模型。

### 7. 视觉系统可解释

咕嘎视觉路由保留两类风格：

- `social_high_click`：小红书、X/Twitter、热点、短笔记、工具测试。
- `premium_infographic`：公众号长文、工作流拆解、案例复盘、账号分析。

这个设计可以解释“为什么同一个账号不能所有平台都用同一种封面模板”。

### 8. 结果展示更接近真实内容团队审稿

最新 /guga-os-preview 不再只把 artifact 当文件展示，而是把同一个素材生成后的平台差异直接展示给非技术面试官：

- 主稿像正式长文。
- 小红书像笔记，有标题、分段和标签感。
- 公众号像文章，有摘要和正文结构。
- 抖音明确只做图文文案，不伪装成短视频脚本。
- X/Twitter 像 thread。
- 封面和发布包能看出每个平台最终拿到什么内容。

### 9. 与旧项目能力互补

`graph_xiaohongshu` 提供工程骨架：

- FastAPI。
- Vue 前端。
- 路由和页面体系。
- LangGraph。
- 用户隔离。
- 静态资源。
- 现有 platform/poster/gallery/calendar 等模块。

`D:\guga-ai-lab` 提供内容规则：

- 账号定位。
- 语言风格。
- 禁用词。
- 内容矩阵。
- 质量闸门。
- 视觉风格路由。
- 发布包经验。

组合后比单独脚本或单独 demo 更适合简历展示。

## Known Gaps And Risks

### 1. 真实模型仍是最小样本级

当前 provider 边界已经能跑最小真实样本，但默认仍按成本和安全控制：

- Claude/Sonnet 和 LCONAI/GPT Image 2 provider adapter 已预留真实调用边界。
- 普通 workflow 默认不自动调用真实 provider；如需在 workflow 内试跑，必须显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`。
- 未配置时继续返回 placeholder/skipped。
- smoke test 必须人工点击并二次确认，页面加载、workflow 启动、普通 resume 和 demo seed 默认都不会自动消耗额度。
- Task Package 16 的普通 workflow Sonnet 写稿尝试曾失败；Task Package 17 已把 writer smoke test 修到成功，但这仍不等于已完成普通 workflow 长文真实写稿验收。

这不是完整真实生产调用，也不是大规模样本评估；它只证明 provider 边界可用。

### 2. Research bundle 还只是最小闭环

当前 research bundle 已经能整理输入摘要、URL 来源、网页片段、用户粘贴资料和初步事实，也支持人工把 claim 标成待确认、已确认、有争议或已移除。但它仍然不是完整的事实认证系统：系统不会自动判定真假，后续仍需要更强的检索、跨来源一致性检查、引用质量评分和生产级审核权限。

稳定演示包里的 demo source 是内置演示资料，用来保证现场可复现；不能把它说成真实网页抓取或真实搜索结果。

### 3. 真实平台发布未实现

当前只生成本地 publish package，不自动发到小红书、公众号、抖音等平台。

这是正确的 MVP 边界，但面试时不能说成“已实现多平台自动发布”。

### 4. 持久化还需要生产级 DB 落地

已有 checkpoint 和 artifact 文件层，但完整生产系统还应该补：

- content task 表。
- artifact metadata 表。
- review decision 表。
- publish package 表。
- publish job 表。
- performance snapshot 表。

当前如果没有 Postgres，可用本地内存 fallback 跑演示；生产环境要回到可靠数据库。

### 5. Debug 用户和本地便利逻辑需要收紧

为了本地演示，后端支持 debug/local user 和数据库不可用时继续启动。这对开发有用，但上线前要收紧认证和权限边界。

### 6. Artifact 权限还可以更细

当前重点防越界读写。后续如果多用户真实使用，还应把 artifact ref 和 `thread_id/user_id` 更强绑定，避免只靠路径边界。

### 7. 审计日志当前仍是本地文件实现

审计日志已经能展示“谁在什么时候改了什么、为什么改、版本前后是什么”，但当前落地方式是本地 JSONL 文件。生产级多人协作应迁移到数据库表，并接入真实用户、角色权限和跨任务查询。

### 8. 旧主 WorkflowPage 还未完全融合

`/guga-os-preview` 是独立演示页，旧的 `WorkflowPage` 没有被重写。简历展示可用预览页，产品化时再合并进主导航和登录体系。

### 9. 视觉生成质量需要真实样本验证

视觉路由和 provider adapter 已预留，但还没有在当前新项目里做真实 Image 2 大量样本评估。

## Interview Talking Points

完整面试包装见：

```text
docs/guga-content-os/INTERVIEW_PACKAGE.md
docs/guga-content-os/RESUME_COPY.md
docs/guga-content-os/DEMO_SCRIPT.md
docs/guga-content-os/INTERVIEW_QA.md
```

### 30 秒版本

我把一个自媒体自动化脚本升级成了 LangGraph 驱动的内容运营工作台。它不是简单生成文案，而是把选题、写稿、质量闸门、人工审稿、视觉规划、发布包、版本 diff 和回滚做成一个可恢复、可审计的工作流。现在本地可以完整演示从选题到发布包审核，真实模型和平台发布通过 provider 和 adapter 分层预留。

### 3 分钟版本

这个项目最开始有两部分：一个是现成的 `graph_xiaohongshu` 工程，里面有 FastAPI、Vue、LangGraph、用户体系和一些内容工具；另一个是我之前做的“咕嘎AI实验室”内容自动化，里面沉淀了账号定位、语言风格、禁用词、内容矩阵、质量规则和视觉风格。

我没有直接把脚本搬进去，而是把咕嘎的内容规则迁移成 LangGraph 的内容工作流。工作流会先加载账号规则，生成和评分选题，然后通过人工 interrupt 选择选题；接着生成 research bundle、主稿、平台草稿和质量报告；内容审稿通过后再生成视觉计划和本地发布包；最后还有一次发布包审核。

架构上，我把大文本和 JSON 产物都落成 artifact，LangGraph state 只保存引用。这让任务恢复和审稿很清楚。后来我又加了 artifact viewer，可以直接查看、编辑、保存、重建发布包，还能看历史版本、diff 和回滚。这个点我会重点讲，因为它说明 AI 生成内容不是一次性结果，而是可审计的生产过程。

目前真实 Claude 和 Image 2 已经接了受控样本路径，但默认不会在普通 workflow 里自动消耗额度；技术台提供手动 smoke test。Task Package 22 已把图片模型验证推进到四平台封面样张，Task Package 17/18/20/21 已验证 Sonnet 写稿路径。真实平台发布还没有接适配器，这个 MVP 的边界是生成可审核的 publish package，而不是盲目自动发布。

### 10 分钟版本结构

1. 背景：脚本自动化的问题。
2. 为什么选择 LangGraph：durable execution、interrupt、resume。
3. State 设计：只存结构和 refs。
4. Artifact 体系：查看、编辑、history、diff、rollback、审计时间线、版本标签。
5. 质量闸门：规则优先，模型审稿可后续叠加。
6. 多模型路由：Sonnet、Image 2、低成本模型、规则脚本。
7. 视觉路由：social_high_click vs premium_infographic。
8. 发布边界：先 publish package，再平台 adapter。
9. 当前 demo 能跑什么。
10. 后续扩展：真实模型、搜索、DB 表、平台发布、数据复盘。

## Best Demo Flow

当前产品版演示建议按这个顺序：

1. 打开 `/guga-os-preview`。
1. 打开简历网站 `/resume`。
2. 点击“AI 自媒体运营工作台”的独立详情页 `/projects/ai-content-ops`。
3. 在详情页讲清楚系统流程、真实验证和当前边界。
4. 打开 `/guga-os-preview`。
5. 指出第一屏三栏：左侧任务进度，中间 Agent 对话，右侧生成结果预览。
6. 输入一段素材，点击「分析素材和写作方向」，展示创作方案卡片。
7. 点击「按这个方向生成内容包」或「生成真实内容包」，说明真实调用会要求用户确认额度。
8. 如果现场不适合消耗额度，点击「载入演示案例」，说明这是固定 seed 的真实本地 workflow，不抓实时网页、不调用真实模型或发布平台。
9. 右侧切换查看主稿、小红书、公众号、抖音图文、X/Twitter、封面和发布包。
10. 展示质量报告白话卡片，说明 AI 腔、禁用词、Hook、CTA、事实核查和可读性风险。
11. 内容审核通过后生成封面方案和本地发布包。
12. 发布包通过时说明真实发布仍在人工审核之后，当前不连接真实平台。
13. 如果稳定演示默认被 `pre_publish_gate` 拦住，说明这是故意保留的 disputed claim，用来展示发布前风险不能静默通过。
14. 如面试官想看工程细节，再打开 `/guga-os-technical`，点击「打开最新演示」展示 artifact 查看、编辑、history、diff 和 rollback。
15. 在技术台里展示审计时间线：保存、回滚、重建发布包、demo seed 和发布前事实闸门都会留下记录。
16. 如需要证明真实 provider 边界，可展示 Task 18 证据截图和 article metadata；不要现场再次调用真实模型，除非用户明确确认额度和开关。

## Next Best Roadmap

建议后续方向：

1. 接更强的 research/search/fact extraction、跨来源一致性检查和引用质量评分。
2. 把本地 JSONL 审计、claim review 状态、artifact metadata 和 pre-publish gate 结果迁移到数据库表，并增强 artifact 与 user/thread 绑定。
3. 增加真实发布适配器前的幂等、重试和人工二次确认策略。
4. 用户准备好密钥和预算后，扩大 Claude/Sonnet 写稿样本评估。
5. 用户准备好密钥和预算后，扩大 LCONAI/GPT Image 2 封面样本评估。
6. 独立项目详情页和最终演示验收已完成；后续如需公开展示，再按用户确认走 Cloudflare Pages 发布流程。
7. 最后再考虑真实平台发布。

详细规划见：

```text
docs/guga-content-os/LONG_TASK_PLAN.md
```

## Task Package 23 Update

2026-06-21 已完成“Prompt 驱动的 Agent 沟通闭环”。这一版没有引入复杂多 Agent 框架，而是把 Agent 能力收敛成两类可审计入口：

- 生成前理解总结：`POST /api/v1/guga-workflow/agent/brief`，先把用户素材整理成核心观点、推荐角度、平台策略、封面方向、事实风险和需要用户确认的问题。
- 生成后反馈修订：`POST /api/v1/guga-workflow/artifact/revise` 和 `POST /api/v1/guga-workflow/cover/revise`，基于当前 artifact、平台规则和用户反馈生成修订版。

产品台现在可以先分析素材和写作方向，确认方向后再生成真实内容包；右侧结果区也有反馈框，可以对当前 tab 的文章、平台稿或封面方案发起修订。文本修订会在用户确认后调用 Sonnet，成功后写入 `.history` 和 audit；封面反馈默认只修 prompt，不调用图片模型，只有用户勾选重生图并确认后才单平台生成 1 张封面。

架构边界仍然清楚：图片反馈当前基于 prompt、`text_pack`、style_template、metadata 和用户反馈，不声称模型已经读取旧图像像素；真实平台发布仍未接入；用户反馈修订不等于事实已自动验证。

## Task Package 24 Update

2026-06-21 已完成“产品化结果区和反馈闭环重构”。这次没有新增后端模型调用能力，而是把 `/guga-os-preview` 的右侧结果区改成更符合真实内容工作台的阅读顺序：

- 先展示主稿或平台成品卡片，让用户先看到“系统生成了什么”。
- 再展示质量报告、事实风险和发布前确认，让用户继续判断“哪里需要审核”。
- 主稿、小红书、公众号、抖音图文、X/Twitter 继续保留平台差异化展示。
- 产品台隐藏 raw JSON、artifact ref、history、diff、rollback、audit；这些仍由 `/guga-os-technical` 承担。

本任务只做前端产品化呈现和文档更新，没有调用 Sonnet、GPT Image 2 / LCONAI，也没有接真实平台发布。

## Task Package 25 Update

2026-06-21 已完成“创作方案步骤产品化”。产品台不再使用抽象的“让 Agent 先理解一下”，而是改为「分析素材和写作方向」。这个步骤只分析输入，不写正文、不生图、不生成发布包。

分析完成后，中间 Agent 区展示「创作方案」卡片，包含核心观点、推荐写作角度、主稿结构建议、平台分发建议、封面方向、事实风险和待确认问题。卡片底部提供「按这个方向生成内容包」，让用户自然进入真实内容包生成流程。

边界保持不变：创作方案不是事实认证；如果继续生成真实内容包，仍需要用户确认额度；真实平台发布仍未接入。

## Task Package 29 Update

2026-06-22 已完成“项目状态总览与最终验收”。这次不继续加大功能，而是把第一版产品闭环做收尾：

- 产品台保持三栏结构，清理乱码、调试残留和误导性文案。
- 技术台保留 artifact、history、diff、rollback、audit、claim review、pre_publish_gate 和 provider smoke test。
- `FINAL_DEMO_CHECKLIST.md` 已重写为干净中文，作为最终演示验收清单。
- 文档统一说明：本地发布包不是平台真实发布，事实确认仍需人工判断，默认普通 workflow 不自动扣费，provider key 不写入文档。

## Task Package 30 Update

2026-06-22 已完成“V1 稳定运行与自用交付包”。这次没有新增真实发布能力，而是补齐本地自用的最后一段：

- 新增 `scripts/guga_start_local.ps1`，用于一键启动本地后端和前端。
- 新增 `scripts/guga_local_check.ps1`，用于检查后端 `/health`、产品台和技术台是否可达。
- 产品台「发布包」tab 改成“本地发布就绪包”交付面板，按平台展示可复制的标题、正文、标签、Thread 和封面路径。
- 交付面板明确提示“人工复制使用，不自动发布”，避免把本地包误解成平台真实发布。

边界保持不变：没有调用 Sonnet，没有调用 GPT Image 2 / LCONAI，没有登录平台账号，没有真实发布。


## Task Package 18 Update

2026-06-20 已完成普通 workflow 真实写稿最小验证。普通 `/api/v1/guga-workflow/start` + `/resume/{thread_id}` 链路在临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 后成功调用 Sonnet 1 次生成主稿，主稿 artifact 为 `artifact://e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md`。metadata 记录 `provider_mode=real`、`model=claude-sonnet-4-6`、`response_id=chatcmpl-mqlre2k0vi4583`、`elapsed_ms=33802`、`total_tokens=8685`。

这次验证只覆盖“普通 workflow 主稿真实写作”这一条最小路径：平台草稿仍为 placeholder，本任务没有运行图片调用，也没有进入真实发布。验证完成后 `.env` 已恢复 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`，并确认 provider status 回到 `workflow_mode=manual_smoke_test_only`。因此当前默认成本边界仍然是：页面加载、demo seed、普通 start/resume 默认不自动消耗真实 provider 额度，除非再次显式打开开关并重启后端。

## Task Package 19 Update

2026-06-20 已完成独立项目详情页 + 最终演示验收入口。简历网站新增：

```text
http://127.0.0.1:3001/projects/ai-content-ops
```

`/resume` 的“AI 自媒体运营工作台”项目卡新增“查看独立项目详情页”入口。详情页覆盖：

- 一句话说明。
- 解决的问题。
- 系统流程。
- 已验证真实能力：Task 18 Sonnet 主稿 1 次、Task 16 GPT Image 2 / LCONAI 封面 1 张。
- 技术亮点。
- 当前边界。
- 证据截图区。
- 本地产品台和技术台演示入口。

本任务没有调用真实模型、没有打开 `.env` 真实 workflow 开关、没有触发真实平台发布。项目主线已接近收束，后续功能建议放入可选增强或公网部署确认。

## Task Package 20 Update

2026-06-20 已完成“一键真实长文”入口。产品台 `/guga-os-preview` 新增「生成真实长文」按钮，用户输入素材并确认额度后，后端通过 `POST /api/v1/guga-workflow/start-real-article` 只调用 Sonnet 1 次生成主稿。该接口绕开全局普通 workflow 开关的长期启用需求，采用本次请求级别授权；`GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 仍是默认安全边界。

本次验证成功生成真实主稿 artifact：`artifact://26913d23-fc58-435b-a018-886bf1c03566/012_sonnet_final_article.md`。metadata 记录 `provider=claude_sonnet_writer`、`provider_mode=real`、`model=claude-sonnet-4-6`、`response_id=chatcmpl-mqlwwr651karsv`、`usage.total_tokens=7479`，且 `image_provider_called=false`、`publish_package_built=false`。

边界：这个入口不调用图片模型，不生成真实平台发布，不把 placeholder 冒充成真实长文；普通 workflow 默认仍不自动扣费。

## Task Package 21 Update

2026-06-20 已完成“真实三平台内容包 + 真实生图 + 发布就绪包验证”。产品台 `/guga-os-preview` 新增「生成真实内容包」按钮，用户确认额度后，后端通过 `POST /api/v1/guga-workflow/start-real-content-package` 生成主稿、小红书、公众号、X/Twitter 和真实封面。Task Package 22 后，该入口会请求四平台封面。

本次真实验证生成 thread：`guga_local-dev_real_package_d05a2af71531`。Sonnet 共调用 4 次：主稿 `response_id=chatcmpl-mqlzcgx9tytblt`、小红书 `response_id=chatcmpl-mqlzddmgd2gfru`、公众号 `response_id=chatcmpl-mqlzdw0b8wfoee`、X/Twitter `response_id=chatcmpl-mqlzebajw02wfg`。GPT Image 2 / LCONAI 调用 1 次，生成封面 `static/images/guga/guga_xiaohongshu_social_high_click_20260620_143427_9080de5f.png`。

发布包 artifact：`artifact://1603a3b0-90a7-4945-8c86-8dca6c642409/001_publish_package_manifest.json`。manifest 标记 `publish_mode=manual_copy_ready`、`safety_boundary=not_published`、`manual_copy_ready=true`、`real_platform_publish_called=false`、`platform_login_required=false`。这表示发布包已可人工复制进入后续发布流程，但没有登录任何平台账号，也没有真实发布到小红书、公众号或 X/Twitter。

## Task Package 22 Update

2026-06-21 已完成“纯提示词多平台封面 Prompt 升级 + 真实样张迭代”。封面链路现在不是简单把标题塞进一句 prompt，而是为每个平台生成可审稿的 `text_pack` 和结构化提示词：精确文字、平台比例、风格模板、构图、主体、限制和避坑都会写入 `visual_plan`。

真实内容包入口现在会请求四个平台封面：小红书 `3:4`、公众号 `2.35:1`、抖音图文 `9:16`、X/Twitter `16:9`。已通过 GPT Image 2 / LCONAI 生成四张可用样张：

- `static/images/guga/guga_xiaohongshu_social_high_click_20260621_133233_15262888.png`
- `static/images/guga/guga_wechat_premium_infographic_20260621_132730_be774d83.png`
- `static/images/guga/guga_douyin_social_high_click_20260621_132822_178cf343.png`
- `static/images/guga/guga_x-twitter_social_high_click_20260621_132922_6f4ee873.png`

边界：仍坚持纯提示词生图，不做本地文字贴图；图片文字需要人工目检；本地发布包仍不是平台真实发布。

- Task Package 31 已补齐产品台的本地任务恢复能力：`/guga-os-preview` 左侧显示最近 workflow，用户可以按标题、摘要和状态识别任务，不需要记住 `thread_id`；点击后读取 `/state/{thread_id}` 恢复已有内容。

- Task Package 32 已把前端从 Tailwind CDN 迁移到本地 Tailwind/PostCSS 构建，清理浏览器里的生产环境 warning。该任务只处理构建卫生，不改变真实模型调用、事实闸门或发布边界。

- Task Package 33 已完成产品台首屏视觉与信息密度二次收口：`/guga-os-preview` 保留三栏结构，但右侧结果预览更宽，左侧任务进度和最近任务更紧凑，中间输入区减少占高。最近任务标题会隐藏机器 ID，用更像产品语言的任务名称兜底。本任务没有新增后端流程，也没有调用真实模型或真实发布。

- Task Package 34 已完成模型搜索能力边界提示：系统不再把“provider 已配置”暗示成“已经具备可审计联网查证”。`/providers/status` 返回 `search_capability`，产品台提示事实来源仍需人工确认，技术台显示当前 `Auditable search / citations = not enabled`。当前仍只有用户输入 URL、抓取片段、用户粘贴资料或 provider 明确返回的 citation/source metadata 才能算可审计来源。

- Task Package 40 已完成产品台信息架构收口：`/guga-os-preview` 默认不再铺开 Provider 详情、事实来源边界和生成计数，只保留一条可展开的“系统状态”摘要；技术诊断和深度证据仍放在 `/guga-os-technical`。

- Task Package 41 已完成修改链路稳定性验收：产品台右侧反馈框区分“修改当前文案”和“修改封面图片”。文案修改只作用于当前 tab 的 artifact；封面修改只重生所选平台 1 张封面。两个真实调用动作都需要用户确认额度，后端测试覆盖失败不覆盖原文、不泄露 key、重生图必须确认成本。

- Task Package 42 已完成修改前后对比与回退体验：产品台右侧反馈区新增“修改记录”，主稿和平台文案可以查看最近历史版本、差异预览，并在二次确认后回退到所选版本。底层复用 artifact history / diff / rollback，回退仍写入 audit；完整审计和任意版本对比继续放在技术台。

- Task Package 43 已完成最终稳定演示案例与文档乱码修复：`FINAL_DEMO_CHECKLIST.md` 已重写为干净中文，推荐演示优先使用产品台「载入演示案例」。稳定演示案例由后端 demo seed 创建真实本地 workflow state 和 artifact 文件，但不调用真实模型、不登录平台、不真实发布。
