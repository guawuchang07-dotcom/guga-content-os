# Guga Content OS Task Package Log

Updated: 2026-06-22

这个文件记录每个任务包的执行结果。后续每个新窗口完成任务后，都要追加一节，避免项目细节只存在聊天记录里。

## Current Status Snapshot

分支：

```text
guga-content-os
```

本地演示：

```text
Frontend: http://127.0.0.1:3000/guga-os-preview
Backend:  http://127.0.0.1:8201
```

端口注意：

```text
不要使用 8001。当前 Windows 机器把 8001 放进 TCP excluded port range。
```

当前阶段：

```text
已完成后端 Guga workflow MVP、前端产品化工作台、artifact 查看、编辑写回、发布包重建、history/diff/rollback。
最新 /guga-os-preview 已改成“AI 自媒体运营工作台”，右侧生成结果和质量报告已打磨成更接近内容团队审稿的展示；旧技术审稿台保留在 /guga-os-technical。
面试包装材料已完成：INTERVIEW_PACKAGE、RESUME_COPY、DEMO_SCRIPT、INTERVIEW_QA。
技术审稿台已新增审计日志、版本标签、回滚原因和任意两个版本 diff。
research bundle 已从占位升级为最小资料整理闭环：识别 URL 和粘贴资料、抓取普通网页片段、抽取初步事实、标记待人工核查，并联动质量报告事实风险。
Task Package 9 已补上 claim 人工状态和来源可信度治理：每条事实可标记为待确认、已确认、有争议或已移除，保存时写入审计日志；来源会按官方文档、媒体报道、用户粘贴、抓取失败等类型给出可信度提示。
Task Package 10 已补上发布前事实闸门：publish package manifest 写入 `pre_publish_gate`，有争议事实和已移除事实残留会阻止最终发布包通过，阻断尝试会写入审计日志。
Task Package 13 已补上 Provider Smoke Test 安全入口：技术台可手动检查 provider 配置，只有用户二次确认后才会运行一次写稿或生图连通性测试；无 key 时返回 skipped 和缺失变量名，不显示 key。普通 workflow 默认不自动调用真实 provider，除非显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`。
Task Package 24 已把产品台右侧结果区改成更偏产品化的成品预览：主稿和平台稿先展示为平台成品卡片，质量报告、事实风险和发布前确认下移到成品预览之后，产品台不长期展开 raw JSON、artifact refs、history/diff/rollback/audit。
Task Package 25 已把“让 Agent 先理解”产品化成“分析素材和写作方向”：点击后只生成创作方案卡片，不写正文、不生图、不发布；卡片底部可按当前方向继续生成真实内容包。
Task Package 29 已完成第一版产品闭环最终验收：产品台保留三栏结构，技术台保留 artifact / history / diff / rollback / audit / claim review / pre_publish_gate / provider smoke test，最终演示清单已清理成干净中文版。
```

当前仍未完成：

```text
真实 Claude/Sonnet 和 LCONAI/GPT Image 2 已接最小样本路径，但未配置 key 时仍 placeholder/skipped。
真实 provider 仍未做大规模样本评估或生产级成本控制；默认真实调用入口收敛到技术台手动 smoke test。
真实平台发布未接入。
真实搜索引擎、深度 fact verification 和付费模型事实核查还未接入。
生产级 DB 表仍待补齐。
```

## Completed Task Packages

### Task Package 1: Backend Guga Workflow Run Loop

目标：

```text
跑通 Guga 后端 workflow，使 /api/v1/guga-workflow 能完成 start / resume / list / state。
```

结果：

- 后端主流程可启动。
- `python -m compileall -q app tests` 通过。
- Guga 测试通过。
- `/health`、`/api/v1/guga-workflow/list`、`/start`、`/resume/{thread_id}`、`/state/{thread_id}` 实测通过。
- `8001` 端口在 Windows 上被系统排除，后续改用 `8201`。
- 数据库不可用时支持本地 debug/内存 checkpoint fallback，方便演示。

涉及能力：

- `app/api/v1/guga_workflow.py`
- `app/graph/guga_workflow.py`
- `app/graph/guga_state.py`
- `app/graph/utils.py`
- `app/main.py`
- `app/guga/*`

仍未完成：

- 真实 provider key 未配置。
- Postgres 持久化不是当前本地演示的硬依赖。

### Task Package 2: Frontend Preview Connects Real Guga API

目标：

```text
把 /guga-os-preview 从 mock state 接到真实 /api/v1/guga-workflow。
```

结果：

- 前端 Vite 使用 `127.0.0.1:3000`。
- 后端 FastAPI 使用 `127.0.0.1:8201`。
- Vite proxy 默认目标改为 `8201`，可用 `VITE_DEV_API_TARGET` 或 `VITE_API_BASE_URL` 覆盖。
- 页面支持真实 `list / start / resume / state`。
- 实测流程可跑到 `publish_package_review_approve`。
- 页面展示 topic candidates、artifact refs、quality report、skipped visual asset、publish_package_ref。
- `npm run build` 通过。
- 浏览器无白屏、无 Vite overlay、无关键 console error。

涉及文件：

- `frontend/src/GugaOsPreview.vue`
- `frontend/src/api.js`
- `frontend/vite.config.js`
- `frontend/src/router.js`

仍未完成：

- artifact 当时只展示 refs，未展示正文。

### Task Package 2.5: Artifact Viewer

目标：

```text
让 /guga-os-preview 能从 state ledger 点击 artifact ref 并预览正文内容。
```

结果：

- 新增 `GET /api/v1/guga-workflow/artifact?ref=artifact://...`。
- 后端只接受 `artifact://` ref。
- resolved path 必须在 `static/guga_artifacts` 内。
- `.json` 返回 `parsed_json + raw_text`。
- `.md / .txt` 返回 `raw_text`。
- 图片只返回 static URL 或 metadata，不返回 base64。
- 前端可查看：
  - `research_bundle_ref`
  - `article_ref`
  - `platform_draft_refs.*`
  - `quality_report_ref`
  - `visual_plan_ref`
  - `publish_package_ref`
- `pytest tests/test_guga_*.py` 曾验证到 20 passed。
- `npm run build` 通过。

涉及文件：

- `app/api/v1/guga_workflow.py`
- `app/guga/artifacts.py`
- `frontend/src/api.js`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_artifact_api.py`

仍未完成：

- 当时只读，不能编辑写回。

### Task Package 3: Editable Review Area And Package Rebuild

目标：

```text
把 artifact viewer 升级为可编辑审稿区，支持保存 artifact 并重建 publish package。
```

结果：

- 新增 `PUT /api/v1/guga-workflow/artifact`。
- 新增 `POST /api/v1/guga-workflow/rebuild-package/{thread_id}`。
- 可编辑：
  - `article_ref`
  - `platform_draft_refs.*`
  - `publish_package_ref`
  - `visual_plan_ref`
  - `research_bundle_ref`
  - `quality_report_ref`
- 写回安全限制：
  - 只接受 `artifact://`。
  - 只能写 `static/guga_artifacts` 内文件。
  - 只允许 `.md / .txt / .json`。
  - `.py`、图片、越界 ref、`.env` 类文件拒绝。
  - 写入上限 200KB。
  - 写入前创建 `.history/*.bak`。
  - JSON 后端 `json.loads` 校验。
  - publish manifest 额外校验必需字段。
- 前端支持编辑、取消、保存、未保存提示、保存后刷新。
- 编辑 article/platform draft 后可重建本地 publish package。
- 最终发布审核前如有未保存修改，会阻止 approve 并提示先保存。
- `pytest tests/test_guga_*.py` 曾验证到 25 passed。
- `npm run build` 通过。

涉及文件：

- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_artifact_api.py`

仍未完成：

- 当时没有历史 diff 和回滚可视化。

### Task Package 4: Artifact History, Diff And Rollback

目标：

```text
让 artifact 编辑区支持查看 .history 快照、diff 对比和一键回滚。
```

结果：

- 新增或已存在：
  - `GET /api/v1/guga-workflow/artifact/history?ref=artifact://...`
  - `GET /api/v1/guga-workflow/artifact/history/{version}?ref=artifact://...`
  - `GET /api/v1/guga-workflow/artifact/diff?ref=artifact://...&version=...`
  - `POST /api/v1/guga-workflow/artifact/rollback`
- 后端使用 `.history` 文件生成版本列表。
- history version 通过 sha256 匹配，不允许 `../`、`/`、`\`。
- diff 使用 unified diff。
- rollback 前会先备份当前版本，再用历史版本覆盖当前 artifact。
- 前端 artifact viewer 已有：
  - 历史版本列表。
  - 历史内容预览。
  - changed lines 统计。
  - diff view。
  - 回滚按钮和确认框。
  - 回滚后刷新 artifact、history 和 state。

涉及文件：

- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_artifact_api.py`

验证结果：

- `python -m compileall -q app tests` 通过。
- PowerShell 下 `pytest tests/test_guga_*.py` 通配符不会展开，使用等价文件列表执行后 `30 passed`。
- `cd frontend && npm run build` 通过。
- 后端健康检查 `http://127.0.0.1:8201/health` 返回 `200`。
- 浏览器验证完成：启动任务、选题、approve 到发布包、编辑 article 两次、看到 2 个 history 快照、diff 同时有新增/删除、回滚后刷新仍持久化。
- 安全探针：非法 version、越界 ref、非允许后缀均返回 `400`。
- 页面无 page error、无 failed request、无关键 console error。

仍未完成：

- 保存和回滚已经有文件历史，但还没有独立的“审计日志”：谁改的、为什么改、版本标签是什么。
- 只能围绕当前 artifact 的 history 使用，后续可增强为任意两个版本互相比较。

### Long Task A: Frontend Product Experience Redesign

目标：

```text
把 /guga-os-preview 从技术调试台改成面试官一眼能看懂的“AI 自媒体运营工作台”。
```

结果：

- `/guga-os-preview` 现在使用新的 `ContentOpsStudio.vue`。
- `/guga-os-technical` 保留旧的 `GugaOsPreview.vue`，继续承载完整 artifact 查看、编辑、history、diff、rollback。
- 第一屏按用户手绘图调整为：
  - 左侧任务进度。
  - 中间 Agent 对话和长文本输入。
  - 右侧生成结果预览。
- 页面主标题改成“AI 自媒体运营工作台”，第一屏不再使用“咕嘎”作为产品名。
- 右侧预览支持平台切换：
  - 主稿。
  - 小红书。
  - 公众号。
  - 抖音图文。
  - X/Twitter。
  - 封面。
  - 发布包。
- 技术细节通过 hover panel 隐藏：
  - 左侧“任务详情”。
  - 右侧“工程细节”。
- 后端默认平台从 2 个扩展为 4 个：
  - 小红书。
  - 公众号。
  - 抖音图文。
  - X/Twitter。
- 封面方案默认按 4 个平台生成 visual plan；图片 provider 未配置时返回 skipped asset。
- 抖音当前只生成图文文案，不生成短视频脚本。

涉及文件：

- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/router.js`
- `app/guga/writer_service.py`
- `app/graph/guga_workflow.py`
- `app/guga/visual_service.py`
- `tests/test_guga_writer_quality.py`
- `tests/test_guga_visual_publish.py`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`

验证结果：

- `python -m compileall -q app tests` 通过。
- 项目 `.venv` 下 `pytest tests/test_guga_*.py` 等价文件列表执行通过：31 passed。
- `cd frontend && npm run build` 通过。
- 后端已重启到 `http://127.0.0.1:8201`，健康检查 `200`。
- 浏览器完整跑通 start -> 选题 -> 内容审核 -> 发布包审核。
- 右侧最终 tabs 包含：主稿、小红书、公众号、抖音图文、X/Twitter、封面、发布包。
- 封面 tab 可看到 4 个平台的封面方案和 4 个 skipped assets。
- 默认状态左右 hover panel 只露出约 34px 入口，鼠标悬浮后展开。
- 浏览器检查无 console error，无 failed request。

仍未完成：

- 真实 Claude/Sonnet key 未接入，平台文案仍可能是 placeholder。
- 真实 LCONAI/GPT Image 2 key 未接入，封面图片仍是 skipped asset。
- 真实平台发布未接入。

### Long Task C / Task Package 5: Content Output And Quality Report Polish

目标：

```text
把 /guga-os-preview 的右侧“生成结果预览”和质量报告打磨成非技术面试官也能一眼看懂的内容审稿工作台。
```

结果：

- 页面主标题继续是“AI 自媒体运营工作台”，第一屏不使用“咕嘎”作为产品名。
- 保持第一屏三栏结构：左侧任务进度，中间 Agent 对话和长文本输入，右侧生成结果预览；中间 Agent 面板仍是视觉中心。
- 右侧 tabs 保留并覆盖：主稿、小红书、公众号、抖音图文、X/Twitter、封面、发布包。
- 每个平台使用不同展示方式：
  - 主稿：正式长文预览。
  - 小红书：笔记式标题、分段、清单和标签。
  - 公众号：标题、摘要和正文结构。
  - 抖音图文：封面文案、图文页要点、发布说明，不生成短视频脚本。
  - X/Twitter：thread 分条展示。
  - 封面：展示平台、比例、风格路线、prompt、skipped 原因。
  - 发布包：按平台分组展示最终交付内容和本地发布边界。
- 质量报告改成白话卡片：总体状态、AI 腔风险、禁用词风险、Hook、CTA、事实待核查、长句/可读性。
- Agent 对话区新增理解总结：核心观点、改写角度、已生成版本。
- 技术 refs、history、diff、rollback 仍隐藏在 hover panel 和 /guga-os-technical 中。

涉及文件：

- `frontend/src/ContentOpsStudio.vue`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/README.md`

验证结果：

- `cd frontend && npm run build` 通过。
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py` 通过，31 passed。
- 浏览器完整流程验证通过：start -> 采用推荐选题 -> 内容审核通过 -> 发布包通过。
- 浏览器验证确认：页面不白屏，中间 Agent 面板视觉居中，右侧 tabs 齐全，封面 tab 有 4 个平台方案，质量报告为白话卡片，左右 hover panel 保持隐藏技术细节，无 console error，无 failed request。
- 截图：`C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-content-ops-task5-polish.png`。

仍未完成：

- 真实 Claude/Sonnet key 未接入，写稿 provider 未配置时仍允许 placeholder。
- 真实 LCONAI/GPT Image 2 key 未接入，封面图片仍可能是 skipped asset。
- 真实小红书、公众号、抖音、X/Twitter 发布未接入。
- 当时真实搜索、资料抓取和事实核查仍未接入；现在 Task Package 8 已补上最小资料整理和事实风险提示闭环。

下一步建议：

- Long Task D：整理面试包装、架构图、演示脚本和简历项目描述。已在 Task Package 6 完成。

### Long Task D / Task Package 6: Interview Packaging

目标：

```text
把 AI 自媒体运营工作台整理成能直接放进简历网站、能讲给面试官听的成品材料。
```

结果：

- 新增 `INTERVIEW_PACKAGE.md`，包含一句话总结、解决问题、当前系统形态、mermaid 架构图、已完成能力、项目亮点、缺点风险、30 秒/3 分钟/10 分钟讲稿、常见问答速览和演示顺序。
- 新增 `RESUME_COPY.md`，包含简历短版、详细版、作品集卡片、项目亮点、技术栈和“不建议夸大”的表述。
- 新增 `DEMO_SCRIPT.md`，包含产品台演示、技术台演示、30 秒开场、3 分钟讲稿、10 分钟提纲、provider skipped 解释和后端离线解释。
- 新增 `INTERVIEW_QA.md`，覆盖普通脚本 vs 工作流、为什么用 LangGraph、为什么保留人工审核、为什么不直接发布、为什么用 artifact、artifact 安全、质量报告、真实模型状态、真实发布状态、后续路线等问题。
- README 已加入新文档入口。
- `LONG_TASK_PLAN.md` 已把 Long Task D 标记为文档版完成。
- `INTERVIEW_ARCHITECTURE_SUMMARY.md` 已加入面试材料索引，并把最佳演示流改成产品台优先、技术台补充。
- 文案遵循“白话先讲清楚，专业名词放括号里”的写法。
- 明确当前真实边界：不读取 `.env`，不展示 API key，不宣称真实发布，不把 placeholder/skipped 说成真实模型输出。

涉及文件：

- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/RESUME_COPY.md`
- `docs/guga-content-os/DEMO_SCRIPT.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`

验证结果：

- 读取并核对了现有项目记忆文档。
- `http://127.0.0.1:3000/guga-os-preview` 返回 `200`，并通过桌面浏览器确认产品台真实渲染为“AI 自媒体运营工作台”三栏结构。
- `http://127.0.0.1:3000/guga-os-technical` 返回 `200`，并通过截图确认技术审稿台仍存在。
- `http://127.0.0.1:8201/health` 返回 `200`。
- 文档结构人工检查通过：标题层级清楚，材料可直接复制到简历网站或作品集。
- 本任务只改文档，没有改业务代码，因此未重新运行 `npm run build`、`compileall` 或 pytest。
- 截图：
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task6-preview-desktop.png`
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task6-technical-current.png`

仍未完成：

- 真实 Claude/Sonnet key 未接入，写稿 provider 未配置时仍允许 placeholder。
- 真实 LCONAI/GPT Image 2 key 未接入，封面图片仍可能是 skipped asset。
- 真实小红书、公众号、抖音、X/Twitter 发布未接入。
- 当时真实搜索、资料抓取和事实核查仍未接入；现在 Task Package 8 已完成最小闭环，但深度搜索和事实认证仍待增强。
- 当时独立审计日志、版本标签和任意两个历史版本 diff 还未做；现在 Task Package 7 已完成第一版。

下一步建议：

- Long Task B 已在 Task Package 7 完成第一版。
- Task Package 8 已完成 research/fact-risk 最小闭环；后续可继续做真实搜索、可信度评分，或把 `RESUME_COPY.md` 和截图放到作品集页面。

### Long Task B / Task Package 7: Audit Log And Version Governance

目标：

```text
把“谁改了什么、为什么改、改前改后是什么”从单纯文件历史升级成可查询的审计时间线和版本治理能力。
```

结果：

- 新增本地审计日志，保存到每个 artifact 所在任务目录的 `.audit/guga_audit_log.jsonl`。
- 新增版本标签元数据，保存到同目录 `.audit/version_labels.json`。
- 保存 artifact 时会记录：
  - 操作者：当前本地演示使用 `debug/local user`。
  - 操作类型：`save`。
  - 修改原因 / 备注。
  - 目标 artifact。
  - 旧版本 hash / 新版本 hash。
  - 版本标签，例如“人工精修版”。
- 回滚 artifact 时会记录：
  - 操作类型：`rollback`。
  - 回滚原因。
  - 回滚目标版本。
  - 回滚前版本和回滚后版本。
  - 回滚版本标签。
- 重建发布包时会记录：
  - 操作类型：`rebuild_package`。
  - 重建原因。
  - 新 publish package 版本。
  - 关联的 article、platform drafts、quality report、visual plan、research bundle refs。
- 新增任意两个版本 diff，不再只能比较“历史版本 vs 当前版本”。
- 新增版本标签 API，可以给历史版本或当前版本打标签。
- `/guga-os-technical` 的 artifact viewer 新增：
  - 修改原因输入。
  - 版本标签选择。
  - 历史版本标签展示。
  - 任意两个版本 diff 选择器。
  - 回滚原因输入。
  - 审计时间线，用白话展示保存、回滚、重建、打标签记录。
- `/guga-os-preview` 产品台主标题和三栏结构未改；技术细节仍主要留在 `/guga-os-technical`。

涉及文件：

- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_artifact_api.py`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`

新增 API：

```text
GET  /api/v1/guga-workflow/artifact/audit?ref=artifact://...
GET  /api/v1/guga-workflow/artifact/diff-versions?ref=artifact://...&before_version=...&after_version=...
PUT  /api/v1/guga-workflow/artifact/version-label
```

已有 API 增强：

```text
PUT  /api/v1/guga-workflow/artifact
POST /api/v1/guga-workflow/artifact/rollback
POST /api/v1/guga-workflow/rebuild-package/{thread_id}
```

安全边界：

- 所有 artifact ref 仍只接受 `artifact://`。
- 当前 artifact、`.history`、`.audit` 目录 resolve 后都必须位于 `static/guga_artifacts` 内。
- version 参数禁止包含 `/`、`\`、`..`，只通过内容 hash 匹配对应 artifact 的历史文件。
- 写回和回滚仍只允许 `.md / .txt / .json`。
- `.json` 写回和 JSON 回滚仍会先做 `json.loads` 校验。
- publish package manifest 仍校验必需字段。
- 图片、`.py`、`.env`、越界路径和非法后缀仍拒绝写入。

验证结果：

- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py` 通过，35 passed。
- `cd frontend && npm run build` 通过。
- 浏览器验证通过：
  - `/guga-os-technical` 通过 UI 跑完 start -> 选题 -> 内容审核 -> 打开 article -> 编辑保存。
  - 技术台可见历史快照、版本治理、审计时间线和保存记录。
  - `/guga-os-preview` 主标题仍为“AI 自媒体运营工作台”，三栏结构仍在。
  - Playwright 检查无 console error、无 failed request、无 4xx/5xx response。
- 截图：
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task7-technical-governance.png`
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task7-preview-product.png`

仍未完成：

- 真实 Claude/Sonnet key 未接入，写稿 provider 未配置时仍允许 placeholder。
- 真实 LCONAI/GPT Image 2 key 未接入，封面图片仍可能是 skipped asset。
- 真实小红书、公众号、抖音、X/Twitter 发布未接入。
- 当时真实搜索、资料抓取和事实核查仍未接入；现在 Task Package 8 已补上最小资料整理和事实风险提示闭环。
- 审计日志当前是本地 JSONL 文件，生产级多人协作还应落到数据库并接入真实用户权限。

下一步建议：

- 继续做更深的来源质量评分、搜索接入或生产级 content task / artifact metadata / review decision / audit log 数据表。

### Task Package 8: Research Bundle And Fact-Risk Minimal Loop

目标：

```text
把 research bundle 从占位升级为“先整理资料，再标出事实风险”的最小闭环。
```

结果：

- 新增本地 `research_service`，不调用付费模型，也不读取任何 `.env`。
- 从用户输入中识别 `http/https` URL，并阻止 `file://`、localhost、内网 IP、单标签主机和 `.local/.lan/.internal` 等风险目标。
- URL 抓取使用普通静态请求，不执行 JS；设置超时和响应大小上限；提取 title、meta description 和正文片段。
- 抓取失败不会中断 workflow，而是写入 `fetch_failures`，供技术台和质量报告展示。
- 从用户输入中识别“根据以下资料 / 原文如下 / 来源 / 资料 / 参考 / source”等来源片段；长文本也会作为用户粘贴来源片段处理。
- 使用规则抽取初步事实：
  - 数字、比例、价格、日期。
  - 公司、产品、模型名。
  - “第一、最好、最便宜、提升、下降、超过、取代”等高风险判断。
  - 明确结论句。
- 每条事实包含 `claim`、`source_ref`、`source_label`、`evidence_status` 和 `why_needs_verification`。
- `build_research_bundle` 节点现在写入结构化 JSON artifact，而不是 TODO Markdown 占位。
- 质量报告新增 `fact_check_summary`：
  - 事实待核查数量。
  - 只有用户输入支撑的事实数量。
  - 已抓取来源数量。
  - URL 抓取失败数量。
  - 待核查事实和抓取失败明细。
- `/guga-os-preview` 的质量报告区域新增事实风险摘要，保持三栏产品台结构，不把技术 JSON 摊开。
- `/guga-os-technical` 打开 `research_bundle_ref` 时可结构化查看来源摘要、用户粘贴资料、初步事实清单、待核查事实和抓取失败记录。
- Artifact 编辑、history、diff、rollback、audit 能力保持不变。

涉及文件：

- `app/guga/research_service.py`
- `app/graph/guga_workflow.py`
- `app/guga/quality_service.py`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_research_service.py`
- `tests/test_guga_writer_quality.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`

验证结果：

- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py tests/test_guga_research_service.py` 通过，`41 passed`。
- `cd frontend && npm run build` 通过。

仍未完成：

- 没有接真实 Claude/Sonnet key。
- 没有接 LCONAI/GPT Image 2 key。
- 没有接真实小红书、公众号、抖音或 X/Twitter 发布。
- 还没有接真实搜索引擎、引用可信度评分、跨来源一致性检查或大模型事实核查。
- 当前抓取片段只能作为“待人工审核的证据”，不能说成事实已被完全验证。

下一步建议：

- 做来源可信度和引用质量评分，例如区分官方文档、媒体报道、个人博客和二次转载。
- 增加“人工确认事实”状态，把待核查 claim 标成已确认、存疑或删除。
- 后续接真实 search provider 或低成本检索服务，再考虑模型辅助 fact extraction。

### Task Package 9: Claim Review And Source Credibility Governance

目标：
```text
把事实风险从“系统提示”推进到“人工确认流程”：每条 claim 可以确认、标记有争议或移除，每个来源都有可信度提示，并把最终状态写进质量报告、发布包摘要和审计日志。
```

结果：
- research bundle 里的来源和 claim 现在会补稳定 id，便于后续保存人工审核状态。
- 每条 claim 新增 `review_status`、`reviewer`、`reviewed_at`、`review_note`、`removed_reason` 等字段。
- 支持状态：`pending` 待确认、`confirmed` 已确认、`disputed` 有争议、`removed` 已移除。
- 来源会补 `source_type`、`credibility_level`、`credibility_hint`，用于提示官方文档、公司公告、媒体报道、博客社区、用户粘贴、已抓取网页和抓取失败等类型。
- 新增 claim 查询和审核 API：
  - `GET /api/v1/guga-workflow/artifact/claims?ref=artifact://...`
  - `PUT /api/v1/guga-workflow/artifact/claim-review`
- claim 审核保存复用 artifact 写回安全链路：写回前做 JSON 校验、版本冲突检查、`.history` 快照，并写入 `.audit`。
- 审计日志新增 `claim_review_update`，记录 claim_id、旧状态、新状态、审核人、备注和版本前后 hash。
- 质量报告 `fact_check_summary` 新增 pending / confirmed / disputed / removed / high_risk_sources 等统计，并明确“人工确认不是绝对真实保证”。
- publish package manifest 的 `audit.fact_review_summary` 会包含最终事实确认摘要。
- `/guga-os-preview` 只展示白话事实确认摘要，不展开 claim 表格。
- `/guga-os-technical` 打开 research bundle 后可以看到来源列表、claim 列表、状态选择、审核备注和保存按钮。
- 修正产品台“刷新”按钮：现在会重新读取当前 thread state，避免技术台改完 claim 后产品台摘要停留在旧质量状态。

涉及文件：
- `app/guga/research_service.py`
- `app/api/v1/guga_workflow.py`
- `app/guga/quality_service.py`
- `app/guga/publish_package.py`
- `frontend/src/api.js`
- `frontend/src/GugaOsPreview.vue`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_research_service.py`
- `tests/test_guga_artifact_api.py`
- `tests/test_guga_writer_quality.py`
- `tests/test_guga_visual_publish.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证结果：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py tests/test_guga_research_service.py` 通过，`47 passed`。
- `cd frontend && npm run build` 通过。
- 浏览器验证通过：
  - `/guga-os-preview` 可完整跑通 start -> 采用推荐选题 -> 内容审核通过 -> 发布包通过。
  - 产品台能看到事实风险摘要、待确认数量、高风险来源和抓取失败提示，三栏结构和 tabs 保持不变。
  - `/guga-os-technical` 打开 `research_bundle_ref` 后能看到来源列表、claim 列表、状态选择和备注输入。
  - 技术台成功把两条 claim 分别保存为已确认和有争议，`.history` 出现快照，审计时间线出现 `事实状态审核`。
  - 浏览器无 page error、无 failed request；仅有 Vite dev 和 Tailwind CDN 的开发期 warning。
- 截图：
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task9-preview-final-postpatch.png`
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task9-technical-claims-before.png`
  - `C:/Users/ftgjh/Documents/懂王ai/.codex-run/guga-task9-technical-claims-after.png`

仍未完成：
- 没有接真实 Claude/Sonnet key。
- 没有接 LCONAI/GPT Image 2 key。
- 没有接真实小红书、公众号、抖音或 X/Twitter 发布。
- 没有把人工确认说成“事实绝对真实”；当前只是记录人工审核状态和备注。
- 真实搜索引擎、跨来源一致性检查和更强事实认证仍待后续接入。

下一步建议：
- 做“发布前事实闸门”：当存在 disputed claim 时，在最终发布包审核前明确提示或阻止真实发布适配器。
- 把本地 JSONL 审计和 claim review 状态迁移到生产级数据库表，并接入真实用户身份。
- 后续再接真实 search provider，做跨来源一致性和引用质量评分。

### Task Package 10: Pre-Publish Fact Gate

目标：
```text
把事实确认状态从“展示提醒”推进到“发布前规则”：如果还有有争议事实，或已移除事实仍残留在正文/平台草稿里，最终发布包审核不能静默通过。
```

结果：
- 新增 `app/guga/pre_publish_gate.py`，提供 `evaluate_pre_publish_gate(...)` 和 `summarize_pre_publish_gate(...)`。
- publish package manifest 新增 `pre_publish_gate`：
  - `status`: `pass / review / blocked`。
  - `can_publish`。
  - `blocked_reasons` / `warning_reasons`。
  - `disputed_claims` / `pending_claims` / `removed_claims_still_present`。
  - confirmed / pending / disputed / removed 统计和生成时间。
- 闸门规则：
  - 存在 `disputed` claim：`blocked`。
  - `removed` claim 仍出现在主稿或平台草稿：`blocked`。
  - 存在 `pending` claim：`review`，允许人工继续本地审核但提示风险。
  - 没有 claim：`review`，不默认 pass。
  - 所有有效 claim 都已确认或移除，且移除内容不再残留：`pass`。
- `GugaPublishPackageService.build_package(...)` 会读取 research bundle、主稿和平台草稿，生成 `pre_publish_gate` 并写入 manifest。
- 发布包 README 会写入一条白话说明：当前闸门状态是否建议进入人工最终审核。
- 生成或重建发布包时会写入 `pre_publish_gate_evaluated` 审计记录。
- `ContentState`、`build_publish_package_node`、最终发布包 interrupt payload 和 resume response 都包含 `pre_publish_gate`。
- 最终发布包审核时，如果用户在 `review_guga_publish_package` interrupt 下提交 `approve` 且 gate 为 `blocked`：
  - 后端返回 `409`。
  - 写入 `blocked_publish_attempt` 审计记录。
  - 不推进 LangGraph 到完成态。
- 内容审核 `approve` 不受事实闸门影响。
- `/guga-os-preview` 产品台新增白话“发布前确认”卡片，只展示状态、阻断/提醒数量和简短说明。
- `/guga-os-technical` 技术台在 quality report / publish package artifact 视图中展示完整 `pre_publish_gate` 细节，包括 disputed / pending / removed 残留 claim 列表。
- 技术台审计时间线新增中文标签：
  - `pre_publish_gate_evaluated`：发布前事实闸门。
  - `blocked_publish_attempt`：被拦截的发布审核。

涉及文件：
- `app/guga/pre_publish_gate.py`
- `app/guga/publish_package.py`
- `app/graph/guga_state.py`
- `app/graph/guga_workflow.py`
- `app/api/v1/guga_workflow.py`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_pre_publish_gate.py`
- `tests/test_guga_visual_publish.py`
- `tests/test_guga_artifact_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证结果：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_pre_publish_gate.py tests/test_guga_visual_publish.py tests/test_guga_artifact_api.py tests/test_guga_workflow_api.py` 通过，`34 passed`。
- 完整 Guga 测试、前端 build 和浏览器验证见本任务最终交付记录。

仍未完成：
- 没有接真实 Claude/Sonnet key。
- 没有接 LCONAI/GPT Image 2 key。
- 没有接真实小红书、公众号、抖音或 X/Twitter 发布。
- 发布前事实闸门只检查人工 review 状态和文本残留，不自动判断事实真假。
- 真实搜索引擎、跨来源一致性检查、引用可信度评分仍待后续接入。

下一步建议：
- 接真实搜索和来源引用，补跨来源一致性检查。
- 把本地 JSONL 审计、claim review、pre_publish_gate 和 artifact metadata 迁移到生产级数据库。
- 在真实平台发布适配器接入前增加幂等、防重复发布和二次人工确认。

### Task Package 11: 演示稳定包

目标：

```text
让面试现场不用临时输入、不依赖实时网页、不依赖真实模型 key，也能一键生成一套稳定、可复现的 Guga Content OS 演示案例。
```

结果：

- 新增本地稳定 demo seed service，固定生成 `demo_content_ops_...` 任务。
- 新增后端 API：
  - `POST /api/v1/guga-workflow/demo/seed`
  - `GET /api/v1/guga-workflow/demo/latest`
- demo seed 会写入完整本地 artifacts：
  - research bundle。
  - confirmed / pending / disputed / removed claims。
  - 主稿。
  - 小红书、公众号、抖音图文、X/Twitter 平台草稿。
  - quality report。
  - visual plan。
  - skipped generated assets。
  - publish package manifest。
  - audit log。
  - version label。
- 产品台 `/guga-os-preview` 新增「载入演示案例」按钮。
- 技术台 `/guga-os-technical` 新增「打开最新演示」和「重新生成演示」入口。
- demo 返回结构与 `GET /api/v1/guga-workflow/state/{thread_id}` 保持一致，前端复用现有 state、artifact、质量报告、事实闸门和发布包预览逻辑。
- 稳定 demo 默认包含一条 disputed claim，用来展示 `pre_publish_gate.status = blocked` 和发布前风险拦截边界。
- 新增 `DEMO_STABLE_FLOW.md` 作为现场演示准稿，明确哪些是真实本地流程，哪些仍是 placeholder/skipped。

涉及文件：

- `app/guga/demo_seed.py`
- `app/api/v1/guga_workflow.py`
- `app/graph/guga_state.py`
- `app/guga/research_service.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_demo_seed.py`
- `docs/guga-content-os/DEMO_STABLE_FLOW.md`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/DEMO_SCRIPT.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证结果：

- `python -m compileall -q app tests`：通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py tests/test_guga_research_service.py tests/test_guga_pre_publish_gate.py tests/test_guga_demo_seed.py`：通过，`58 passed`。
- `cd frontend && npm run build`：通过。
- 浏览器验证：产品台一键载入演示、技术台打开最新演示均通过；无白屏、无 console error、无 failed request。
- 截图：
  - `.codex-run/guga-task11-preview-demo.png`
  - `.codex-run/guga-task11-technical-demo.png`

仍未完成：

- 没有接真实 Claude/Sonnet key。
- 没有接 LCONAI/GPT Image 2 key。
- 没有接真实小红书、公众号、抖音或 X/Twitter 发布。
- 稳定 demo source 是内置演示资料，不是真实网页抓取结果。
- 稳定 demo 的事实闸门用于展示人工审核状态和风险阻断，不代表系统自动判断事实真假。

下一步建议：

- 接真实搜索和跨来源一致性检查，但保持 demo seed 作为面试稳定兜底。
- 把 demo metadata、audit log、claim review 和 pre_publish_gate 迁移到生产级数据库。
- 为稳定演示增加 `review` / `pass` 两条可切换场景，分别展示风险提醒和最终通过。

### Task Package 12: 真实模型最小接入

目标：

```text
只接一个最小真实样本路径，证明写稿 provider 和生图 provider 边界真的能跑；无 key 时继续安全降级，不影响 workflow。
```

结果：

- 写稿 provider 继续复用已有变量：
  - `GUGA_CLAUDE_BASE_URL`
  - `GUGA_CLAUDE_MODEL`
  - `GUGA_CLAUDE_API_KEY`
- 生图 provider 继续复用已有变量：
  - `LCONAI_BASE_URL`
  - `LCONAI_API_KEY`
  - `GUGA_IMAGE_MODEL`
  - 兼容旧 `IMAGE_MODEL` 的 `gpt-image...` 前缀。
- `GugaWriterService` 新增统一 `provider_status`：
  - 未配置时显示 `placeholder`。
  - provider 能力已保留为最小样本路径；普通 workflow 默认通过 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 禁用真实调用。
  - artifact metadata 写入 `provider / provider_mode / model / usage / provider_error`。
- `GugaVisualService` 新增统一 `provider_status`：
  - 未配置时继续生成 skipped asset。
  - provider 能力已保留为最小样本路径；普通 workflow 默认不自动生图，技术台 smoke test 可手动验证单张样本。
  - generated asset 写入 `static_url / image_url / file_path / model / usage / endpoint / response_id / provider_mode`。
- `ContentState` 新增 `provider_status`，产品台和技术台可直接展示写稿/生图状态。
- `/guga-os-preview` 左侧任务进度区新增“真实模型状态”摘要，不挤压中间 Agent 面板。
- `/guga-os-preview` 封面 tab 支持显示真实图片样本。
- `/guga-os-technical` 模型路由和 artifact viewer 可看到 provider metadata、模型名、usage 和错误原因。
- 稳定 demo seed 也写入 provider_status，明确 demo 不调用真实模型和图片 provider。

涉及文件：

- `app/guga/writer_service.py`
- `app/guga/visual_service.py`
- `app/graph/guga_state.py`
- `app/graph/guga_workflow.py`
- `app/guga/demo_seed.py`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_writer_quality.py`
- `tests/test_guga_visual_publish.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证结果：

- `python -m compileall -q app tests`：通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_writer_quality.py tests/test_guga_visual_publish.py tests/test_guga_providers.py -q`：通过，`13 passed`。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py tests/test_guga_research_service.py tests/test_guga_pre_publish_gate.py tests/test_guga_demo_seed.py`：通过，`60 passed`。
- `cd frontend && npm run build`：通过。
- 浏览器验证：`/guga-os-preview` 和 `/guga-os-technical` 均可打开，provider 状态显示清楚；无白屏、无 console error、无 failed request。
- 截图：
  - `.codex-run/guga-task12-preview-provider-status.png`
  - `.codex-run/guga-task12-technical-provider-status.png`

仍未完成：

- 本任务没有把任何真实 key 写入代码或文档。
- 如果本地没有配置 key，真实 provider 不会被调用，页面显示 placeholder/skipped。
- 普通 workflow 默认不自动调用真实 provider；需要显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 才允许 workflow 内试跑。
- 本任务不接真实平台发布。
- 本任务只做最小样本：主稿最多一次真实写稿调用，封面最多一张真实图片。

下一步建议：

- 用户确认可用 key 和预算后，跑一次真实写稿主稿样本或真实小红书封面样本。
- 增加 provider smoke-test API，但仍要避免回显 key。
- 将 provider 调用成本、模型名和 response_id 迁移到生产级数据库审计表。

### Task Package 13: Provider Smoke Test 安全入口

目标：

```text
做一个很小、很安全的真实模型连通性测试入口：有 key 时只手动跑一次主稿或一张封面；没 key 时只提示未配置，不报错、不扣费、不暴露 key。
```

结果：

- 新增 provider 配置状态接口：
  - `GET /api/v1/guga-workflow/providers/status`
  - 返回 writer/image 是否配置、model 名称、base_url 是否配置、缺失环境变量名。
  - 不返回任何 API key，也不返回 key 片段。
- 新增 provider smoke test 接口：
  - `POST /api/v1/guga-workflow/providers/smoke-test`
  - body: `{ "provider": "writer" | "image", "confirm_cost": true }`
  - `confirm_cost` 不为 true 时直接返回 400，不调用外部 provider。
  - 未配置 key 时返回 `skipped`，记录缺失变量名，不调用外部 provider。
  - writer 只生成一段短样本文案，image 只生成一张小红书封面样本。
- 新增 smoke test 结果列表接口：
  - `GET /api/v1/guga-workflow/providers/smoke-tests?limit=...`
  - 读取本地 smoke test artifact，供技术台展示最近结果。
- 新增本地结果 artifact：
  - task 目录：`provider_smoke_tests`
  - kind: `provider_smoke_test_writer_*` / `provider_smoke_test_image_*`
  - 记录 provider、status、model、started_at、finished_at、latency_ms、usage、response_id、image_path/static_url 或 error_message。
  - 不包含 key。
- `/guga-os-technical` 新增 Provider smoke test 面板：
  - 检查配置。
  - 运行写稿 smoke test。
  - 运行生图 smoke test。
  - 浏览器二次确认后才会 POST `confirm_cost=true`。
  - 最近测试结果可见。
- `/guga-os-preview` 保持产品台三栏结构，只在 hover 技术入口提供“去技术台测试 provider”链接。
- 普通 Guga workflow 默认不自动调用真实 provider；新增 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 安全默认开关。
- writer/image provider 失败信息在写入 smoke test、state 或 artifact metadata 前会做脱敏，避免裸 key 或 `Authorization` 片段进入页面和文件。

涉及文件：

- `app/guga/provider_smoke_test.py`
- `app/api/v1/guga_workflow.py`
- `app/core/config.py`
- `app/graph/guga_workflow.py`
- `app/guga/writer_service.py`
- `app/guga/visual_service.py`
- `frontend/src/api.js`
- `frontend/src/GugaOsPreview.vue`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_provider_smoke_test.py`
- `tests/test_guga_writer_quality.py`
- `tests/test_guga_visual_publish.py`
- `.env.example`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证结果：

- `python -m compileall -q app tests`：通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_providers.py -q`：通过，`10 passed`。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py tests/test_guga_research_service.py tests/test_guga_pre_publish_gate.py tests/test_guga_demo_seed.py tests/test_guga_provider_smoke_test.py`：通过，`67 passed`。
- `cd frontend && npm run build`：通过。
- 浏览器验证：`/guga-os-technical` 和 `/guga-os-preview` 均可打开；技术台 provider 面板可见；产品台保持三栏结构。

仍未完成：

- 本任务没有把任何真实 key 写入代码或文档。
- 如果本地没有配置 key，真实 provider 不会被调用，smoke test 返回 skipped。
- 普通 workflow 默认不自动调用真实 provider，避免页面加载、workflow resume 或 demo seed 意外消耗额度。
- 本任务不接真实平台发布。
- smoke test 只是连通性测试，不是批量生产，不代表完整真实模型评估。

下一步建议：

- 给 smoke test 结果增加数据库表，按 user/provider/model/date 查询。
- 增加成本预算提示和每人每日 smoke test 次数限制。
- 用户准备好 key 和预算后，手动跑一次 writer 或 image smoke test 作为面试演示证据。

### Task Package 14: 简历网站集成

目标：

```text
把 Guga Content OS / AI 自媒体运营工作台整理成个人简历网站里的高质量项目案例，让面试官不用看源码也能看懂项目价值。
```

结果：

- 已定位简历网站项目：
  - `D:\自动化工具\_website_publish\candidate-profile-website-01`
  - 本地预览：`http://127.0.0.1:3001/resume`
- `/resume` 项目经历区新增“AI 自媒体运营工作台”项目案例。
- profile 项目入口列表新增“AI 自媒体运营工作台”，可跳到 `/resume#resume-projects`。
- 项目详情包含：
  - 一句话总结。
  - 项目背景。
  - 系统流程。
  - 我负责什么。
  - 结果 / 价值。
  - 使用工具。
  - 可验证证据。
  - 当前不能夸大的边界。
- 新增截图素材到简历站：
  - `guga-preview-demo.png`
  - `guga-technical-demo.png`
  - `guga-prepublish-gate.png`
  - `guga-provider-status.png`
- 网站文案继续强调：
  - 当前只生成本地 publish package，不代表真实发布。
  - 真实 provider 是受控 smoke test 或显式开关，不在普通 workflow / demo seed 中自动扣费。
  - 稳定 demo 不抓实时网页。
  - 事实确认是人工审核状态，不是系统自动判断真假。

涉及文件：

- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\ResumePage.tsx`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\CandidateSystemPage.tsx`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\resume-page.css`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\candidate-system.css`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\assets\static\media\guga\*.png`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/RESUME_COPY.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`

验证结果：

- `npm run typecheck` 通过。
- `npm run build:web` 通过；仅有 Vite CJS Node API deprecated 和 chunk size warning，不影响构建产物。
- `npm run dev:web -- --host 127.0.0.1 --port 3001` 已启动本地预览。
- `Invoke-WebRequest http://127.0.0.1:3001/resume -UseBasicParsing` 返回 200。
- 浏览器验证通过：桌面 1440x1100 和移动端 390x844 均能看到 Guga 项目案例、`SYSTEM FLOW`、`CURRENT BOUNDARY` 和 4 张 Guga 截图；无 console error、无 page error、无 failed request、无 HTTP error、无横向溢出。
- 浏览器截图：
  - `D:\自动化工具\_website_publish\candidate-profile-website-01\qa-screenshots\guga-content-os-resume-desktop.png`
  - `D:\自动化工具\_website_publish\candidate-profile-website-01\qa-screenshots\guga-content-os-resume-mobile.png`

仍未完成：

- 未部署到公网；本次不擅自 git push 或 Cloudflare Pages 部署。
- 未接真实平台发布。
- 未把真实 provider smoke test 结果说成生产级批量生成能力。

下一步建议：

- 用户确认后再走 Cloudflare Pages 发布流程。
- 独立项目详情页已在 Task Package 19 完成；后续如需要再补公开视频演示。

### Task Package 15: 真实模型调用状态提示修复包

目标：

```text
把“provider 已配置”和“普通 workflow 是否允许真实调用”分开展示，避免用户看到 key 已配置后误以为普通 workflow 一定会调用 Sonnet 或图片模型。
```

结果：

- `GET /api/v1/guga-workflow/providers/status` 增加 workflow 级状态：
  - `workflow_real_provider_enabled`
  - `workflow_mode`
  - `workflow_mode_label`
  - `requires_restart_hint`
- writer/image provider 的 `configured=true` 和普通 workflow 的真实调用开关分开表达。
- `/guga-os-preview` 产品台新增白话状态提示：
  - 未配置 key：显示当前使用 placeholder/skipped。
  - key 已配置但开关关闭：提示普通 workflow 不会自动调用真实模型，可去技术台手动 smoke test。
  - key 已配置且开关打开：提示普通 workflow 可能消耗 API 额度。
- `/guga-os-technical` Provider Smoke Test 区域展示 provider 配置状态和普通 workflow 调用状态。
- `.env.example` 记录 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 的安全默认含义。

涉及文件：

- `app/api/v1/guga_workflow.py`
- `app/core/config.py`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `frontend/src/api.js`
- `tests/test_guga_provider_smoke_test.py`
- `.env.example`

验证结果：

- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_workflow_api.py tests/test_guga_writer_quality.py tests/test_guga_visual_publish.py` 通过。
- `cd frontend && npm run build` 通过。
- 浏览器验证 `/guga-os-preview` 和 `/guga-os-technical`：页面不白屏，能区分 provider configured 和 workflow 开关状态，页面加载不会触发真实 provider。
- 截图：
  - `.codex-run/guga-task15-provider-mode-preview.png`
  - `.codex-run/guga-task15-provider-mode-technical.png`

仍未完成：

- 普通 workflow 是否真实调用仍由本地 `.env` 开关决定，默认保持 `false`。
- Provider smoke test 和普通 workflow 真实调用都不是批量生产能力。
- 真实平台发布仍未接入。

下一步建议：

- 在用户明确允许少量额度消耗时，做一次受控真实 workflow 调用演示。

### Task Package 16: 受控真实调用演示包

目标：

```text
临时打开普通 workflow 的真实 provider 开关，只跑一次最小真实 workflow，验证写稿 provider 和生图 provider 的真实调用痕迹，并在完成后恢复安全默认。
```

结果：

- `.env` 中真实 provider 配置已确认存在，但没有在日志或文档里输出完整 key。
- 临时设置 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`，重启后端到 `127.0.0.1:8201`。
- `GET /health` 返回 200。
- `GET /api/v1/guga-workflow/providers/status` 在真实调用前确认：
  - writer configured = true。
  - image configured = true。
  - workflow_real_provider_enabled = true。
  - workflow_mode = `real_provider_allowed`。
- 通过普通 Guga workflow 跑了一次最小流程：
  - start。
  - 采用推荐选题。
  - 内容审核通过。
  - 生成本地 publish package。
- Sonnet 写稿：
  - 尝试调用 1 次。
  - model = `claude-sonnet-4-6`。
  - 结果失败：`Server disconnected without sending a response.`。
  - `response_id = null`。
  - `usage = null`。
  - 未重试，避免超过任务限制。
- GPT Image 2 / LCONAI 生图：
  - 调用 1 次。
  - provider = `gpt_image_2_lconai`。
  - model = `gpt-image-2`。
  - 成功生成 1 张小红书封面样本。
  - static url = `/static/images/guga/guga_xiaohongshu_social_high_click_20260619_153523_15c50ecf.png`。
  - usage total_tokens = `4361`。
  - 其他平台封面资产按“一次生图限制”保持 skipped。
- artifact/provider metadata 已保留 provider、model、provider_mode、response_id、usage、elapsed_ms 或 error。
- 验证完成后已把 `.env` 恢复为 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`，并重启后端。
- 当前 provider status 再次显示 `workflow_mode = manual_smoke_test_only`；普通 workflow 又回到不自动扣费状态。

涉及文件：

- `app/guga/writer_service.py`
- `app/guga/visual_service.py`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_writer_quality.py`
- `tests/test_guga_visual_publish.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`

验证结果：

- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_workflow_api.py tests/test_guga_writer_quality.py tests/test_guga_visual_publish.py` 通过，`25 passed`。
- `cd frontend && npm run build` 通过。
- 浏览器验证 `/guga-os-preview`：
  - 页面能显示真实模型 workflow 开关状态。
  - 能看到 package-ready 内容和真实图片样本。
  - 无 console error、page error、failed request 或 HTTP error。
- 浏览器验证 `/guga-os-technical`：
  - 能看到 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 时的状态截图。
  - 能查看真实 provider metadata，不显示完整 key。
  - 无 console error、page error、failed request 或 HTTP error。
- 截图：
  - `.codex-run/guga-task16-real-provider-preview.png`
  - `.codex-run/guga-task16-real-provider-technical.png`
  - `.codex-run/guga-task16-real-provider-artifact-metadata.png`

仍未完成：

- Sonnet 写稿 provider 本次真实调用未成功返回正文，需要后续排查上游断连或协议兼容问题。
- 本次只验证 1 张真实图片样本，不代表批量封面生产能力。
- 真实小红书、公众号、抖音、X/Twitter 发布仍未接入。
- 当前普通 workflow 默认仍不自动调用真实 provider，除非再次显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 并重启后端。

下一步建议：

- 旧记录中的“独立项目详情页 + 最终演示验收”已在 Task Package 19 完成；真实 workflow 主稿验证已在 Task Package 18 完成。
- 后续单独排查 Sonnet 上游断连原因，确认 base URL、协议兼容、超时和响应格式。

### Task Package 17: Sonnet 上游断连修复包

目标：

```text
专门修复 Sonnet provider 连通性，让 writer smoke test 能稳定返回一小段中文正文；不扩大普通 workflow，不批量生成文章。
```

结果：

- 只读检查 `.env`：
  - `GUGA_CLAUDE_BASE_URL` 存在。
  - `GUGA_CLAUDE_MODEL` 存在，当前为 `claude-sonnet-4-6`。
  - `GUGA_CLAUDE_API_KEY` 存在，但只记录长度和 masked key，没有输出完整 key。
  - `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`。
- 最小 HTTP 直连测试成功，目标为 `https://how88.top/v1/chat/completions`：
  - `base_url=https://how88.top` + `/v1/chat/completions` + `stream=false` + `max_tokens=64`：HTTP 200。
  - `base_url=https://how88.top/v1` + `/chat/completions` + `stream=false` + `max_tokens=64`：HTTP 200。
  - 不带 `stream` + `max_tokens=64`：HTTP 200。
  - `stream=false` + `max_tokens=512`：HTTP 200。
- 修复 `ClaudeWriterProvider`：
  - payload 显式增加 `stream=false`。
  - headers 增加 `Accept: application/json` 和 `Connection: close`。
  - `httpx.AsyncClient` 使用更明确的 timeout：connect 30s、read 300s、write 60s、pool 30s。
  - 禁用 keep-alive：`max_keepalive_connections=0`，避免中转站复用连接导致断开。
  - 保持 endpoint 规范化：`https://how88.top` 和 `https://how88.top/v1` 都会拼成 `https://how88.top/v1/chat/completions`。
  - 捕获 `RemoteProtocolError`、`ReadError`、`ConnectError`、`TimeoutException`、HTTP status error 和非 JSON 响应，返回脱敏结构化错误。
- 扩展 writer smoke test：
  - 成功时返回 `ok=true`、`mode=real`、`response_id`、`usage`、`elapsed_ms`、`output_preview`。
  - 失败时返回 `mode=failed`、`error_type`、`http_status`、`response_text_preview`、`disconnected`、`diagnostic_hint`，不泄露 key。
- 技术台 `/guga-os-technical` 最近测试区域能显示 writer smoke test 失败原因、上游断连标记、HTTP 状态和排查建议；本次验证显示 writer success。
- writer smoke test 实测成功：
  - 调用次数：1 次。
  - model = `claude-sonnet-4-6`。
  - response_id = `chatcmpl-mqkns5adcz5yi4`。
  - usage total_tokens = `1213`。
  - 输出预览为一段中文内容工作流文案。
- 没有运行 image smoke test；Task 16 已验证生图成功。

涉及文件：

- `app/providers/claude_writer.py`
- `app/guga/provider_smoke_test.py`
- `app/api/v1/guga_workflow.py`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_provider_smoke_test.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`

验证结果：

- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_writer_quality.py` 通过，`21 passed`。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py tests/test_guga_visual_publish.py` 通过，`8 passed`。
- `cd frontend && npm run build` 通过。
- 后端重启到 `http://127.0.0.1:8201`，`GET /health` 返回 200。
- 浏览器验证 `/guga-os-technical`：最新 writer smoke test 显示 `success`、模型名、耗时和 tokens；无 console error、page error、failed request 或 HTTP error。
- 截图：
  - `.codex-run/guga-task17-sonnet-smoke-test.png`
  - `.codex-run/guga-task17-sonnet-error-or-success.png`

仍未完成：

- 普通 workflow 仍默认不自动调用真实 writer；当前 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`。
- 本次只修复 writer smoke test 连通性，不代表普通 workflow 长文真实写稿已做完整验收。
- 真实平台发布仍未接入。

下一步建议：

- 普通 workflow 真实写稿最小验证已在 Task Package 18 完成；独立项目详情页和最终演示验收已在 Task Package 19 完成。

## Current API Surface

Workflow:

```text
GET  /api/v1/guga-workflow/list
POST /api/v1/guga-workflow/start
GET  /api/v1/guga-workflow/state/{thread_id}
POST /api/v1/guga-workflow/resume/{thread_id}
POST /api/v1/guga-workflow/demo/seed
GET  /api/v1/guga-workflow/demo/latest
GET  /api/v1/guga-workflow/providers/status
POST /api/v1/guga-workflow/providers/smoke-test
GET  /api/v1/guga-workflow/providers/smoke-tests
```

发布前事实闸门：

```text
POST /api/v1/guga-workflow/resume/{thread_id}
```

说明：

```text
当当前 interrupt 为 review_guga_publish_package，且请求 action=approve 时，
后端会读取 publish_package_ref 中的 pre_publish_gate。
如果 gate.status=blocked，接口返回 409，并写入 blocked_publish_attempt 审计日志。
```

Artifact:

```text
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

## Recommended Next Work

后续不再急着拆很多小任务包，改成几个长任务推进。优先做不需要用户提供密钥、不需要用户登录平台、不需要用户额外决定内容方向的部分。

优先级建议：

- 接真实搜索和跨来源一致性检查。
- 把 claim review、pre_publish_gate、artifact metadata 和 audit log 迁移到数据库。
- 用户准备好密钥和预算后，扩大真实 Claude/Sonnet 和 LCONAI/GPT Image 2 样本评估。
- 最后再考虑真实平台发布适配器。

详细规划见：

```text
docs/guga-content-os/LONG_TASK_PLAN.md
```

## Update Template For Future Tasks

复制下面模板追加：

````markdown
### Task Package N: Title

目标：

```text
...
```

结果：

- ...

涉及文件：

- ...

验证结果：

- ...

仍未完成：

- ...

下一步建议：

- ...
````


### Task Package 18: 普通 workflow 真实写稿最小验证

目标：
```text
在普通产品 workflow 中只允许 1 次真实 Sonnet 主稿调用，验证主稿 artifact metadata 能证明真实调用；不扩大平台草稿真实调用，不运行图片 smoke test，不触发真实发布；完成后恢复安全默认。
```

结果：
- 开始前安全检查 .env：GUGA_CLAUDE_*、LCONAI_*、GUGA_IMAGE_MODEL 均存在；只记录 masked key 和长度，没有输出完整 key。
- 临时设置 GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true 并启动后端到 127.0.0.1:8201。
- providers/status 在真实调用前确认 writer configured=true、workflow_real_provider_enabled=true、workflow_mode=real_provider_allowed。
- 通过普通 Guga workflow API 跑了一次最小流程：start -> 选择第一个候选选题 -> 停在 review_guga_content 内容审核节点。
- 本任务没有点击内容审核通过，因此没有进入视觉生成和发布包生成节点，也没有运行图片调用。
- Sonnet 主稿真实调用成功：调用 1 次，model=claude-sonnet-4-6，response_id=chatcmpl-mqlre2k0vi4583，elapsed_ms=33802，usage prompt_tokens=5833、completion_tokens=2852、total_tokens=8685。
- 后端日志记录 POST https://how88.top/v1/chat/completions 返回 HTTP 200。
- 主稿 artifact：artifact://e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md。
- 主稿 metadata：provider=claude_sonnet_writer，provider_configured=true，provider_mode=real，model=claude-sonnet-4-6，response_id=chatcmpl-mqlre2k0vi4583，usage.total_tokens=8685，provider_error 为空。
- 主稿正文不再包含 placeholder 或“当前还没有调用 Sonnet”文案。
- 四个平台草稿仍保持 provider_mode=placeholder，符合“只真实调用 1 次主稿”的成本边界。
- 验证完成后已把 .env 恢复为 GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false，并通过临时后端确认 workflow_mode=manual_smoke_test_only。

涉及文件：
- .env（临时打开后已恢复 false，不写入真实 key）
- static/guga_artifacts/e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md
- static/guga_artifacts/e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md.meta.json
- .codex-run/guga-task18-start-response.json
- .codex-run/guga-task18-select-topic-response.json
- .codex-run/guga-task18-state-after-writer.json
- .codex-run/guga-task18-article-metadata-summary.json
- docs/guga-content-os/README.md
- docs/guga-content-os/TASK_PACKAGE_LOG.md
- docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md
- docs/guga-content-os/INTERVIEW_PACKAGE.md
- docs/guga-content-os/INTERVIEW_QA.md
- docs/guga-content-os/LONG_TASK_PLAN.md

验证结果：
- python -m compileall -q app tests 通过。
- .\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_workflow_api.py tests/test_guga_writer_quality.py tests/test_guga_visual_publish.py 通过，29 passed；pytest cache 写入 .pytest_cache 时有权限 warning，不影响测试结果。
- npm run build 直接在当前 PowerShell 被 execution policy 拦截 npm.ps1；改用 C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe -Command "npm.cmd run build" 后通过。
- 临时后端确认恢复后 provider status：writer/image configured 仍为 true，但 workflow_real_provider_enabled=false、workflow_mode=manual_smoke_test_only。

仍未完成：
- 本任务没有运行图片调用；GPT Image 2 / LCONAI 的真实成功样本来自 Task Package 16。
- 平台草稿仍是 placeholder，不代表多平台草稿都真实调用了 Sonnet。
- 没有接真实平台发布，本地 publish package 不代表真实发布。
- 这只是 1 次普通 workflow 主稿真实调用，不代表生产级批量稳定性评估。

下一步建议：
- Task 19 已完成：独立项目详情页 + 最终演示验收。
- 后续如要扩大真实 provider 样本，应增加更严格的次数限制、成本记录和失败重试策略。

### Task Package 19: 独立项目详情页 + 最终演示验收

目标：
```text
把“AI 自媒体运营工作台”做成一个独立、可分享、适合面试官看的项目详情页，并从 /resume 项目区接入；同时补齐最终演示验收清单。
```

结果：
- 简历网站新增独立项目详情页：`/projects/ai-content-ops`。
- `/resume` 的“AI 自媒体运营工作台”项目卡新增“查看独立项目详情页”入口。
- profile 项目入口中的 Guga 项目跳转目标改为 `/projects/ai-content-ops`。
- 详情页展示：
  - 一句话说明。
  - 我解决的问题。
  - 系统流程：输入素材 -> 选题评分 -> 人工选题 -> Research Bundle -> Sonnet 主稿 -> 质量闸门 -> 人工审稿 -> 多平台适配 -> 封面方案/生图 -> 发布前事实闸门 -> 本地发布包 -> 复盘记忆。
  - 已验证真实能力：Task 18 普通 workflow 已真实调用 Sonnet 1 次生成主稿；Task 16 GPT Image 2 / LCONAI 已真实生成 1 张封面样本；当前默认开关已恢复 false。
  - 技术亮点：LangGraph interrupt/resume、artifact refs、history/diff/rollback、claim review、pre_publish_gate、provider smoke test、usage/response_id/elapsed_ms。
  - 当前边界：不真实发布，平台草稿仍有 placeholder/fallback，本地 publish package 不等于真实发布，事实闸门不是自动判断真伪，默认不自动调用真实模型。
  - 证据截图区：产品台、技术台、发布前事实闸门、provider 状态、Task 18 真实 workflow 证据和 artifact metadata。
  - 本地演示入口：产品台和技术台地址。
- 已把 Task 18 证据截图复制进简历站 Guga 资源目录。
- 新增 `FINAL_DEMO_CHECKLIST.md`，记录本地启动命令、演示地址、演示前检查、不能夸大的边界和真实演示前的额度/开关确认。
- 本任务没有修改 `.env`，没有打开真实 workflow 开关，没有调用真实模型，没有触发真实平台发布。

涉及文件：
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\GugaProjectDetailPage.tsx`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\guga-project-detail.css`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\main.tsx`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\ResumePage.tsx`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\CandidateSystemPage.tsx`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\resume-page.css`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\vite.web.config.ts`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\assets\static\media\guga\guga-task18-real-workflow-preview.png`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\assets\static\media\guga\guga-task18-real-workflow-technical.png`
- `D:\自动化工具\_website_publish\candidate-profile-website-01\src\renderer\src\assets\static\media\guga\guga-task18-real-workflow-metadata.png`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/DEMO_SCRIPT.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证结果：
- `npm.cmd run typecheck` 通过。
- `npm.cmd run build:web` 通过；仅保留 Vite CJS Node API deprecated 和 chunk size warning。
- 浏览器验证待本地 dev server 完成后记录截图。

仍未完成：
- 本任务不部署公网。
- 不接真实平台发布。
- 不扩大真实 Sonnet 或图片模型调用。
- 不把平台草稿 placeholder/fallback 说成真实多平台模型输出。

下一步建议：
- 如果浏览器验收通过，后续只做最终项目总结、记忆更新；是否部署公网由用户决定。

### Task Package 20: 一键真实长文生成闭环修复包

目标：
```text
让产品台用户不必理解选题中断、真实 provider 开关和 placeholder 边界；输入素材后点击“生成真实长文”，二次确认额度，即可在右侧主稿区直接看到 Sonnet 真实生成的长文。
```

结果：
- 新增后端接口 `POST /api/v1/guga-workflow/start-real-article`。
- 请求必须包含 `confirm_cost=true`；缺少确认时返回 400，避免误触发真实扣费。
- 新接口不依赖全局 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`，而是本次请求级别只允许 writer 真实调用 1 次。
- 新接口自动完成：生成候选选题 -> 选择最高分选题 -> 生成 research bundle -> 调用 Sonnet 主稿 -> 写入 article artifact -> 返回 `article_ref`、`article_preview` 和 `writer_metadata`。
- 如果 writer 产物 metadata 不是 `provider_mode=real`，或正文仍是 placeholder，会返回 502，不把 placeholder 冒充真实长文。
- 产品台 `/guga-os-preview` 新增“生成真实长文”按钮，按钮旁提示“会消耗 1 次 Sonnet 调用；不会发布到平台，也不会调用图片模型”。
- 前端点击按钮后弹出确认；成功后自动切到“主稿”tab，加载 article artifact，并展示 model、response_id、tokens、elapsed_ms。
- 该入口不调用图片模型，不触发真实平台发布，也不自动完成发布包审核。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_real_article_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证结果：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_real_article_api.py -q` 通过，3 passed。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_workflow_api.py tests/test_guga_writer_quality.py tests/test_guga_visual_publish.py tests/test_guga_real_article_api.py` 通过，32 passed。
- `cd frontend; npm.cmd run build` 通过。
- 浏览器真实 Sonnet 验证通过：产品台点击“生成真实长文”并确认后，右侧主稿区显示真实长文，页面显示 `Sonnet 真实长文`，无 console error、无 page error、无 failed request。
- 本次真实调用：调用 1 次，model=claude-sonnet-4-6，response_id=chatcmpl-mqlwwr651karsv，elapsed_ms=59309，usage prompt_tokens=6611、completion_tokens=868、total_tokens=7479。
- 主稿 artifact：`artifact://26913d23-fc58-435b-a018-886bf1c03566/012_sonnet_final_article.md`。
- 主稿 metadata：provider=claude_sonnet_writer，provider_configured=true，provider_mode=real，model=claude-sonnet-4-6，response_id=chatcmpl-mqlwwr651karsv，usage.total_tokens=7479，provider_error 为空。
- state metadata 确认 `image_provider_called=false`、`publish_package_built=false`。
- 截图：`.codex-run/guga-task20-real-article-preview.png` 和 `.codex-run/guga-task20-real-article-metadata.png`。

仍未完成：
- Task 20 不调用图片模型；GPT Image 2 / LCONAI 的真实样本仍来自 Task 16。
- 平台草稿仍可能是 placeholder/fallback；本任务只保证主稿一键真实生成。
- 真实平台发布仍未接入，本地 workflow 和本地 publish package 不代表真实发布。
- 默认 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 仍是安全默认，普通 workflow 不自动扣费。

下一步建议：
- 如果浏览器真实长文验收通过，项目进入最终总结，不再继续加功能。

### Task Package 21: 真实三平台内容包 + 真实生图 + 发布就绪包验证

目标：
```text
让产品台新增“生成真实内容包”入口，在用户确认额度后生成真实 Sonnet 主稿、真实小红书长文、真实公众号长文、真实 X/Twitter thread，并真实调用 GPT Image 2 / LCONAI 生成 1 张封面，最后产出本地可复制发布就绪包。
```

结果：
- 新增后端接口 `POST /api/v1/guga-workflow/start-real-content-package`。
- 请求必须包含 `confirm_cost=true`；未确认时返回 400，避免误触发真实费用。
- 默认 targets 为 `xiaohongshu / wechat / x-twitter`；前端产品台固定使用这三平台。
- 本次真实验证生成 thread：`guga_local-dev_real_package_d05a2af71531`。
- Sonnet 真实调用 4 次：
  - 主稿：`response_id=chatcmpl-mqlzcgx9tytblt`，`total_tokens=10057`，`elapsed_ms=42886`。
  - 小红书：`response_id=chatcmpl-mqlzddmgd2gfru`，`total_tokens=5030`，`elapsed_ms=23673`。
  - 公众号：`response_id=chatcmpl-mqlzdw0b8wfoee`，`total_tokens=6874`，`elapsed_ms=19966`。
  - X/Twitter：`response_id=chatcmpl-mqlzebajw02wfg`，`total_tokens=4255`，`elapsed_ms=17846`。
- GPT Image 2 / LCONAI 真实调用 1 次，生成封面：`static/images/guga/guga_xiaohongshu_social_high_click_20260620_143427_9080de5f.png`，`total_tokens=4366`，`elapsed_ms=54491`。
- 发布包 artifact：`artifact://1603a3b0-90a7-4945-8c86-8dca6c642409/001_publish_package_manifest.json`。
- 发布包标记：`publish_mode=manual_copy_ready`、`safety_boundary=not_published`、`manual_copy_ready=true`。
- 本任务不需要登录小红书、公众号或 X/Twitter 账号，没有接真实发布，也没有向任何平台发送发布请求。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `app/guga/writer_service.py`
- `app/guga/visual_service.py`
- `app/guga/publish_package.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_real_content_package_api.py`
- `tests/test_guga_writer_quality.py`
- `tests/test_guga_visual_publish.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`

验证结果：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py tests/test_guga_workflow_api.py tests/test_guga_writer_quality.py tests/test_guga_visual_publish.py tests/test_guga_real_article_api.py tests/test_guga_real_content_package_api.py` 通过，36 passed。
- `cd frontend; npm.cmd run build` 通过。
- 浏览器打开 `/guga-os-preview`，可看到真实线程、真实模型/真实图片状态、三平台 tab、封面 tab 和发布包 tab。
- 证据文件：
  - `.codex-run/guga-task21-real-package-response.json`
  - `.codex-run/guga-task21-real-package-summary.json`
  - `.codex-run/guga-task21-real-package-metadata.png`
  - `.codex-run/guga-task21-real-package-main.png`
  - `.codex-run/guga-task21-real-package-platforms.png`
  - `.codex-run/guga-task21-real-package-cover.png`
  - `.codex-run/guga-task21-real-package-publish-ready.png`

仍未完成：
- 真实平台发布仍未接入，本地 publish-ready package 不等于已发布。
- 当前 API 允许直接调用时传 targets 子集或 `generate_cover=false`；Task Package 22 后产品台入口固定三平台正文和四平台封面。
- 真实事实验证仍需要人工确认 claim；本次 pre-publish gate 为 review，因为有 2 条来自用户输入的 claim 待确认。

下一步建议：
- 如果项目进入收束阶段，下一步做最终总结、演示脚本校准和材料归档。
- 如果以后坚持真实发布，应单独做“发布适配器和平台账号授权任务包”，并要求账号/API/Cookie、二次确认、幂等和失败回滚规则。

### Task Package 22: 纯提示词多平台封面 Prompt 升级 + 真实样张迭代

目标：
```text
保留“纯提示词生图”规则，不做本地文字贴图；把封面 prompt 从泛化模板升级为按平台、比例、风格和文本包组织的可审稿提示词，并真实生成四个平台样张。
```

结果：
- `GugaVisualPlanner` 新增结构化 `text_pack` 和分段 prompt：Use case、Asset type、Exact text、Cover style template、Text requirements、Scene、Subject、Composition、Style、Lighting、Color、Constraints、Avoid。
- 移除了封面标题只截断 12 字的策略；现在保留 source title，由 prompt 模板推断短标题，例如 `AI自媒体 / 不是写稿`。
- 四个平台比例已区分：
  - 小红书：`3:4`，`1024x1536`。
  - 公众号：`2.35:1`，`1792x768`。
  - 抖音图文：`9:16`，`1024x1792`。
  - X/Twitter：`16:9`，`1536x864`。
- `start-real-content-package` 现在在用户确认后请求四平台封面图，而不是只生成 1 张小红书封面。
- 产品台封面卡新增“原生渲染文本”展示；技术台 visual_plan artifact 也显示 `text_pack`。
- 真实样张迭代：
  - 第一轮：小红书、抖音、X/Twitter 成功；公众号上游断连；由于 PowerShell here-string 编码问题，部分测试输入显示为 `???`。
  - 第二轮：使用 Unicode escape 修复输入；公众号、抖音、X/Twitter 成功；小红书上游断连。
  - 补图：小红书单独补跑成功。
- 最终可用样张路径：
  - `static/images/guga/guga_xiaohongshu_social_high_click_20260621_133233_15262888.png`
  - `static/images/guga/guga_wechat_premium_infographic_20260621_132730_be774d83.png`
  - `static/images/guga/guga_douyin_social_high_click_20260621_132822_178cf343.png`
  - `static/images/guga/guga_x-twitter_social_high_click_20260621_132922_6f4ee873.png`

涉及文件：
- `app/guga/visual_planner.py`
- `app/guga/visual_service.py`
- `app/api/v1/guga_workflow.py`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_cover_prompt_templates.py`
- `tests/test_guga_visual_publish.py`
- `tests/test_guga_real_content_package_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证结果：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_cover_prompt_templates.py tests/test_guga_visual_publish.py tests/test_guga_real_content_package_api.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_provider_smoke_test.py tests/test_guga_writer_quality.py` 通过，38 passed。
- `cd frontend; npm.cmd run build` 通过。
- 真实图片调用：第一轮 3 张成功 + 1 次断连；第二轮 3 张成功 + 1 次断连；小红书补图 1 张成功。最终交付使用 4 张成功样张。

仍未完成：
- 真实平台发布仍未接入，本地 publish package 仍只是 manual copy ready。
- 生图文字准确率仍需要人工目检；系统不能承诺模型永远精确渲染中文。
- 公众号/小红书生图接口偶发 `Server disconnected without sending a response.`，当前会记录错误并继续其它平台，不做无限重试。

下一步建议：
- 项目进入最终总结，不继续加功能；只整理演示稿、截图、样张和简历网站展示边界。

### Task Package 23: Prompt 驱动的 Agent 沟通闭环

目标：
```text
用提示词约束和当前 artifact 上下文，补上生成前 Agent 理解总结，以及生成后文章/平台稿/封面反馈修订入口。
```

结果：
- 新增后端接口 `POST /api/v1/guga-workflow/agent/brief`。
  - 默认用规则化 prompt contract 生成 brief，不写主稿、不生图、不生成 publish package。
  - 返回核心观点、目标读者、推荐角度、平台策略、封面方向、事实风险和用户问题。
  - brief artifact 会写入 `agent_brief_generated` 审计记录。
- 新增后端接口 `POST /api/v1/guga-workflow/artifact/revise`。
  - 要求 `confirm_cost=true` 才会调用 Sonnet 修订当前 `.md/.txt/.json` artifact。
  - 调用失败不会覆盖原 artifact。
  - 成功后通过现有 `_update_artifact_content` 写入 `.history`、版本标签和 `artifact_revised` 审计记录。
- 新增后端接口 `POST /api/v1/guga-workflow/cover/revise`。
  - 基于 `visual_plan` 的 prompt、`text_pack`、平台规则和用户反馈修订指定平台封面 prompt。
  - 默认 `regenerate_image=false`，不调用图片模型。
  - 如 `regenerate_image=true`，必须 `confirm_cost=true`，且只重生当前平台 1 张图，并写入 `cover_image_regenerated` 审计记录。
- 产品台 `/guga-os-preview`：
  - 输入区新增生成前分析入口；Task Package 25 后当前按钮名为「分析素材和写作方向」。
  - brief 返回后在中间 Agent 对话区展示核心观点、平台策略、封面方向、事实风险。
  - brief 后可点击「按这个方向生成内容包」。
  - 右侧结果区新增「反馈给 Agent」，可对当前 tab 的文章/平台稿/封面给反馈。
- 技术台 `/guga-os-technical`：
  - visual_plan view 展示封面反馈、revision_history 和 regenerated assets。
  - audit timeline 识别 `agent_brief_generated`、`artifact_revised`、`cover_prompt_revised`、`cover_image_regenerated`。

涉及文件：
- `app/guga/agent_feedback_service.py`
- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_agent_feedback.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证结果：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_agent_feedback.py tests/test_guga_artifact_api.py tests/test_guga_real_content_package_api.py tests/test_guga_visual_publish.py tests/test_guga_provider_smoke_test.py tests/test_guga_writer_quality.py` 通过，64 passed。
- `cd frontend; npm.cmd run build` 通过。

边界：
- 本任务没有真实发布，也不需要登录平台账号。
- 文本反馈修订会在用户确认后调用 Sonnet；封面 prompt 修订默认不调用图片模型。
- 图片反馈当前基于 prompt/metadata 和用户反馈，不等于视觉模型读取了旧图片像素。
- 不把用户反馈修订说成事实已验证；事实 claim 仍需要人工确认。

下一步建议：
- Task Package 24 已先完成产品化结果区打磨；后续如果继续增强，再做最终人工确认批处理和发布前交付包打磨。
- 如果收束项目，进入最终总结、截图归档和演示材料校准。

### Task Package 24: 产品化结果区和反馈闭环重构

目标：
```text
让 /guga-os-preview 更像可自用的内容工作台：右侧先回答“生成了什么”，再展示质量、事实风险和发布前确认。
```

结果：
- 产品台右侧结果区新增平台成品卡片表达：
  - 主稿：正式长文成品预览。
  - 小红书：笔记分段和标签感。
  - 公众号：文章标题、摘要和正文结构。
  - 抖音图文：图文页要点，不做短视频脚本。
  - X/Twitter：thread 分条展示。
- 右侧 tab 压缩为更小的按钮，减少首屏占用。
- 成品预览被前置；质量报告、事实风险和发布前确认下移到成品之后。
- 结果区工具栏改成白话状态，例如“平台成品 · 主稿”或“本地发布就绪包 · 未真实发布”。
- 产品台继续隐藏 raw JSON、artifact refs、history、diff、rollback、audit 等技术细节；这些仍通过 `/guga-os-technical` 查看。
- 反馈区文案从“反馈给 Agent”改为“当前结果反馈 / 修改当前结果”，更贴近产品操作。
- 顺手修复了产品台质量卡片中的可见乱码文案。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`

验证结果：
- `cd frontend; npm.cmd run build` 通过。
- 浏览器打开 `http://127.0.0.1:3000/guga-os-preview`，点击「载入演示案例」后页面正常渲染。
- 无 Vite error overlay、无 console error、无 failed request。
- 截图：`.codex-run/guga-task24-productized-preview-demo-v2.png`。

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。
- 技术审稿能力仍然保留在 `/guga-os-technical`。

### Task Package 25: 创作方案步骤产品化

目标：
```text
把“让 Agent 先理解”改成更清楚的“分析素材和写作方向”，让用户先看到创作方案，再决定是否按这个方向生成真实内容包。
```

结果：
- 产品台按钮文案改为「分析素材和写作方向」。
- loading 文案改为「正在分析素材...」。
- 按钮说明改为「先确认写作角度，不生成正文，不发布平台。」。
- Agent brief 不再只是普通聊天气泡，而是在中间 Agent 区展示为「创作方案」卡片。
- 创作方案卡片包含：
  - 核心观点。
  - 推荐写作角度。
  - 主稿结构建议。
  - 平台分发建议。
  - 封面方向。
  - 需要人工确认的事实风险。
  - Agent 想确认的问题。
- 卡片底部新增「按这个方向生成内容包」按钮，复用现有真实内容包生成流程。
- 点击分析只更新 Agent 对话区和创作方案卡片，不进入正文生成、不调用图片模型、不生成发布包。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`

验证结果：
- `cd frontend; npm.cmd run build` 通过。
- 浏览器通过 Playwright + Chrome 验证产品台可展示创作方案卡片，并可从卡片进入生成流程入口。
- 截图：
  - `.codex-run/guga-task25-brief-card.png`
  - `.codex-run/guga-task25-generate-from-brief.png`

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。
- 创作方案只是写作方向建议，不等于事实已验证。

### Task Package 29: 项目状态总览与最终验收

目标：
```text
不继续新增大功能，对第一版产品闭环做最终验收、文档定稿、乱码和误导文案清理、截图留档。
```

结果：
- 第一版产品闭环确认覆盖：输入素材 -> 分析素材和写作方向 -> 创作方案卡片 -> 生成真实内容包 -> 多平台成品预览 -> 文案/封面反馈修改 -> 本地发布包 -> 技术台深度审稿。
- 产品台 `/guga-os-preview` 继续保留三栏结构：
  - 左侧任务进度。
  - 中间 Agent 对话、输入素材和操作按钮。
  - 右侧生成结果预览。
- 技术台 `/guga-os-technical` 继续保留：
  - artifact 查看和编辑。
  - history / diff / rollback。
  - audit timeline。
  - claim review。
  - pre_publish_gate。
  - provider status / smoke test。
- `FINAL_DEMO_CHECKLIST.md` 已重写为干净中文版，明确本地启动、演示地址、验收项、推荐演示顺序和不能夸大的边界。
- 文档统一强调：
  - 本地 publish package 不等于真实发布。
  - 真实平台发布未接入。
  - 事实确认仍需人工判断。
  - provider key 不写入文档。
  - 默认普通 workflow 不自动扣费。

涉及文件：
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

边界：
- Task Package 29 默认使用演示案例和浏览器验证，不为了验收重复触发真实 Sonnet 或生图调用。
- 不登录平台账号。
- 不真实发布。
- 不读取或输出完整 `.env` key。

### Task Package 30: V1 稳定运行与自用交付包

目标：
```text
不继续扩展真实发布能力，把第一版产品闭环补齐成本地自用更顺手的状态：可一键启动/检查本地服务，并把发布包页整理成可人工复制的交付面板。
```

结果：
- 新增 `scripts/guga_start_local.ps1`：
  - 默认启动后端 `127.0.0.1:8201`。
  - 默认启动前端 `127.0.0.1:3000`。
  - 如果端口已经有监听进程，会保留现有进程，不主动误杀。
  - 启动后调用本地健康检查脚本。
- 新增 `scripts/guga_local_check.ps1`：
  - 检查 `/health`。
  - 检查 `/guga-os-preview`。
  - 检查 `/guga-os-technical`。
  - 任一服务不可达时返回非 0 exit code。
- 产品台 `/guga-os-preview` 的「发布包」tab 改成“本地发布就绪包”交付面板：
  - 顶部明确写明“人工复制使用，不自动发布”。
  - 按平台展示标题、摘要、正文、标签、Thread、封面路径等可复制字段。
  - 每个字段提供小型「复制」按钮。
  - 封面有真实 `static_url` 时显示缩略图。
  - 保留本地发布边界和事实审核摘要。
- `FINAL_DEMO_CHECKLIST.md` 重写为干净中文，并补充本地启动/健康检查脚本。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`
- `scripts/guga_local_check.ps1`
- `scripts/guga_start_local.ps1`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有登录任何平台账号。
- 本任务没有接真实发布；发布包仍是 `manual_copy_ready / not_published`。
- 复制按钮只是把本地发布包内容复制到剪贴板，不代表已经发布。


### Task Package 31: 本地任务历史与快速恢复

目标：
```text
让产品台可以直接看到最近任务，并一键恢复已有 workflow，不再要求用户记住 thread_id。
```

结果：
- 后端 `/api/v1/guga-workflow/list` 增加产品侧展示字段：
  - `title`：任务标题。
  - `summary`：任务摘要。
  - `created_at / updated_at`：任务时间。
  - `content_counts`：候选选题、平台版本、封面资产数量。
  - `has_publish_package`：是否已有本地发布包。
- 产品台 `/guga-os-preview` 左侧新增“最近任务”：
  - 默认展示最近 4 条 workflow。
  - 卡片展示状态、标题、摘要、内容数量和发布包状态。
  - 点击卡片会调用 `/state/{thread_id}` 恢复任务。
- 恢复任务前会清理当前前端缓存 refs，避免旧 artifact 内容残留。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_workflow_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有真实发布。
- 最近任务只恢复已有 workflow state 和 artifact refs。

### Task Package 32: 前端构建卫生与 Tailwind CDN 警告清理

目标：
```text
移除浏览器里的 Tailwind CDN 生产环境 warning，把前端改为本地 Tailwind/PostCSS 构建。
```

结果：
- 移除 `frontend/index.html` 中的 `cdn.tailwindcss.com` 脚本。
- `frontend/index.html` 的页面 title 统一为 `AI 自媒体运营工作台`。
- 新增 `frontend/tailwind.config.cjs`：
  - 扫描 `index.html` 和 `src/**/*.{vue,js,ts,jsx,tsx}`。
  - 启用 `@tailwindcss/forms`。
  - 启用 `@tailwindcss/container-queries`。
- 新增 `frontend/postcss.config.cjs`：
  - 使用 `tailwindcss`。
  - 使用 `autoprefixer`。
- `frontend/src/style.css` 增加：
  - `@tailwind base`
  - `@tailwind components`
  - `@tailwind utilities`
- `frontend/package.json` 和 `frontend/package-lock.json` 增加本地构建依赖。

涉及文件：
- `frontend/index.html`
- `frontend/src/style.css`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/tailwind.config.cjs`
- `frontend/postcss.config.cjs`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `npm.cmd run build` 通过。
- `rg "cdn\\.tailwindcss|tailwindcss\\.com" frontend -S` 未找到 Tailwind CDN 引用。
- 本地健康检查通过：后端 `8201`、产品台 `3000`、技术台均可访问。

边界：
- 本任务没有新增产品流程。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。

### Task Package 33: 产品台视觉与信息密度二次收口

目标：
```text
不继续扩功能，只把产品台首屏的三栏比例、信息密度和最近任务可读性收住，让右侧生成结果预览更像主要工作区。
```

结果：
- `/guga-os-preview` 三栏结构保留，但列宽重新分配：左侧更窄，右侧结果预览更宽，中间 Agent 区保持可操作。
- 顶部栏、面板内边距、左侧任务进度、最近任务卡片和右侧平台 tab 都做了压缩，减少首屏拥挤感。
- 中间素材输入框和按钮行更紧凑，按钮尽量保持同一行，避免挤占输出预览。
- 最近任务标题增加产品化兜底逻辑，不再直接展示 UUID、`guga_*`、`demo_content_ops_*` 等机器 ID。
- 截图已保存：`C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task33-preview-density-final.png`。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `npm.cmd run build` 通过。
- `python -m compileall -q app tests` 通过。
- `.\scripts\guga_local_check.ps1` 通过：后端 `8201`、产品台、技术台均可访问。
- 浏览器验证产品台无 console error、无 page error、无 failed request。

边界：
- 本任务没有新增产品流程。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。

### Task Package 34: 模型搜索能力边界确认与产品提示收口

目标：
```text
不做自研搜索系统，只把“provider 已配置 / 模型可能有知识能力”和“系统拿到可审计来源”这两件事分开展示，避免把模型回答误说成已完成事实查证。
```

结果：
- `/api/v1/guga-workflow/providers/status` 新增 `search_capability`：
  - `provider_model_may_have_knowledge`
  - `provider_declared_web_search`
  - `auditable_search_enabled`
  - `citation_metadata_available`
  - `can_treat_model_answer_as_verified`
  - `auditable_source_policy`
  - `product_message`
  - `technical_note`
- `summary` 同步返回 `auditable_search_enabled` 和 `citation_metadata_available`，便于前端或面试材料读取。
- 产品台 `/guga-os-preview` 左侧 provider 状态下新增“事实来源仍需人工确认”提示。
- 技术台 `/guga-os-technical` 的 Provider smoke test 区新增 `Auditable search / citations` 状态，当前明确显示未启用。
- 测试覆盖 provider 已配置时仍不能默认认为有可审计搜索/引用能力，并确认不泄露 API key。

涉及文件：
- `app/guga/provider_smoke_test.py`
- `app/api/v1/guga_workflow.py`
- `frontend/src/ContentOpsStudio.vue`
- `frontend/src/GugaOsPreview.vue`
- `tests/test_guga_provider_smoke_test.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_provider_smoke_test.py` 通过。
- `npm.cmd run build` 通过。
- 浏览器验证产品台和技术台无 console error、无 page error、无 failed request。

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有新增真实搜索或网页检索。
- 本任务没有接真实平台发布。
- 当前仍不能把模型回答说成“事实已自动查证”，只有来源链接、抓取片段、用户粘贴资料或 provider 返回的 citation/source metadata 才算可审计来源。

### Task Package 35: 本地项目库与任务管理产品化

目标：
```text
把产品台左侧的“最近任务”升级为长期自用的本地任务库，支持搜索、筛选和基础任务管理，但不触发任何真实生成或真实发布。
```

结果：
- `/guga-os-preview` 左侧新增“本地任务库”体验：
  - 搜索标题、摘要和状态。
  - 筛选全部、进行中、发布包、已归档。
  - 打开已有任务并恢复右侧结果预览。
  - 对任务执行改名、复制、归档/取消归档、软删除。
- 后端列表项新增：
  - `is_archived`
  - `is_deleted`
  - `project_status`
  - `source_thread_id`
- 新增本地任务操作接口：
  - `PUT /api/v1/guga-workflow/task/{thread_id}/metadata`
  - `POST /api/v1/guga-workflow/task/{thread_id}/duplicate`
  - `DELETE /api/v1/guga-workflow/task/{thread_id}`
- 自定义任务名会优先于模型生成的选题标题，方便用户用自己的项目名称管理内容任务。
- 任务操作会在 workflow metadata 中写入轻量 `task_library_events`，便于后续技术台或数据库化任务空间继续接入。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_workflow_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py` 通过。
- `cd frontend && npm.cmd run build` 通过。

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。
- 复制任务只复制 workflow state 并复用 artifact refs，不等于重新生成内容或复制真实平台发布结果。
- 软删除只从默认任务库隐藏，不物理删除本地 artifact。

### Task Package 36: 本地任务库持久化与重启恢复

目标：
```text
让本地任务库不再只依赖后端进程内存。后端重启后，产品台仍能列出已有任务，并能打开恢复对应 workflow state。
```

结果：
- 新增本地任务库索引文件：`static/guga_artifacts/.task_library/workflows.json`。
- 后端在关键 workflow 路径写入 state 快照：
  - 普通 start。
  - demo seed。
  - 一键真实长文。
  - 一键真实内容包。
  - 发布包重建。
  - 任务改名、复制、归档、软删除。
- `/api/v1/guga-workflow/list` 现在会合并内存线程索引和本地持久化索引。
- `/api/v1/guga-workflow/state/{thread_id}` 在 LangGraph 进程内 state 为空时，会尝试从本地索引恢复。
- 空 state 不会覆盖已有有效快照，避免重启恢复时把 task_id、status 和 artifact refs 清空。
- demo/latest 也会先读取持久化索引，后端重启后仍能找回最近演示任务。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `tests/test_guga_workflow_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py` 通过。
- 已验证本地任务库索引 JSON 可被 Python `json.tool` 正常解析。
- Guga 相关 pytest 16 个文件共 104 个用例通过。
- `cd frontend && npm.cmd run build` 通过。
- `.\scripts\guga_local_check.ps1` 通过，后端、产品台、技术台均返回 200。
- 已重启后端并验证 `/list` 和 `/state/{thread_id}` 可从本地索引恢复任务和 artifact refs。
- 浏览器验证产品台和技术台无 console error、无 page error、无 failed request。

边界：
- 这是本地 JSON 持久化，不是生产数据库。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。

### Task Package 37: 本地任务库健康检查与备份导出

目标：
```text
让本地任务库的文件态持久化更可观测、可备份。用户能看到索引是否正常，并能手动导出一份本地备份。
```

结果：
- 新增任务库健康状态接口：
  - `GET /api/v1/guga-workflow/task-library/status`
- 新增任务库备份接口：
  - `POST /api/v1/guga-workflow/task-library/backup`
- 健康状态返回：
  - `status`
  - `index_path`
  - `index_exists`
  - `index_size_bytes`
  - `total_threads`
  - `active_threads`
  - `archived_threads`
  - `deleted_threads`
  - `current_user_threads`
  - `latest_demo_thread_id`
  - `updated_at`
  - `checked_at`
- 备份文件写入：`static/guga_artifacts/.task_library/backups/workflows_YYYYMMDD_HHMMSS.json`。
- 产品台本地任务库区域新增健康状态提示和“备份”按钮。
- 备份成功后页面显示本地备份相对路径。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_workflow_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py` 通过。
- Guga 相关 pytest 16 个文件共 106 个用例通过。
- `cd frontend && npm.cmd run build` 通过。
- `.\scripts\guga_local_check.ps1` 通过，后端、产品台、技术台均返回 200。
- 新增 API 验证通过：`task-library/status` 返回 `ok`，`task-library/backup` 创建 `.task_library/backups/workflows_*.json`。
- 浏览器验证通过：产品台显示索引状态和备份按钮，备份后显示本地备份路径，无 console error、page error、failed request。

边界：
- 备份只复制本地任务库 JSON，不复制所有 artifact 文件。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。
- 这仍不是生产数据库或云端同步。

### Task Package 38: 完整本地项目导出包

目标：
```text
让用户可以把某一条本地任务导出成可归档、可迁移的 ZIP 包，包含 workflow state 和它引用到的本地 artifact 文件。
```

结果：
- 新增任务导出接口：
  - `POST /api/v1/guga-workflow/task/{thread_id}/export`
- 导出包写入：`static/guga_artifacts/.exports/{thread_id}_YYYYMMDD_HHMMSS.zip`。
- ZIP 包包含：
  - `workflow_state.json`
  - `export_manifest.json`
  - `README.md`
  - `artifacts/` 下的引用 artifact 文件
  - artifact 旁边的 `.meta.json`
  - `static/` 下可安全解析到的本地图片文件
- 对无法安全打包的外部临时路径、缺失图片或越界路径，写入 `skipped_files`，不放宽安全边界。
- 产品台每条任务卡片新增“导出”按钮，导出成功后在任务库状态区域显示 ZIP 相对路径和包含文件数量。

涉及文件：
- `app/api/v1/guga_workflow.py`
- `frontend/src/api.js`
- `frontend/src/ContentOpsStudio.vue`
- `tests/test_guga_workflow_api.py`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py` 通过。
- `cd frontend && npm.cmd run build` 通过。
- Guga 相关 pytest 16 个文件共 107 个用例通过。
- `.\scripts\guga_local_check.ps1` 通过，后端、产品台、技术台均返回 200。
- 新增 API 验证通过：真实任务缺失 artifact 时会生成 ZIP 并记录 `skipped_files`；演示任务完整导出 ZIP 包含 `workflow_state.json`、`export_manifest.json`、`README.md` 和 18 个 artifact/meta 文件。
- 浏览器验证通过：产品台任务卡片显示“导出”按钮，导出后显示 `.exports/...zip` 路径和包含文件数量，无 console error、page error、failed request。

边界：
- 导出包不是发布包，不代表真实发布。
- 导出包不包含 `.env` 或 API key。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。

### Task Package 39: 产品台低频入口收纳

目标：
```text
减少产品台左侧任务库的按钮噪音，把导出、备份这类低频维护能力从日常创作界面隐藏，让主流程更聚焦。
```

结果：
- 产品台本地任务库头部只保留“刷新”。
- “备份”按钮从产品台隐藏。
- 任务卡片默认只展示：
  - 打开任务
  - 改名
  - 更多
- “复制 / 归档 / 删除”收进“更多”展开区。
- “导出”按钮从产品台任务卡片隐藏。
- 后端导出/备份 API 保留，后续可放到技术台或维护页。
- 本地任务库健康状态仍显示，但不再展示导出/备份成功消息。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py` 通过，`12 passed`。
- `cd frontend && npm.cmd run build` 通过。
- `.\scripts\guga_local_check.ps1` 通过，后端、产品台、技术台均返回 `200`。
- 浏览器验证通过：产品台标题仍为“AI 自媒体运营工作台”；任务库头部只显示“刷新”，不再显示“备份”；任务卡默认只显示“改名 / 更多”，不再显示“导出”；展开“更多”后显示“复制 / 归档 / 删除”；无 console error、page error、failed request。
- 浏览器截图：`C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task39-task-library-simplified.png`。

边界：
- 本任务没有删除后端导出/备份能力，只是从产品台隐藏低频入口。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。

### Task Package 40: 产品台信息架构收口

目标：
```text
让 /guga-os-preview 默认更像日常创作工作台，而不是技术状态面板；技术诊断信息保留，但默认收起。
```

结果：
- 左侧默认只展示“任务进度”和“本地任务库”两块核心信息。
- Provider 详情、写稿/生图状态卡、事实来源边界和生成计数不再默认铺开。
- 新增“系统状态”轻量摘要条，用白话说明当前是否会自动扣费。
- 点击“查看”后可展开完整系统状态，仍能看到真实模型调用状态、Provider 摘要、事实来源边界和候选/平台/发布包计数。
- 技术台能力不变；artifact、audit、history、diff、rollback、claim review、pre_publish_gate、provider smoke test 仍属于 `/guga-os-technical`。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_workflow_api.py` 通过，`12 passed`。
- `cd frontend && npm.cmd run build` 通过。
- `.\scripts\guga_local_check.ps1` 通过，后端、产品台、技术台均返回 `200`。
- 浏览器验证通过：产品台标题仍为“AI 自媒体运营工作台”；左侧默认显示“系统状态”摘要，不默认展示 Provider 详情和状态卡；点击“查看”后可展开写稿/生图 Provider、事实来源边界和生成计数；无 console error、page error、failed request。
- 浏览器截图：
  - `C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task40-product-ia-default.png`
  - `C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task40-product-ia-expanded.png`

边界：
- 本任务只调整产品台信息层级，不新增后端能力。
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。

### Task Package 41: 修改链路稳定性验收

目标：
```text
验收产品台右侧反馈框里的“修改当前文案 / 修改封面图片”两条自用路径，确认按钮状态、确认边界、失败保护和测试覆盖。
```

结果：
- 主稿 tab 下，反馈框显示“修改主稿”；未输入反馈时修改按钮禁用，输入反馈后“修改当前文案”可用。
- 主稿 tab 且已有封面方案时，输入反馈后“修改封面图片”也可用；它只重生用户选择的平台封面，不改当前文案。
- 封面 tab 下，反馈框显示“修改小红书封面方案”；“修改当前文案”禁用，“修改封面图片”可用。
- 后端已有测试覆盖：
  - 文案修改必须 `confirm_cost=true`。
  - 文案修改失败不覆盖原 artifact。
  - 错误不泄露 API key。
  - 封面重生图必须 `confirm_cost=true`。
  - 封面重生图只记录单个平台 1 张生成资产。

涉及文件：
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_agent_feedback.py tests/test_guga_workflow_api.py` 通过，`20 passed`。
- `cd frontend && npm.cmd run build` 通过。
- 浏览器验证通过：产品台载入演示案例后，主稿 tab 和封面 tab 的反馈框状态符合预期；无 console error、page error、failed request。
- 浏览器截图：
  - `C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task41-feedback-copy.png`
  - `C:\Users\ftgjh\Documents\懂王ai\.codex-run\guga-task41-feedback-cover-precise.png`

边界：
- 本任务没有实际点击确认框触发 Sonnet 文案修改。
- 本任务没有实际点击确认框触发 GPT Image 2 / LCONAI 生图。
- 本任务没有接真实平台发布。

### Task Package 42: 修改前后对比与回退体验

目标：
```text
把技术台已有的 artifact history / diff / rollback 能力下沉一层到产品台，让用户在修改文案后能看改前改后，并能确认回退。
```

结果：
- 产品台右侧“当前结果反馈”面板新增“修改记录”区域。
- 主稿和平台文案 tab 会根据当前 artifact ref 自动读取最近历史版本。
- 点击历史版本后，产品台显示当前内容和该历史版本的轻量差异预览。
- “回退到这版”需要二次确认，回退后会刷新当前内容，并继续写入 artifact history/audit。
- 产品台只展示白话操作和差异片段，不展开 raw JSON；完整历史、任意版本 diff、审计时间线仍保留在技术台。

涉及文件：
- `frontend/src/ContentOpsStudio.vue`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_artifact_api.py tests/test_guga_agent_feedback.py tests/test_guga_workflow_api.py` 通过，`44 passed`。
- `cd frontend && npm.cmd run build` 通过。
- `.\scripts\guga_local_check.ps1` 通过，后端、产品台、技术台均返回 `200`。

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有接真实平台发布。
- 浏览器验收不主动点击回退确认，避免无必要修改本地 artifact。

### Task Package 43: 最终稳定演示案例与文档乱码修复

目标：
```text
把最终演示入口和验收清单收口，修复 FINAL_DEMO_CHECKLIST.md 的历史乱码，明确稳定演示案例的使用方式和真实模型边界。
```

结果：
- `FINAL_DEMO_CHECKLIST.md` 已重写为干净 UTF-8 中文。
- 最终演示推荐优先点击产品台「载入演示案例」，避免现场依赖实时模型、实时网页或平台账号。
- 稳定演示案例仍是后端 demo seed 创建的真实本地 workflow state 和 artifact 文件，不是纯前端 mock。
- 最终清单明确产品台、技术台、本地发布包、修改记录、真实模型费用边界和不能夸大的说法。

涉及文件：
- `docs/guga-content-os/FINAL_DEMO_CHECKLIST.md`
- `docs/guga-content-os/README.md`
- `docs/guga-content-os/TASK_PACKAGE_LOG.md`
- `docs/guga-content-os/LONG_TASK_PLAN.md`
- `docs/guga-content-os/INTERVIEW_ARCHITECTURE_SUMMARY.md`
- `docs/guga-content-os/INTERVIEW_PACKAGE.md`
- `docs/guga-content-os/INTERVIEW_QA.md`

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_demo_seed.py tests/test_guga_workflow_api.py tests/test_guga_artifact_api.py` 通过。
- `cd frontend && npm.cmd run build` 通过。
- `.\scripts\guga_local_check.ps1` 通过。

边界：
- 本任务没有调用 Sonnet。
- 本任务没有调用 GPT Image 2 / LCONAI。
- 本任务没有登录平台或真实发布。
- 本任务不新增产品功能，只做最终演示清单和文档口径收口。

### 2026-06-24 Cover Prompt Hotfix: 原始素材中文极简封面提示词

目标：
```text
修正公众号、抖音封面容易生成流程图、小字说明页的问题。
```

结果：
- `GugaVisualPlanner` 的封面 prompt 改为中文提示词，核心结构为：平台、比例、参考人物、原始素材、平台可用性要求、封面要求和禁止项。
- 封面上下文优先使用用户原始输入素材 `source_material`，不再默认把 Sonnet 生成后的完整长文作为生图上下文。
- 一键真实内容包入口 `start-real-content-package` 会把 `request.topic_direction` 传给视觉服务作为封面上下文。
- `visual_plan` 写入 `prompt_strategy=source_material_minimal_cn_cover_prompt`，并记录 `cover_context_source`、`source_material_chars` 和 `article_context_chars`。
- `.gitignore` 补充忽略 `.codex/`、`.codex-run/`、`static/guga_artifacts/` 和 `static/images/guga/`，避免把本地运行产物、截图、真实生成图片和 artifact 误传到远端仓库。

验证：
- `python -m compileall -q app tests` 通过。
- `.\.venv\Scripts\python.exe -m pytest tests/test_guga_cover_prompt_templates.py tests/test_guga_visual_publish.py tests/test_guga_real_content_package_api.py` 通过，`15 passed`。

边界：
- 本修复不接真实平台发布。
- 本修复不输出任何 API key。
- 本修复没有成功生成新封面样张；按新 prompt 试跑时 LCONAI 上游先后返回 `502 Bad Gateway` 和断连错误，已停止继续重试。
