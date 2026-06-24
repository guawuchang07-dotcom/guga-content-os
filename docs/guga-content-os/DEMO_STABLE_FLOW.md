# AI 自媒体运营工作台 Stable Demo Flow

Updated: 2026-06-19

这份文档用于 Task Package 11 的稳定演示。目标是让面试现场不用临时输入、不依赖实时网页、不依赖真实模型 key，也能稳定展示系统的完整能力边界。

## 一句话

点击产品台的「载入演示案例」后，系统会创建一条 `demo_content_ops_...` 任务，写入固定资料、固定事实点、固定多平台草稿、固定质量报告、固定封面方案和本地 publish package。

## 演示入口

产品台：

```text
http://127.0.0.1:3000/guga-os-preview
```

点击中间 Agent 区的「载入演示案例」。

技术台：

```text
http://127.0.0.1:3000/guga-os-technical
```

点击「打开最新演示」或「重新生成演示」。

## 后端 API

```text
POST /api/v1/guga-workflow/demo/seed
GET  /api/v1/guga-workflow/demo/latest
```

返回结构与 `GET /api/v1/guga-workflow/state/{thread_id}` 保持一致，因此前端复用原有 state 和 artifact 读取逻辑。

## Demo 内容

固定主题：

```text
为什么 AI 内容团队不能只靠一个 prompt
```

固定展示点：

- research bundle：使用内置 demo source，不抓实时网页。
- claims：包含 confirmed、pending、disputed、removed 四种状态。
- quality report：展示事实风险摘要。
- pre_publish_gate：因为存在 disputed claim，状态为 `blocked`。
- article：正式长文预览。
- 小红书、公众号、抖音图文、X/Twitter：固定平台草稿。
- visual plan：四个平台封面方案。
- generated assets：稳定显示 skipped，不调用图片 provider。
- publish package：本地包，不代表真实发布。
- audit log：包含 `demo_seed_created` 和 `pre_publish_gate_evaluated`。
- version label：生成物带「稳定演示版本」标签。

## 现场讲法

可以这样说：

> 这个按钮不是 mock 页面，而是创建一条真实 Guga workflow state。不同点是输入和生成物是固定 seed，所以现场演示不会受网络、模型 key 或旧任务数据影响。

再补一句边界：

> 这里的 demo source 是内置演示资料，不是实时抓取的网页；publish package 是本地审核包，不是已经发到真实平台。

## 风险闸门演示

稳定 demo 默认包含一条 disputed claim：

```text
系统已经能自动判断所有事实真假。
```

这是故意放进去的错误表述，用来展示发布前事实闸门如何阻止最终通过。正确讲法是：

```text
系统能拆出事实点、记录人工确认状态，并在发布前检查风险；最终真假仍需要人确认。
```

## 不要这样说

- 不要说「已经大规模接入真实 Claude/Sonnet」；只能说已接最小样本路径，稳定演示默认不调用。
- 不要说「已经批量生成真实封面图片」；只能说已接最小样本路径，未配置图片 key 时显示 skipped。
- 不要说「已经自动发布到小红书/公众号/抖音/X」。
- 不要说「系统自动判断事实真假」。
- 不要把 demo source 说成真实网页抓取结果。

## 验证命令

```powershell
python -m compileall -q app tests
.\.venv\Scripts\python.exe -m pytest tests/test_guga_account_loader.py tests/test_guga_artifacts_topic_visual.py tests/test_guga_artifact_api.py tests/test_guga_providers.py tests/test_guga_visual_publish.py tests/test_guga_workflow_api.py tests/test_guga_workflow_graph.py tests/test_guga_writer_quality.py tests/test_guga_research_service.py tests/test_guga_pre_publish_gate.py tests/test_guga_demo_seed.py

cd frontend
npm run build
```

本机后端端口仍使用 `8201`，不要使用 `8001`。
