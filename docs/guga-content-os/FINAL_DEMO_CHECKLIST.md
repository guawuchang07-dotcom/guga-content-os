# AI 自媒体运营工作台 Final Demo Checklist

Updated: 2026-06-22

这份清单用于最终演示和本地自用前检查。目标不是继续加功能，而是确认产品台、技术台、本地发布包、真实模型边界和稳定演示案例都能讲清楚、跑得通。

## 本地启动

推荐使用一键脚本：

```powershell
cd C:\Users\ftgjh\Documents\懂王ai
.\scripts\guga_start_local.ps1
```

只做健康检查：

```powershell
cd C:\Users\ftgjh\Documents\懂王ai
.\scripts\guga_local_check.ps1
```

手动启动后端：

```powershell
cd C:\Users\ftgjh\Documents\懂王ai
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8201
```

手动启动前端：

```powershell
cd C:\Users\ftgjh\Documents\懂王ai\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 3000
```

不要使用 `8001` 作为后端端口；这台 Windows 机器上 `8001` 在 excluded port range 里。

## 演示地址

```text
产品台：http://127.0.0.1:3000/guga-os-preview
技术台：http://127.0.0.1:3000/guga-os-technical
后端健康检查：http://127.0.0.1:8201/health
简历页：http://127.0.0.1:3001/resume
项目详情页：http://127.0.0.1:3001/projects/ai-content-ops
```

## 推荐演示顺序

1. 打开产品台 `/guga-os-preview`。
2. 说明三栏结构：左侧任务进度，中间 Agent 输入和操作，右侧生成结果预览。
3. 如果不想消耗真实模型额度，点击「载入演示案例」。
4. 说明稳定演示案例是本地 demo seed：会创建真实本地 workflow state 和 artifact 文件，但不抓实时网页、不调用真实模型、不登录平台、不真实发布。
5. 查看右侧主稿、小红书、公众号、抖音图文、X/Twitter、封面和发布包。
6. 在右侧反馈框说明两条修改路径：「修改当前文案」只改当前 tab；「修改封面图片」只重生所选平台 1 张封面。
7. 查看“修改记录”：有历史版本时可看差异并确认回退；没有历史时显示空状态，不报错。
8. 查看「发布包」tab，说明它是本地发布就绪包，只供人工复制，不会自动发布。
9. 打开技术台 `/guga-os-technical`，展示 artifact、history、diff、rollback、audit、claim review、pre_publish_gate 和 provider 状态。

## 产品台验收

打开 `/guga-os-preview` 后检查：

- 页面标题仍是「AI 自媒体运营工作台」。
- 首屏保持三栏结构：左侧任务进度，中间 Agent 对话和输入素材，右侧生成结果预览。
- 中间主按钮包含「分析素材和写作方向」「生成真实内容包」「载入演示案例」。
- 点击「载入演示案例」后，右侧能看到主稿、平台文案、封面方案和本地发布包。
- 右侧先展示成品内容，再展示质量报告、事实风险和发布前确认。
- 反馈区有两个明确动作：「修改当前文案」和「修改封面图片」。
- 主稿或平台文案 tab 下显示「修改记录」。
- 没有历史版本时，显示「暂无可对比的修改记录」，不报错。
- 有历史版本时，可以看差异预览；回退动作需要二次确认。
- 产品台默认不铺开 raw JSON、完整 artifact refs、完整 audit timeline 等技术细节。
- 不出现乱码中文。
- 不出现“已真实发布到平台”的误导文案。

## 发布包验收

打开右侧「发布包」tab 后检查：

- 标题表达为「本地发布就绪包」或同等含义。
- 明确显示“人工复制使用，不自动发布”。
- 每个平台按卡片展示。
- 小红书、公众号、抖音图文、X/Twitter 能看到对应标题、正文、标签、Thread 或封面路径。
- 每个可复制字段旁边有「复制」按钮。
- 有真实封面 `static_url` 时显示封面缩略图。
- 页面只表达“本地发布就绪”或“人工复制”，不表达“已经发布”。

## 技术台验收

打开 `/guga-os-technical` 后检查：

- 当前 workflow 能打开。
- artifact 能查看和编辑。
- history、diff、rollback 入口仍在。
- audit timeline 仍在。
- claim review 仍在。
- pre_publish_gate 能看懂。
- provider status 和 provider smoke test 能区分“已配置”和“普通 workflow 是否会自动调用”。
- 不显示完整 API key。

## 真实模型与费用边界

- 默认普通 workflow 不自动扣费。
- 页面加载、demo seed、普通打开任务不应调用 Sonnet 或 GPT Image 2 / LCONAI。
- 只有用户明确点击真实生成按钮并确认额度后，才允许调用真实模型。
- 「载入演示案例」不调用真实模型，只创建固定本地演示数据。
- Provider smoke test 只在技术台手动点击并确认后运行。

## 不能夸大的边界

- 不要说已经真实发布到小红书、公众号、抖音或 X/Twitter。
- 不要把本地 publish package 说成真实发布。
- 不要说事实闸门能自动判断绝对真假；它只检查人工 claim 状态和文本残留。
- 不要把 skipped asset 说成真实图片。
- 不要把 placeholder/fallback 说成真实模型输出。
- 不要展示或复制任何 API key。
- 稳定 demo 是内置演示资料，不等于实时网页抓取。

## 当前最终状态

- 产品台已形成第一版自用闭环：输入素材 -> 分析素材和写作方向 -> 生成内容包 -> 查看平台成品 -> 修改文案/封面 -> 查看修改记录 -> 本地发布包。
- 技术台保留深度审稿能力：artifact、history、diff、rollback、audit、claim review、pre_publish_gate、provider smoke test。
- Task 18 已验证普通 workflow 最小 Sonnet 主稿真实调用。
- Task 20 已验证一键真实长文入口。
- Task 21 已验证真实内容包入口。
- Task 22 已验证四平台封面样张。
- Task 30 已补齐本地启动、健康检查和发布包人工复制面板。
- Task 31-42 已补齐本地任务库、重启恢复、低频入口收纳、系统状态收口、修改链路验收和产品台修改记录。
- 真实平台发布仍未接入。

## 最终验证命令

```powershell
python -m compileall -q app tests

.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_agent_feedback.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_cover_prompt_templates.py tests/test_guga_demo_seed.py tests/test_guga_pre_publish_gate.py tests/test_guga_provider_smoke_test.py tests/test_guga_providers.py tests/test_guga_real_article_api.py tests/test_guga_real_content_package_api.py tests/test_guga_research_service.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py

cd frontend
npm.cmd run build
```

## Task Package 43 补充验收

Task Package 43 做的是最终稳定演示案例和文档乱码修复：

- `FINAL_DEMO_CHECKLIST.md` 已重写为干净中文。
- 推荐演示优先使用「载入演示案例」，避免现场依赖实时模型或网络。
- 稳定演示案例仍是真实本地 workflow state 和 artifact 文件，不是纯前端 mock。
- 演示案例不调用 Sonnet，不调用 GPT Image 2 / LCONAI，不登录平台，不真实发布。
- 产品台和技术台仍按各自分工展示：产品台讲创作闭环，技术台讲可审计证据。
