# Guga Content OS Project Memory

Updated: 2026-06-22

这个目录用于保存“咕嘎AI实验室 Content OS”在 `graph_xiaohongshu` 项目里的长期项目说明。它的作用是让后续 Codex 窗口、新任务包和面试材料都能从同一份本地事实继续，而不是依赖聊天记录。

## Files

- `INTERVIEW_PACKAGE.md`
  - 面试和作品集的主文档。
  - 包含项目总览、架构图、亮点、风险、讲稿和演示顺序。

- `RESUME_COPY.md`
  - 简历和作品集可直接复制的项目描述。

- `DEMO_SCRIPT.md`
  - 现场演示顺序和逐句讲法。

- `FINAL_DEMO_CHECKLIST.md`
  - 最终演示验收清单。
  - 包含本地启动命令、产品台/技术台/简历站/项目详情页地址、演示前检查和不能夸大的边界。

- `DEMO_STABLE_FLOW.md`
  - Task Package 11 稳定演示包说明。
  - 记录一键载入演示案例、demo seed API、固定生成物和现场边界话术。

- `INTERVIEW_QA.md`
  - 常见面试问答。

- `LONG_TASK_PLAN.md`
  - 后续长任务规划。
  - 优先安排不需要用户提供密钥、登录平台或额外素材的工作。

- `INTERVIEW_ARCHITECTURE_SUMMARY.md`
  - 面向简历和面试的项目总览。
  - 汇总当前能力、架构、优点、缺点、风险、面试讲法。

- `TASK_PACKAGE_LOG.md`
  - 任务包完成记录和下一步路线。
  - 每次新窗口完成任务包后，都应该更新这里。

## Current Snapshot

```text
/guga-os-preview    AI 自媒体运营工作台，面向面试和作品集展示；右侧结果区已按内容团队审稿体验打磨。
/guga-os-technical  技术审稿台，保留 artifact 查看、编辑、history、diff、rollback、审计时间线和版本标签。
```

主文档入口：

```text
docs/guga-content-os/INTERVIEW_PACKAGE.md
```

当前默认生成：

```text
主稿 + 小红书 + 公众号 + 抖音图文 + X/Twitter + 封面方案 + 发布包 + 白话质量报告卡片
```

短视频脚本暂不做；抖音当前只做图文版。

Research bundle 当前已不是 TODO 占位：它会整理用户输入、URL 来源、抓取片段、粘贴资料、初步事实、待核查事实和抓取失败，并把事实风险同步到质量报告；但它还不等于完整事实认证。

Task Package 9 已补上事实确认和来源可信度治理：技术台打开 `research_bundle_ref` 后可以逐条把 claim 标记为待确认、已确认、有争议或已移除，并记录审核人、时间和备注；来源会显示官方文档、用户粘贴、抓取失败等类型和可信度提示。产品台只展示白话事实确认摘要，不把技术表格摊在第一屏。

Task Package 10 已补上发布前事实闸门：本地 publish package 会写入 `pre_publish_gate`，有争议事实会阻止最终发布包通过，待确认事实会进入 review 提醒，已移除但仍残留在正文或平台草稿里的事实会被拦截。它只检查人工审核状态和文本残留，不代表系统自动判断事实真假。

Task Package 11 已补上稳定演示包：产品台 `/guga-os-preview` 可以一键「载入演示案例」，后端通过 `POST /api/v1/guga-workflow/demo/seed` 写入固定 demo artifacts；技术台 `/guga-os-technical` 可以打开最新演示或重新生成演示。稳定演示不抓实时网页、不调用真实模型 key、不触发真实发布，只用于稳定展示 workflow、artifact、claim review、pre_publish_gate、audit 和 skipped asset 边界。

Task Package 12 已补上真实 provider 最小样本路径：provider adapter 能在受控入口里验证真实写稿或生图能力。普通 workflow 默认不自动调用真实 provider；如后续确需在 workflow 内试跑，需要显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`。

Task Package 13 已补上 Provider Smoke Test 安全入口：技术台 `/guga-os-technical` 可以手动检查 provider 配置，并在二次确认后只运行一次写稿或生图连通性测试。无 key 时返回 skipped 和缺失变量名，不报错、不扣费、不显示 key；页面加载、workflow 启动、普通 resume 和 demo seed 默认都不会自动调用真实模型。

Task Package 14 已把“AI 自媒体运营工作台”集成进个人简历网站 `candidate-profile-website-01`：`/resume` 项目经历区新增 Guga 项目案例，profile 项目入口也能跳到对应详情。网站展示包含项目一句话、系统流程、核心能力、截图、当前边界和后续规划；仍明确说明真实平台发布未接入，稳定 demo 不抓实时网页、不自动调用真实模型。

Task Package 15 已把“Provider 是否配置”和“普通 workflow 是否允许真实调用”分开展示：key 已配置不等于普通工作流会自动扣费；真正决定普通 workflow 是否可调用真实 provider 的开关是 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED`。

Task Package 16 已做一次受控真实调用演示：临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 并重启后端后，普通 workflow 只尝试 1 次 Sonnet 写稿和 1 次 GPT Image 2 / LCONAI 生图。Sonnet 写稿请求已发起但上游断开，未返回正文；GPT Image 2 / LCONAI 成功生成 1 张本地封面样本。验证完成后开关已恢复为 `false`，当前普通 workflow 又回到不自动消耗额度的状态。

Task Package 17 已修复 Sonnet writer provider 的连通性问题：最小 HTTP 直连确认 `https://how88.top/v1/chat/completions` 可用，provider 现在显式发送 `stream=false`、`Accept: application/json`、`Connection: close`，并关闭 keep-alive，避免中转站断连。技术台 writer smoke test 已成功返回一小段中文正文；普通 workflow 开关仍保持 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`，不会自动扣费。

Task Package 18 已完成普通 workflow 真实写稿最小验证：临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 后，从普通产品链路 start/resume 成功调用 Sonnet 1 次生成主稿；主稿 metadata 记录 `provider_mode=real`、`model=claude-sonnet-4-6`、`response_id=chatcmpl-mqlre2k0vi4583`、`elapsed_ms=33802`、`total_tokens=8685`。验证完成后开关已恢复 `false`。

Task Package 19 已完成独立项目详情页和最终演示验收：简历网站 `candidate-profile-website-01` 新增 `/projects/ai-content-ops`，并从 `/resume` 的“AI 自媒体运营工作台”项目卡进入。详情页展示一句话说明、系统流程、已验证真实能力、技术亮点、当前边界、证据截图和本地演示入口；本任务没有调用真实模型，也没有触发真实发布。

Task Package 20 已补上一键真实长文入口：产品台 `/guga-os-preview` 新增“生成真实长文”按钮，用户输入素材并二次确认后，后端通过 `POST /api/v1/guga-workflow/start-real-article` 单次调用 Sonnet 生成主稿，并把 `provider_mode=real`、model、response_id、usage、elapsed_ms 写入 article artifact metadata。默认 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 不变；普通 workflow 仍不自动扣费；这个入口不调用图片模型、不生成真实平台发布。

Task Package 21 已补上一键真实内容包入口：产品台 `/guga-os-preview` 新增“生成真实内容包”，后端通过 `POST /api/v1/guga-workflow/start-real-content-package` 在用户确认额度后生成主稿、小红书、公众号、X/Twitter 三个平台长文，并调用 GPT Image 2 / LCONAI 生成封面。发布包标记为 `manual_copy_ready / not_published`，只用于人工复制或后续发布适配器；本任务不需要登录任何平台账号，也没有真实发布到平台。

Task Package 22 已把封面生成从“单张样本”升级为“纯提示词四平台封面包”：后端会为小红书、公众号、抖音图文、X/Twitter 生成不同平台比例和封面提示词；真实内容包入口现在会在用户确认后请求 4 张 GPT Image 2 / LCONAI 封面图。最新封面提示词策略已改为中文极简约束，优先使用用户原始输入素材，而不是把 Sonnet 输出的完整长文喂给生图模型；核心边界是不要流程图、不要步骤说明图、不要大段小字，只保留一个醒目中文标题。仍然不做本地文字贴图、不登录平台账号、不真实发布。

Task Package 23 已补上 Prompt 驱动的 Agent 沟通闭环：产品台可以先让 Agent 做生成前理解总结，说明核心观点、推荐角度、平台策略、封面方向和事实风险；生成后右侧结果区可以按当前 tab 反馈给 Agent 修订文章、平台草稿或封面 prompt。文本修订必须二次确认后才调用 Sonnet，并写入 artifact history/audit；封面反馈默认只修 prompt，不调用图片模型，只有勾选重生图并确认后才单平台生成 1 张封面。图片反馈基于 prompt/metadata 和用户反馈，不声称模型读取了旧图像像素。

Task Package 24 已把产品台右侧结果区继续产品化：主稿和各平台内容现在优先以“平台成品卡片”展示，标签更紧凑，质量报告、事实风险和发布前确认下移到成品预览之后；用户进入结果区先看到生成内容，再看审核信号。产品台仍隐藏 raw JSON、artifact ref、history/diff/rollback/audit 等技术细节，这些仍由 `/guga-os-technical` 承担。本任务没有触发真实模型调用、图片生成或真实平台发布。

Task Package 25 已把“让 Agent 先理解”产品化成“分析素材和写作方向”：点击后只生成创作方案卡片，不写正文、不生图、不发布。卡片包含核心观点、推荐写作角度、主稿结构建议、平台分发建议、封面方向、事实风险和需要确认的问题，并提供“按这个方向生成内容包”入口。

Task Package 29 已完成第一版产品闭环最终验收和文档清理：产品台保留三栏结构，技术台保留深度审稿能力，最终演示清单已重写为干净中文版。当前第一版闭环覆盖输入素材、分析方向、生成内容包、查看多平台成品、修改文案/封面、生成本地发布包和技术审稿；真实平台发布仍未接入，本地发布包不等于真实发布。

Task Package 30 已补上 V1 自用交付收口：新增本地启动脚本和健康检查脚本，产品台「发布包」页改成手动复制交付面板，可以按平台查看标题、正文、标签、封面路径并复制使用。这个能力只帮助人工搬运到平台，不登录账号、不自动发布、不触发真实模型调用。

## Update Rule

每次任务包完成后，至少更新这三处：

1. `TASK_PACKAGE_LOG.md`
   - 新增任务包记录。
   - 写清楚修改文件、接口、验证结果、仍未完成的部分。

2. `INTERVIEW_ARCHITECTURE_SUMMARY.md`
   - 更新“Current Demo Capabilities”。
   - 更新“Known Gaps And Risks”。
   - 如新增重要架构能力，更新“Architecture Strengths”。

3. 本文件的 `Updated` 日期。

## Guardrails

- 不要把 `.env`、API key、真实 token、Cookie 写进这个目录。
- 不要把“本地 publish package”夸大成“已真实自动发布到多平台”。
- 不要把 provider fallback/placeholder 说成真实模型输出。
- 不要把稳定 demo source 说成真实网页抓取结果；它是内置演示资料。
- 文档优先记录本地代码事实和已验证结果。

## Quick Start For A New Codex Window

新窗口开始前先读：

```text
C:\Users\ftgjh\Documents\懂王ai\docs\guga-content-os\README.md
C:\Users\ftgjh\Documents\懂王ai\docs\guga-content-os\LONG_TASK_PLAN.md
C:\Users\ftgjh\Documents\懂王ai\docs\guga-content-os\INTERVIEW_ARCHITECTURE_SUMMARY.md
C:\Users\ftgjh\Documents\懂王ai\docs\guga-content-os\TASK_PACKAGE_LOG.md
```

本地演示地址：

```text
Frontend: http://127.0.0.1:3000/guga-os-preview
Backend:  http://127.0.0.1:8201
```

不要使用 `8001` 作为本地后端端口。当前 Windows 机器把 `8001` 放进了 TCP excluded port range。


## Task Package 18 Snapshot

2026-06-20 完成“普通 workflow 真实写稿最小验证”：

- 临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 后，通过普通 `/api/v1/guga-workflow/start` + `/resume/{thread_id}` 跑到内容审核节点。
- 普通 workflow 真实调用 Sonnet 1 次，生成主稿 artifact：`artifact://e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md`。
- 主稿 metadata 记录 `provider_mode=real`、`model=claude-sonnet-4-6`、`response_id=chatcmpl-mqlre2k0vi4583`、`elapsed_ms=33802`、`total_tokens=8685`。
- 平台草稿仍保持 placeholder，不扩大真实调用范围；本任务没有运行图片调用，Task 16 的 1 张真实封面样本仍是此前验证结果。
- 验证完成后 `.env` 已恢复 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`，并用临时后端确认 `workflow_mode=manual_smoke_test_only`。
- 真实平台发布仍未接入，本地 publish package 不代表真实发布。

## Task Package 20 Snapshot

2026-06-20 完成“一键真实长文生成闭环修复包”：

- 新增 `POST /api/v1/guga-workflow/start-real-article`，要求 `confirm_cost=true`，否则返回 400。
- 新入口自动生成候选选题、选择最高分选题、生成 research bundle，并只允许真实调用 Sonnet 1 次生成主稿。
- 产品台 `/guga-os-preview` 新增“生成真实长文”按钮，点击后会弹出额度确认；成功后右侧自动切到“主稿”并显示正文。
- 本次浏览器验收真实调用 Sonnet 1 次成功：`model=claude-sonnet-4-6`，`response_id=chatcmpl-mqlwwr651karsv`，`elapsed_ms=59309`，`total_tokens=7479`。
- 主稿 artifact：`artifact://26913d23-fc58-435b-a018-886bf1c03566/012_sonnet_final_article.md`，metadata 记录 `provider_mode=real`，正文不包含 placeholder。
- 该入口不调用图片模型，不触发本地 publish package 审核通过，也不接真实平台发布。
- 默认全局开关仍应保持 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`；普通 workflow 不会因为 provider 已配置而自动扣费。

## Task Package 21 Snapshot

2026-06-20 完成“真实三平台内容包 + 真实生图 + 发布就绪包验证”：

- 新增并验证 `POST /api/v1/guga-workflow/start-real-content-package`，要求 `confirm_cost=true`。
- 本次真实调用 Sonnet 4 次：主稿、小红书、公众号、X/Twitter。
- 本次真实调用 GPT Image 2 / LCONAI 1 次，生成小红书封面图。
- 生成本地发布就绪包：`publish_mode=manual_copy_ready`，`safety_boundary=not_published`，`manual_copy_ready=true`。
- 不需要小红书、公众号、X/Twitter 平台账号登录；没有真实发布到任何平台。
- 默认 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 仍是安全默认；普通 workflow 不会自动扣费。

## Task Package 22 Snapshot

2026-06-21 完成“纯提示词多平台封面 Prompt 升级 + 真实样张迭代”：

- `GugaVisualPlanner` 现在为每个平台生成结构化 prompt 和 `text_pack`，不再只用一段泛化提示词，也不再把封面标题简单截断到 12 个字符。
- 2026-06-24 更新：封面 prompt 进一步改为中文极简策略，优先读取用户原始输入素材作为生图上下文，避免 AI 长文里的步骤和列表被模型画成流程图、小字说明页。
- 四个平台比例分别为：小红书 `3:4`、公众号 `2.35:1`、抖音图文 `9:16`、X/Twitter `16:9`。
- 风格路由继续沿用 `social_high_click` 和 `premium_infographic`：小红书/抖音/X 偏高点击社交封面，公众号偏高级信息图。
- 真实样张验证共成功生成 4 张最终可用封面：小红书、公众号、抖音图文、X/Twitter。过程中有 2 次上游断连，均记录为 skipped/failed，没有泄露 key，也没有平台发布。
- 产品台封面 tab 会展示每个平台的原生渲染文本包、比例、风格路线、prompt 和真实图片；技术台 visual_plan artifact 也能看到 `text_pack`。

## Task Package 31 Snapshot

2026-06-22 完成“本地任务历史与快速恢复”：

- 产品台 `/guga-os-preview` 左侧新增“最近任务”，展示最近 workflow 的标题、摘要、状态、平台数量、封面数量和本地发布包状态。
- `/api/v1/guga-workflow/list` 增加 `title`、`summary`、`created_at`、`updated_at`、`content_counts`、`has_publish_package` 等产品化字段。
- 点击最近任务会调用 `/state/{thread_id}` 恢复已有 workflow state，并恢复右侧结果预览。
- 该能力只读取本地 workflow state 和 artifact refs，不触发 Sonnet、生图或真实发布。

## Task Package 32 Snapshot

2026-06-22 完成“前端构建卫生与 Tailwind CDN 警告清理”：

- 移除 `frontend/index.html` 中的 Tailwind CDN 脚本，改为本地 Tailwind/PostCSS 构建。
- 新增 `tailwind.config.cjs` 和 `postcss.config.cjs`，保留 forms 与 container queries 插件能力。
- 浏览器验证不再出现 Tailwind CDN 生产环境 warning。
- 产品台和技术台仍保持原有路由与本地演示边界。

## Task Package 33 Snapshot

2026-06-22 完成“产品台视觉与信息密度二次收口”：

- 产品台 `/guga-os-preview` 继续保持三栏结构，但右侧生成结果预览区加宽，左侧任务进度和最近任务卡片压缩信息密度。
- 中间输入区和按钮行变紧凑，减少首屏被输入框占用的空间。
- 最近任务不再把 `thread_id`、`demo_content_ops_*` 这类机器 ID 当成产品标题展示，而是转成更易懂的任务名称。
- 本任务只调整产品台布局和文案密度，没有新增后端流程，没有调用 Sonnet、生图模型或真实平台发布。
- 浏览器截图：`C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task33-preview-density-final.png`。

## Task Package 34 Snapshot

2026-06-22 完成“模型搜索能力边界确认与产品提示收口”：

- 不新增自研搜索系统，也不假设 provider API 默认具备可审计联网搜索能力。
- `/api/v1/guga-workflow/providers/status` 新增 `search_capability`，明确区分“模型可能有知识能力”和“系统拿到了可审计来源 / citation metadata”。
- 产品台补充“事实来源仍需人工确认”提示：没有来源链接或 citation metadata 时，不能把模型回答说成已完成事实查证。
- 技术台 Provider smoke test 区显示 `Auditable search / citations` 状态，当前为 `not enabled`。
- 本任务没有调用 Sonnet、没有调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 35 Snapshot

2026-06-22 完成“本地项目库与任务管理产品化”：

- 产品台左侧“最近任务”升级为“本地任务库”，支持搜索、按状态筛选、打开、改名、复制、归档/取消归档和软删除。
- `/api/v1/guga-workflow/list` 增加任务库状态字段：`is_archived`、`is_deleted`、`project_status`、`source_thread_id`。
- 新增本地任务操作接口：`PUT /task/{thread_id}/metadata`、`POST /task/{thread_id}/duplicate`、`DELETE /task/{thread_id}`。
- 所有操作只修改本地 workflow state 的 metadata；复制任务复用现有 artifact refs，不重新调用模型、不复制平台发布、不触发真实发布。
- 软删除默认从任务库隐藏，不物理删除 artifact 文件；归档任务可在“已归档”筛选里找回。
- 本任务没有调用 Sonnet、没有调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 36 Snapshot

2026-06-22 完成“本地任务库持久化与重启恢复”：

- 本地任务库新增文件态索引：`static/guga_artifacts/.task_library/workflows.json`。
- 后端在 start、demo seed、真实长文、真实内容包、发布包重建、任务改名/复制/归档/软删除等路径写入 workflow state 快照。
- 后端重启后，`/api/v1/guga-workflow/list` 会合并内存索引和本地持久化索引；当 LangGraph 内存 state 为空时，`/state/{thread_id}` 会从本地索引恢复。
- 持久化失败不会中断生成或审核流程；空 state 不会覆盖已有有效快照。
- 该能力仍是本地 JSON 索引，不是生产数据库；后续如果要跨设备、多人协作或权限分层，应升级为 SQLite/Postgres 项目空间。
- 本任务没有调用 Sonnet、没有调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 37 Snapshot

2026-06-22 完成“本地任务库健康检查与备份导出”：

- 新增 `GET /api/v1/guga-workflow/task-library/status`，返回本地任务库索引是否存在、任务数量、归档/删除统计、索引大小和检查时间。
- 新增 `POST /api/v1/guga-workflow/task-library/backup`，把 `workflows.json` 复制到 `.task_library/backups/`，用于本地手动备份。
- 产品台本地任务库增加“索引正常/等待创建/需检查”状态提示和“备份”按钮。
- 状态和备份操作只读取或复制本地 JSON 文件，不调用 Sonnet、不调用生图模型、不登录平台、不真实发布。
- 这仍是本地单机备份能力，不替代生产级数据库、云端同步或权限系统。

## Task Package 38 Snapshot

2026-06-22 完成“完整本地项目导出包”：

- 新增 `POST /api/v1/guga-workflow/task/{thread_id}/export`，可把单条本地任务导出为 ZIP。
- 导出包包含 `workflow_state.json`、`export_manifest.json`、`README.md`、可解析的 `artifact://...` 文件和对应 `.meta.json`。
- 若生成图片位于 `static/` 目录内，会一起打包；外部临时路径或找不到的图片会进入 `skipped_files`，不会放宽路径边界。
- 产品台任务卡片新增“导出”按钮，导出成功后显示本地 ZIP 相对路径和包含文件数量。
- 该能力只做本地归档/迁移辅助，不调用模型、不调用图片生成、不登录平台、不真实发布，也不包含 `.env` 或 API key。

## Task Package 39 Snapshot

2026-06-22 完成“产品台低频入口收纳”：

- 产品台本地任务库默认只保留高频操作：刷新、打开任务、改名。
- 复制、归档、删除收进任务卡片的“更多”展开区。
- “导出”和“备份”从产品台隐藏，避免低频维护入口干扰创作主流程；后端 API 和技术能力仍保留。
- 本地任务库健康状态继续保留为轻量提示，但不再展示备份/导出结果消息。
- 本任务只做产品台减负，没有调用 Sonnet、没有调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 40 Snapshot

2026-06-22 完成“产品台信息架构收口”：

- 产品台左侧默认只展示任务进度和本地任务库，不再默认铺开 Provider 详情、事实来源边界和候选/平台/发布包计数。
- 新增“系统状态”轻量摘要条，默认用白话说明是否会自动扣费；需要排查时可点“查看”展开完整状态。
- 展开后仍可看到真实模型调用状态、写稿/生图 Provider 摘要、事实来源边界和生成计数。
- 技术诊断信息没有删除，只是从产品台默认视图收起；技术台仍是 artifact、audit、provider、claim review 等深度检查入口。
- 本任务没有调用 Sonnet、没有调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 41 Snapshot

2026-06-22 完成“修改链路稳定性验收”：

- 验收产品台右侧“当前结果反馈”面板：文案 tab 下输入反馈后，“修改当前文案”和“修改封面图片”按各自边界启用。
- 验收封面 tab：面板标题切到“修改小红书封面方案”，文案按钮禁用，封面图片按钮启用，并要求用户确认后才会调用生图。
- 后端测试已覆盖：文案修改必须 `confirm_cost=true`；失败不覆盖原 artifact；错误不泄露 key；封面重生图必须确认额度；每次只记录单个平台 1 张生成资产。
- 本任务只做验收和记录，没有实际调用 Sonnet、没有实际调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 42 Snapshot

2026-06-22 完成“修改前后对比与回退体验”：

- 产品台右侧“当前结果反馈”面板新增“修改记录”区域。
- 用户在主稿或平台文案 tab 下可以读取最近历史版本、查看当前内容和历史版本的差异，并在确认后回退到所选版本。
- 该能力复用已有 artifact history / diff / rollback API；回退会继续写入 history 和 audit。
- 产品台只展示轻量差异预览和白话操作，不展示 raw JSON；深度审计仍放在技术台。
- 本任务没有调用 Sonnet、没有调用 GPT Image 2 / LCONAI、没有真实平台发布。

## Task Package 43 Snapshot

2026-06-22 完成“最终稳定演示案例与文档乱码修复”：

- `FINAL_DEMO_CHECKLIST.md` 已重写为干净 UTF-8 中文，去掉历史乱码内容。
- 最终演示推荐优先使用产品台「载入演示案例」：它会创建真实本地 workflow state 和 artifact 文件，但不调用 Sonnet、不调用 GPT Image 2 / LCONAI、不登录平台、不真实发布。
- 最终清单明确产品台、技术台、本地发布包、真实模型费用边界和不能夸大的说法。
- 本任务没有新增产品功能，没有调用真实模型，没有接真实平台发布。
