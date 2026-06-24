# Guga Content OS Long Task Plan

Updated: 2026-06-22

这个文件记录后续长任务规划。原则是：先做 Codex 可以独立推进的内容，把需要用户提供密钥、账号、平台选择、简历网站偏好的事项放后面。

## Product Direction

对外产品名建议：

```text
AI 自媒体运营工作台
```

内部项目代号仍可叫：

```text
Guga Content OS
```

前端目标不是继续做“技术后台”，而是改成一个面试官一眼能看懂的内容生产桌面：

```text
左侧：任务进度
中间：Agent 对话窗口
右侧：生成结果预览
```

用户输入通常是长内容，不是一句话。可能是：

- 一篇推特帖子。
- 一段文章。
- 截图 OCR 后的文字。
- 用户自己的长段想法。

默认行为：

- 默认生成多平台版本。
- 默认生成封面。
- 默认不做短视频脚本。
- Agent 只有在输入内容太短、主题冲突或关键信息缺失时才追问。

右侧结果区必须突出文章内容：

```text
主稿 | 小红书 | 公众号 | 抖音图文 | X/Twitter | 封面
```

技术细节默认隐藏，通过鼠标悬浮展开（hover panel）：

- 工作流节点。
- 质量报告。
- 版本历史。
- diff 对比。
- 回滚。
- artifact refs。
- API 状态。

截至 Task Package 29，第一版产品闭环已经完成到可验收状态。后续标准不再只是“面试能看”，而是继续朝可自用产品打磨；但 Task 29 本身只做收尾、验收、截图和文档定稿，不继续扩需求。

## Long Task A: Frontend Product Experience Redesign

状态：

```text
已完成第一版。/guga-os-preview 已改成产品化工作台，旧技术审稿台保留在 /guga-os-technical。
```

白话目标：

```text
把现在偏技术调试的页面，改成真正像产品的“AI 自媒体运营工作台”。
```

专业目标：

```text
Redesign /guga-os-preview into a product-grade ContentOps workspace.
```

可以由 Codex 独立完成：

1. 页面标题改为“AI 自媒体运营工作台”，不在第一屏使用“咕嘎”。
2. 第一屏改成三栏：
   - 左侧任务进度。
   - 中间 Agent 对话窗口。
   - 右侧生成结果预览。
3. 中间输入框支持长文本粘贴。
4. Agent 区展示“理解输入、提炼观点、准备生成”的对话式状态。
5. 默认生成多平台版本和封面，不再向用户追问这些默认项。
6. 右侧结果区用平台切换展示文章：
   - 主稿。
   - 小红书。
   - 公众号。
   - 抖音图文。
   - X/Twitter。
   - 封面方案。
7. 技术细节收进 hover panel。
8. 保留现有真实 API 能力，不破坏 start / resume / artifact / history / rollback。

交付物：

- 更新后的 `/guga-os-preview` 页面。
- 更适合面试演示的第一屏。
- 浏览器截图。
- `npm run build` 通过。

已落地结果：

1. `/guga-os-preview` 对外展示为“AI 自媒体运营工作台”，第一屏不再使用“咕嘎”作为主标题。
2. 第一屏已经按用户手绘图改成三栏：
   - 左侧：任务进度。
   - 中间：Agent 对话和长文本输入。
   - 右侧：生成结果预览。
3. 技术能力没有删掉，旧的完整技术审稿台保留在 `/guga-os-technical`。
4. 技术细节通过左右两侧 hover panel 打开：
   - 左侧“任务详情”。
   - 右侧“工程细节”。
5. 默认平台从 2 个扩展为 4 个：
   - 小红书。
   - 公众号。
   - 抖音图文。
   - X/Twitter。
6. 默认生成封面方案，并按 4 个平台生成 visual plan；没有图片 key 时展示 skipped asset，而不是报错。
7. 短视频脚本仍然不做，抖音只生成图文版。
8. 浏览器端完整跑通 start -> 选题 -> 内容审核 -> 发布包审核。

暂不需要用户提供：

- API key。
- 平台账号。
- 简历网站信息。
- 真实发布账号。

## Long Task B: Audit Log And Version Governance

状态：

```text
已完成第一版。/guga-os-technical 已支持审计时间线、版本标签、回滚原因和任意两个版本 diff。
```

白话目标：

```text
把“谁改了什么、为什么改、改前改后是什么”记录清楚。
```

专业目标：

```text
Add audit logs, version labels, rollback reasons, and arbitrary version diff.
```

可以由 Codex 独立完成：

1. 保存 artifact 时记录：
   - 操作者。
   - 动作类型。
   - 修改原因。
   - 旧版本。
   - 新版本。
2. 回滚 artifact 时记录：
   - 回滚原因。
   - 回滚目标版本。
   - 回滚前版本。
   - 回滚后版本。
3. 支持给版本打标签：
   - 初稿。
   - 人工精修版。
   - 发布前版本。
4. 支持任意两个历史版本互相对比，不只比较“历史版本 vs 当前版本”。
5. 前端显示审计时间线。
6. 保持现有 `.history` 文件备份能力。

交付物：

- 审计日志 API。
- 版本标签 API。
- 任意版本 diff API。
- 前端审计时间线。
- 安全测试。

已落地结果：

1. 保存 artifact、回滚 artifact、重建发布包、标记版本都会写入本地审计日志。
2. 审计日志保存在对应任务目录的 `.audit/guga_audit_log.jsonl`。
3. 版本标签保存在对应任务目录的 `.audit/version_labels.json`。
4. 新增审计查询 API：
   - `GET /api/v1/guga-workflow/artifact/audit?ref=artifact://...`
5. 新增任意版本 diff API：
   - `GET /api/v1/guga-workflow/artifact/diff-versions?ref=artifact://...&before_version=...&after_version=...`
6. 新增版本标签 API：
   - `PUT /api/v1/guga-workflow/artifact/version-label`
7. `PUT /artifact`、`POST /artifact/rollback`、`POST /rebuild-package/{thread_id}` 已增强为可记录原因和版本标签。
8. `/guga-os-technical` 可以查看审计时间线、历史版本标签、两个任意版本对比，并在回滚时输入原因。
9. 安全边界保持不变：只允许 `artifact://`，只写 `.md / .txt / .json`，history/audit 文件必须在 artifact root 内，非法 version、越界路径和非允许后缀仍拒绝。

暂不需要用户提供：

- 真实用户体系细节。可以先用当前 debug/local user。
- 真实平台发布账号。

后续生产化建议：

- 把 JSONL 审计日志迁移到数据库表。
- 把 artifact ref 和 thread_id/user_id 做更强绑定。
- 接入真实用户身份和角色权限。
- 增加跨 artifact / 跨任务审计查询。

## Long Task C: Content Output And Quality Report Polish

状态：

```text
已完成第一版。/guga-os-preview 的右侧生成结果预览已升级为内容团队可读的审稿工作台。
```

白话目标：

```text
让生成出来的文章和质量报告更像真实内容团队在用，而不是一堆技术文件。
```

专业目标：

```text
Improve content preview, quality report readability, and publish package review UX.
```

可以由 Codex 独立完成：

1. 右侧文章预览排版优化。
2. 多平台内容切换更明显。
3. 质量报告改成更容易读的卡片：
   - 标题强度。
   - AI 腔风险。
   - 事实风险。
   - 结构完整度。
   - 平台适配度。
4. 发布包预览按平台分组展示。
5. 封面方案即使没有真实生图，也展示清楚：
   - 封面标题。
   - 风格路线。
   - 图片提示词。
   - skipped 原因。
6. Agent 对话里显示简短总结：系统认为这篇输入适合怎么写。

交付物：

- 更直观的文案展示区。
- 更直观的质量报告。
- 更直观的发布包预览。
- 浏览器验证截图。

已落地结果：

1. 右侧 tabs 保留并覆盖：主稿、小红书、公众号、抖音图文、X/Twitter、封面、发布包。
2. 主稿按正式长文预览展示；小红书按笔记卡片、标签和分段展示；公众号突出标题、摘要和正文结构；抖音只展示图文文案、封面文案、图文页要点和发布说明；X/Twitter 按 thread 分条展示。
3. 封面 tab 展示 4 个平台的标题、比例、风格路线、prompt 和 skipped 原因。
4. 发布包 tab 按平台分组，说明每个平台拿到的平台草稿、封面资产和交付边界。
5. 质量报告改成普通人能看懂的卡片：总体状态、AI 腔风险、禁用词风险、Hook、CTA、事实待核查、长句/可读性。
6. Agent 对话区增加“理解总结”，基于 selected_topic、topic_candidates、platform_draft_refs 和 refs 展示核心观点、改写角度、已生成版本。
7. 技术 refs、history、diff、rollback 仍收在 hover panel 和 /guga-os-technical，不长期摊在主界面。

暂不需要用户提供：

- 真实模型 key。
- 新的内容素材。

## Long Task D: Interview Packaging

状态：

```text
已完成文档版。已整理主面试包、简历文案、演示脚本和常见问答，可直接复制到简历网站或作品集。
```

白话目标：

```text
把这个项目整理成能直接放进简历网站、能讲给面试官听的作品。
```

专业目标：

```text
Create portfolio-ready documentation, diagrams, demo scripts, and interview Q&A.
```

可以由 Codex 独立完成：

1. 写项目 README。
2. 写简历项目描述。
3. 写 30 秒、3 分钟、10 分钟讲稿。
4. 画架构图。
5. 整理项目亮点：
   - AI 内容生成。
   - 人工审稿。
   - 版本追踪。
   - 发布包。
   - 多平台适配。
   - 成本控制。
   - 安全边界。
6. 准备面试问答：
   - 为什么不用普通脚本？
   - 为什么要人工审核？
   - 为什么不直接自动发布？
   - 怎么避免 AI 胡说？
   - 怎么控制模型成本？
   - 这个项目你负责什么？

交付物：

- 面试说明文档。
- 简历项目文案。
- 架构图。
- 演示脚本。
- 常见问答。

已落地结果：

1. 新增 `INTERVIEW_PACKAGE.md`，作为面试和作品集主文档。
2. 新增 `RESUME_COPY.md`，提供简历短版、详细版、作品集卡片和项目亮点文案。
3. 新增 `DEMO_SCRIPT.md`，提供产品台、技术台、30 秒、3 分钟和 10 分钟演示讲法。
4. 新增 `INTERVIEW_QA.md`，整理普通脚本 vs 工作流、LangGraph、人工审核、artifact、diff、rollback、placeholder/skipped 等常见问答。
5. README 已加入新文档入口。
6. 所有包装文案都强调当前真实边界：真实 Claude/Sonnet 和图片模型只做最小样本路径，未配置时 placeholder/skipped；真实平台发布还没接入。

暂不需要用户提供：

- 简历网站代码。
- 目标岗位细节。

## Deferred Tasks That Need User Input Later

这些任务先不排在前面，因为需要用户提供或确认信息。

### Real Claude/Sonnet Minimal Sample

需要用户提供：

- 可用的 Claude/Sonnet API 配置。
- 本地 `.env` 是否允许填入。
- 本次样本可接受的额度消耗。

### Real GPT Image 2 / LCONAI Minimal Sample

需要用户提供：

- `LCONAI_API_KEY` 或等价配置。
- 是否使用现有咕嘎人设参考图。
- 本次生图可接受的额度消耗。

### Portfolio Website Integration

状态：

```text
已完成最终演示版。`candidate-profile-website-01` 已把“AI 自媒体运营工作台”集成进 `/resume` 项目经历区、profile 项目入口，并新增独立项目详情页 `/projects/ai-content-ops`。
```

后续如需继续推进，需要用户确认：

- 是否要发布到公网简历网站。
- 是否要把本地 Guga demo 页面开放成可访问的公网 demo。
- 是否要补录公开视频演示。

### Real Platform Publishing

需要用户提供：

- 是否真的要接小红书、公众号、抖音等平台。
- 平台账号和登录方式。
- 是否接受浏览器自动化。
- 发布失败和重复发布的处理规则。

## Recommended Order

建议顺序：

1. Long Task A：前端产品体验重构。已完成第一版。
2. Long Task B：审计日志和版本治理。已完成第一版。
3. Long Task C：内容展示和质量报告打磨。已完成第一版。
4. Long Task D：面试包装。已完成文档版。
5. Task Package 8：资料研究和事实核查最小闭环。已完成第一版。
6. Task Package 9：事实确认和来源可信度治理。已完成第一版：claim 可人工标记待确认、已确认、有争议或已移除，来源有可信度提示，并写入审计日志、质量摘要和发布包摘要。
7. Task Package 10：发布前事实闸门。已完成第一版：publish package manifest 写入 `pre_publish_gate`，有争议 claim 或已移除事实残留会阻止最终发布包 approve，阻断尝试会写入审计日志。
8. Task Package 11：演示稳定包。已完成第一版：产品台一键载入稳定演示案例，技术台可打开最新演示或重新生成演示；后端提供 demo seed/latest API，固定写入本地 artifacts、claim 状态、发布前事实闸门、审计日志和 skipped assets，不依赖实时网页、真实模型 key 或真实发布平台。
9. Task Package 12：真实模型最小接入。已完成第一版：provider adapter 已具备最小真实样本能力；普通 workflow 默认不自动调用真实 provider，只有显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 时才允许在 workflow 内试跑。
10. Task Package 13：Provider Smoke Test 安全入口。已完成第一版：技术台可手动检查 provider 配置；只有二次确认后才会运行一次写稿或生图 smoke test；无 key 时返回 skipped 和缺失变量名，不显示 key，页面加载、workflow 和 demo seed 默认不消耗额度。
11. Task Package 14：简历网站集成。已完成第一版：`candidate-profile-website-01` 的 `/resume` 项目经历区新增“AI 自媒体运营工作台”案例，profile 项目入口也可跳转到案例详情；未部署公网。
12. Task Package 15：真实模型调用状态提示修复包。已完成第一版：产品台和技术台都能区分 provider 是否已配置、普通 workflow 是否允许真实调用；`GUGA_WORKFLOW_REAL_PROVIDER_ENABLED` 才决定普通 workflow 是否可能消耗额度。
13. Task Package 16：受控真实调用演示包。已完成一次受控验证：Sonnet 写稿尝试 1 次但上游断开，GPT Image 2 / LCONAI 成功生成 1 张封面样本；验证后已恢复 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`。
14. Task Package 17：Sonnet 上游断连修复包。已完成第一版：最小 HTTP 直连验证 how88 上游可用，writer provider 增加 `stream=false`、`Connection: close`、禁用 keep-alive 和结构化错误；技术台 writer smoke test 已成功返回中文正文。
15. Task Package 18 已完成“普通 workflow 真实写稿最小验证”：只真实调用 1 次主稿，不扩大平台草稿和发布动作。
16. Task Package 19 已完成“独立项目详情页 + 最终演示验收”：简历站新增 `/projects/ai-content-ops`，`/resume` 可点击进入，详情页展示流程、真实验证、技术亮点、边界和证据截图。
17. Task Package 20 已完成“一键真实长文”：产品台新增「生成真实长文」，用户二次确认后只调用 Sonnet 1 次生成真实主稿，不调用图片模型，不真实发布。
18. Task Package 21 已完成“真实三平台内容包 + 真实生图 + 发布就绪包验证”：产品台新增「生成真实内容包」，用户确认额度后生成主稿、小红书、公众号、X/Twitter 和真实封面，输出本地 `manual_copy_ready / not_published` 发布包。
19. Task Package 22 已完成“纯提示词多平台封面 Prompt 升级 + 真实样张迭代”：四个平台封面 prompt 改为结构化 `text_pack` + 平台比例 + 风格路线，真实生成小红书、公众号、抖音图文、X/Twitter 四张封面样张。
20. Task Package 23 已完成“Prompt 驱动的 Agent 沟通闭环”：生成前可先让 Agent 总结核心观点、平台策略、封面方向和事实风险；生成后可对当前文章、平台稿或封面 prompt 反馈修订，并写入 history/audit。
21. Task Package 24 已完成“产品化结果区和反馈闭环重构”：右侧先展示平台成品卡片，质量报告、事实风险和发布前确认下移，产品台继续隐藏技术细节。
22. Task Package 25 已完成“创作方案步骤产品化”：把“让 Agent 先理解”改为“分析素材和写作方向”，用创作方案卡片承接核心观点、写作角度、结构建议、平台策略、封面方向和事实风险。
23. Task Package 29 已完成“项目状态总览与最终验收”：不新增大功能，完成第一版产品闭环验收、最终演示清单重写、截图留档和边界校准。
24. Task Package 30 已完成“V1 稳定运行与自用交付包”：新增本地启动/健康检查脚本，发布包页改成按平台人工复制的交付面板。
25. 后续如需公开展示，再由用户决定是否部署公网。
26. 后续再做真实搜索接入、跨来源一致性检查，以及把 claim review / audit log / pre_publish_gate / demo metadata / provider usage 迁移到生产级数据库。
26. 最后再考虑真实平台发布；真实发布需要单独任务包、平台账号授权、幂等策略和人工二次确认。


## Task Package 18: 普通 workflow 真实写稿最小验证

状态：
```text
已完成。普通 workflow 在显式打开 GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true 后成功真实调用 Sonnet 1 次生成主稿；验证完成后已恢复 false。
```

结果摘要：
- 普通 workflow 链路：start -> select_topic -> review_guga_content。
- Sonnet 调用次数：1 次。
- model：claude-sonnet-4-6。
- response_id：chatcmpl-mqlre2k0vi4583。
- usage：prompt_tokens=5833，completion_tokens=2852，total_tokens=8685。
- elapsed_ms：33802。
- article_ref：artifact://e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md。
- 平台草稿仍为 placeholder；本任务没有运行图片调用。
- 当前 .env 已恢复 GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false，并确认 workflow_mode=manual_smoke_test_only。

下一步建议：Task 19 已完成；后续只做最终项目总结、记忆更新，或由用户决定是否部署公网。

## Task Package 19: 独立项目详情页 + 最终演示验收

状态：
```text
已完成。简历网站新增 /projects/ai-content-ops，/resume 的项目卡可进入详情页；本任务没有调用真实模型，也没有触发真实发布。
```

结果摘要：
- 独立项目详情页地址：`http://127.0.0.1:3001/projects/ai-content-ops`。
- `/resume` 中“AI 自媒体运营工作台”项目卡新增“查看独立项目详情页”入口。
- profile 项目入口的 Guga 项目跳转目标改为独立详情页。
- 详情页包含一句话说明、解决的问题、系统流程、已验证真实能力、技术亮点、当前边界、证据截图区和本地演示入口。
- 页面明确说明 Task 18 普通 workflow 已真实调用 Sonnet 1 次生成主稿，Task 22 GPT Image 2 / LCONAI 已真实生成四平台封面样张，默认安全入口仍要求用户确认额度。
- 页面明确不夸大真实发布：平台草稿仍有 placeholder/fallback，本地 publish package 不等于真实发布，事实闸门不是自动判断真假。

下一步建议：
- 项目主线已接近收束；后续只做最终项目总结、记忆更新，或由用户决定是否部署公网。

## Task Package 20: 一键真实长文生成闭环

状态：
```text
已完成。产品台新增“生成真实长文”，用户确认额度后单次调用 Sonnet 生成真实主稿；默认普通 workflow 仍不自动扣费。
```

结果摘要：
- 后端接口：`POST /api/v1/guga-workflow/start-real-article`。
- 必须传 `confirm_cost=true`，否则返回 400。
- Sonnet 调用次数：1 次。
- model：claude-sonnet-4-6。
- response_id：chatcmpl-mqlwwr651karsv。
- usage.total_tokens：7479。
- article_ref：artifact://26913d23-fc58-435b-a018-886bf1c03566/012_sonnet_final_article.md。
- 本任务没有调用图片模型，没有构建发布包，没有真实平台发布。
- 默认 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 仍是安全边界，普通 workflow 不自动扣费。

## Task Package 21: 真实三平台内容包 + 真实生图 + 发布就绪包验证

状态：
```text
已完成。产品台新增“生成真实内容包”，用户确认额度后生成主稿、小红书、公众号、X/Twitter 和真实封面，最终只产出本地可复制发布包。
```

结果摘要：
- 后端接口：`POST /api/v1/guga-workflow/start-real-content-package`。
- 必须传 `confirm_cost=true`，避免误触发真实费用。
- 本次验证 thread：`guga_local-dev_real_package_d05a2af71531`。
- Sonnet 调用 4 次：
  - 主稿：response_id=chatcmpl-mqlzcgx9tytblt，total_tokens=10057，elapsed_ms=42886。
  - 小红书：response_id=chatcmpl-mqlzddmgd2gfru，total_tokens=5030，elapsed_ms=23673。
  - 公众号：response_id=chatcmpl-mqlzdw0b8wfoee，total_tokens=6874，elapsed_ms=19966。
  - X/Twitter：response_id=chatcmpl-mqlzebajw02wfg，total_tokens=4255，elapsed_ms=17846。
- GPT Image 2 / LCONAI 调用 1 次，生成：`static/images/guga/guga_xiaohongshu_social_high_click_20260620_143427_9080de5f.png`。
- 发布包 artifact：artifact://1603a3b0-90a7-4945-8c86-8dca6c642409/001_publish_package_manifest.json。
- 发布包标记：`publish_mode=manual_copy_ready`、`safety_boundary=not_published`、`manual_copy_ready=true`、`real_platform_publish_called=false`、`platform_login_required=false`。
- 本任务不需要登录小红书、公众号或 X/Twitter 账号，没有接真实发布，也没有向任何平台发送发布请求。

下一步建议：
- 项目进入最终总结和材料归档。
- 如果后续要真实发布，应另开“发布适配器和平台授权”任务包，先定义账号授权、二次确认、幂等、失败回滚和审计规则。

## Task Package 22: 纯提示词多平台封面 Prompt 升级 + 真实样张迭代

状态：
```text
已完成。封面生成坚持纯提示词路径，按小红书、公众号、抖音图文、X/Twitter 四个平台分别生成比例、文本包、风格路线和真实样张。
```

结果摘要：
- `visual_plan` 现在包含每个平台的 `text_pack`，用于说明模型需要原生渲染哪些文字。
- Prompt 结构升级为可审稿格式：用途、资产类型、精确文本、风格模板、文字要求、场景、主体、构图、限制和避坑。
- 小红书/抖音/X 走 `social_high_click`，公众号走 `premium_infographic`。
- 真实内容包入口从 1 张封面升级为 4 张封面；仍然需要用户确认额度，不登录平台，不真实发布。
- 已真实生成 4 张最终样张：
  - `static/images/guga/guga_xiaohongshu_social_high_click_20260621_133233_15262888.png`
  - `static/images/guga/guga_wechat_premium_infographic_20260621_132730_be774d83.png`
  - `static/images/guga/guga_douyin_social_high_click_20260621_132822_178cf343.png`
  - `static/images/guga/guga_x-twitter_social_high_click_20260621_132922_6f4ee873.png`

下一步建议：
- 不继续加功能，进入最终总结、演示脚本校准、截图归档和简历网站文案收束。

## Task Package 23: Prompt 驱动的 Agent 沟通闭环

状态：
```text
已完成第一版。生成前理解总结和生成后反馈修订已经进入产品台；技术台可看到审计记录和 visual_plan 修订信息。
```

结果摘要：
- 新增 `POST /api/v1/guga-workflow/agent/brief`，先总结用户素材，不生成正文、不生图、不发布。
- 新增 `POST /api/v1/guga-workflow/artifact/revise`，用户确认后调用 Sonnet 修订当前文本 artifact，成功后写 history/audit，失败不覆盖原文。
- 新增 `POST /api/v1/guga-workflow/cover/revise`，默认只修指定平台封面 prompt；如勾选重生图，确认后只生成当前平台 1 张封面。
- 产品台中间 Agent 对话区展示核心观点、推荐角度、平台策略、封面方向、事实风险。
- 产品台右侧结果区新增反馈框，可针对当前 tab 让 Agent 修改。
- 技术台 audit timeline 识别 `agent_brief_generated`、`artifact_revised`、`cover_prompt_revised`、`cover_image_regenerated`。

边界：
- 文本修订需要确认真实 Sonnet 调用。
- 封面 prompt 修订默认不调用图片模型。
- 图片反馈基于 prompt/metadata 和用户反馈，不代表模型读取了旧图像像素。
- 真实平台发布仍未接入。

下一步建议：Task Package 24 已先完成产品化结果区打磨；后续可以做最终人工确认批处理、发布前交付包打磨，或进入最终总结和演示材料校准。

## Task Package 24: 产品化结果区和反馈闭环重构

状态：
```text
已完成。/guga-os-preview 右侧结果区先展示平台成品卡片，质量报告和事实风险下移，技术细节仍留在技术台。
```

结果摘要：
- 主稿、小红书、公众号、抖音图文、X/Twitter 以不同平台成品卡片展示。
- 右侧 tab 缩小，减少首屏占用。
- 成品预览前置，质量报告、事实风险和发布前确认放到成品之后。
- 产品台不展示 raw JSON、artifact refs、history、diff、rollback、audit；深度审稿仍从 `/guga-os-technical` 进入。
- 本任务没有调用真实模型、没有调用图片模型、没有真实发布。

## Task Package 25: 创作方案步骤产品化

状态：
```text
已完成。产品台把“让 Agent 先理解”改成“分析素材和写作方向”，并用创作方案卡片把生成前分析展示清楚。
```

结果摘要：
- 点击「分析素材和写作方向」只分析素材，不生成正文、不调用图片模型、不生成发布包。
- 中间 Agent 区展示「创作方案」卡片，包含核心观点、推荐写作角度、主稿结构建议、平台分发建议、封面方向、事实风险和待确认问题。
- 卡片底部可以点击「按这个方向生成内容包」，继续进入现有真实内容包流程。
- 这个步骤的意义是先让用户确认系统准备怎么写，再消耗真实模型额度生成成品。

边界：
- 创作方案不是事实认证。
- 本任务没有接真实发布。
- 本任务没有新增后端大能力，主要复用现有 agent brief 入口和前端产品化展示。

## Task Package 29: 项目状态总览与最终验收

状态：
```text
已完成第一版收尾。产品台、技术台、文档和演示清单已按第一版闭环做最终验收。
```

结果摘要：
- 第一版闭环：输入素材 -> 分析素材和写作方向 -> 生成真实内容包 -> 多平台成品预览 -> 修改文案/封面 -> 生成本地发布包 -> 技术台深度审稿。
- 产品台继续保持三栏结构，不把 raw JSON、artifact refs、history/diff/rollback/audit 长期摊在主界面。
- 技术台继续保留 artifact、history、diff、rollback、audit、claim review、pre_publish_gate 和 provider smoke test。
- `FINAL_DEMO_CHECKLIST.md` 已重写为干净中文，包含本地启动、演示地址、产品台/技术台验收、推荐演示顺序和不能夸大的边界。
- 文档统一强调：真实平台发布未接入，本地发布包不等于真实发布，事实确认仍需人工判断，默认普通 workflow 不自动扣费。

后续建议：
- 产品继续打磨时优先做真实搜索和事实来源增强、发布包复制面板、数据库化审计和权限。
- 真实平台发布放到最后单独做，不和当前本地发布包混在一起。

## Task Package 30: V1 稳定运行与自用交付包

状态：
```text
已完成第一版自用收口。本地启动、健康检查和发布包人工复制面板已经补齐。
```

结果摘要：
- 新增 `scripts/guga_start_local.ps1`，用于启动本地后端和前端；默认后端 `8201`、前端 `3000`，发现端口已监听时保留现有进程。
- 新增 `scripts/guga_local_check.ps1`，用于检查后端健康接口、产品台和技术台是否可达。
- 产品台「发布包」tab 不再只是状态列表，而是“本地发布就绪包”交付面板：
  - 按平台展示标题、正文、摘要、标签、Thread、封面路径。
  - 字段级提供复制按钮。
  - 有真实封面静态地址时展示缩略图。
  - 明确说明需要人工复制使用，不登录平台、不自动发布。
- `FINAL_DEMO_CHECKLIST.md` 恢复为干净中文，并加入启动脚本、健康检查脚本和本地发布包复制面板验收项。

边界：
- 这一步没有新增真实平台发布。
- 这一步没有触发真实 Sonnet 或生图调用。
- 发布包仍然是 `manual_copy_ready / not_published`，用于人工搬运或后续平台适配器开发。

后续建议：
- 下一阶段优先做生产级底座：真实搜索/引用增强、数据库化审计、任务列表和项目空间，而不是继续把真实发布混进当前本地包。



## Task Package 31: 本地任务历史与快速恢复

状态：
```text
已完成。产品台左侧已经能展示最近任务，并支持点击恢复已有 workflow。
```

结果摘要：
- `/api/v1/guga-workflow/list` 返回更适合产品侧展示的标题、摘要、时间、内容计数和发布包状态。
- `/guga-os-preview` 左侧展示最近 4 条 workflow，用户不需要记住 thread_id。
- 点击任务卡片会恢复对应 `/state/{thread_id}`，并把右侧结果预览带回已有内容。
- 该能力只读取本地 workflow state 和 artifact refs，不触发真实模型或真实发布。

后续建议：
- 如果进入多人或长期自用阶段，再把当前内存/文件态任务列表升级为 SQLite/Postgres 项目空间。

## Task Package 32: 前端构建卫生与 Tailwind CDN 警告清理

状态：
```text
已完成。前端不再依赖 Tailwind CDN，生产环境 warning 已清理。
```

结果摘要：
- `frontend/index.html` 移除 `cdn.tailwindcss.com`。
- 新增本地 Tailwind/PostCSS 配置，构建时生成 utility CSS。
- `npm.cmd run build` 已通过。
- 浏览器验证产品台和技术台无 console error、无 failed request。

边界：
- 本任务没有新增产品功能。
- 本任务没有调用 Sonnet、生图模型或真实平台发布。

## Task Package 33: 产品台视觉与信息密度二次收口

状态：
```text
已完成。产品台首屏更偏向结果预览，左侧和中间区域的信息密度已压缩。
```

结果摘要：
- `/guga-os-preview` 保留左中右三栏，但右侧生成结果预览区更宽。
- 左侧任务进度和最近任务卡片改为更紧凑的产品化展示。
- 中间输入框和按钮区域减少占高，按钮排列更稳定。
- 最近任务标题不再直接展示机器 ID，避免用户看到难以理解的 `thread_id` 或 demo 文件名。

边界：
- 本任务只做产品台视觉和信息密度收口。
- 本任务没有触发真实 Sonnet、生图模型或真实平台发布。

后续建议：
- 若继续产品化，下一阶段应优先做真实搜索/引用增强、数据库化项目空间和长期任务管理，而不是继续堆按钮。

## Task Package 34: 模型搜索能力边界确认与产品提示收口

状态：
```text
已完成。暂不做自研搜索系统，先把模型能力和可审计来源的边界讲清楚。
```

结果摘要：
- Provider status 增加 `search_capability`，明确当前没有声明 web search tool，也没有标准化 citation metadata。
- 产品台显示“事实来源仍需人工确认”，避免用户把模型回答理解成自动查证。
- 技术台显示 `Auditable search / citations = not enabled`，便于面试时解释边界。

边界：
- 不新增搜索接口。
- 不调用真实模型。
- 不接真实发布。
- 事实风险仍由 research bundle、claim review、pre_publish_gate 和人工确认共同治理。

后续建议：
- 只有当产品真的需要“可追溯引用”时，再单独做真实搜索/引用增强；到那时应要求来源落入 research bundle，而不是只依赖模型内部搜索。

## Task Package 35: 本地项目库与任务管理产品化

状态：
```text
已完成。产品台左侧已从“最近任务”升级为可长期使用的本地任务库。
```

结果摘要：
- 本地任务库支持搜索、状态筛选、打开、改名、复制、归档/取消归档和软删除。
- 后端 workflow list 返回 `is_archived`、`is_deleted`、`project_status`、`source_thread_id`，前端不再只能展示最近 4 条任务。
- 新增任务 metadata 操作 API，所有操作只更新本地 workflow state，不触发 Sonnet、生图模型或真实发布。
- 复制任务复用现有 artifact refs，并记录 `duplicated_from/source_thread_id`；软删除默认隐藏任务，不物理删除 artifact。

后续建议：
- 如果开始长期自用，应把当前内存/文件态任务索引升级为 SQLite/Postgres 项目空间，补稳定持久化、标签、批量操作和跨设备备份。
- 真实平台发布仍应作为单独大任务处理，不和本地任务库混在一起。

## Task Package 36: 本地任务库持久化与重启恢复

状态：
```text
已完成。后端重启后，本地任务库可以从本地 JSON 索引恢复任务列表和 workflow state。
```

结果摘要：
- 新增本地任务库索引：`static/guga_artifacts/.task_library/workflows.json`。
- `/list` 会合并内存线程索引和持久化索引，不再只依赖当前后端进程。
- `/state/{thread_id}` 在 LangGraph 内存 state 为空时，会从本地索引恢复 task_id、status、artifact refs、next_nodes 和 interrupt_info。
- start、demo seed、真实长文、真实内容包、发布包重建、任务 metadata 操作都会写入本地 state 快照。
- 空 state 不会覆盖有效快照，避免重启后把任务恢复成 unknown/空任务。

后续建议：
- 如果继续长期自用，下一步可以把 JSON 索引升级为 SQLite/Postgres 项目空间，补用户空间、标签、批量管理、备份和迁移。
- 真实平台发布仍保持单独大任务，不应混入本地任务库持久化补丁。

## Task Package 37: 本地任务库健康检查与备份导出

状态：
```text
已完成。产品台可以看到本地任务库索引状态，并能手动创建本地 JSON 备份。
```

结果摘要：
- 新增 `GET /api/v1/guga-workflow/task-library/status`，用于检查本地任务库索引是否存在、是否可读、任务数量和索引大小。
- 新增 `POST /api/v1/guga-workflow/task-library/backup`，把 `workflows.json` 复制到 `.task_library/backups/`。
- 产品台本地任务库头部新增健康提示和“备份”按钮，备份成功后显示本地相对路径。
- 健康检查和备份不调用真实模型、不调用图片模型、不发布平台。

后续建议：
- 当前备份只覆盖任务索引，不覆盖每个任务引用的 artifact 文件；如果要做完整迁移包，应再做“任务索引 + artifact 文件夹”的打包导出。
- 如果任务量继续增加，应升级为 SQLite/Postgres，而不是继续堆 JSON 文件逻辑。

## Task Package 38: 完整本地项目导出包

状态：
```text
已完成。单条本地任务可以导出为 ZIP，包含 workflow state、manifest、README 和引用到的本地 artifact 文件。
```

结果摘要：
- 新增 `POST /api/v1/guga-workflow/task/{thread_id}/export`。
- 产品台任务卡片新增“导出”按钮。
- 导出包位于 `static/guga_artifacts/.exports/`。
- ZIP 内包含 `workflow_state.json`、`export_manifest.json`、`README.md` 和 `artifacts/` 文件。
- 只打包 artifact root / static root 内的文件；外部临时图片路径会被记录为 skipped，不会被强行读取。

后续建议：
- 如果要做真正的“导入项目包”，需要再实现导入校验、任务 ID 冲突处理和 artifact ref 重写。
- 如果要跨机器长期使用，仍建议升级为数据库项目空间，而不是长期依赖 ZIP 手工迁移。

## Task Package 39: 产品台低频入口收纳

状态：
```text
已完成。产品台左侧任务库已隐藏导出/备份等低频维护入口，日常创作界面更聚焦。
```

结果摘要：
- 产品台任务库头部只保留“刷新”。
- 任务卡片默认只露出“改名”和“更多”。
- “复制 / 归档 / 删除”收进“更多”展开区。
- “导出”和“备份”不再出现在产品台日常界面。
- 后端导出/备份能力保留，后续可转移到技术台或维护页。

后续建议：
- 下一步应优先验收“修改当前文案 / 修改封面图片”这条真实自用路径，而不是继续增加任务库维护按钮。

## Task Package 40: 产品台信息架构收口

状态：
```text
已完成。产品台默认收起技术诊断细节，只保留创作主路径和可展开的系统状态摘要。
```

结果摘要：
- `/guga-os-preview` 左侧默认只保留任务进度、本地任务库和一条系统状态摘要。
- Provider 详情、事实来源边界和候选/平台/发布包计数收进“系统状态 -> 查看”。
- 默认文案强调“不会自动扣费 / 明确确认真实生成才调用模型”，避免把产品台做成技术排查面板。
- 技术台仍保留 artifact、audit、history、diff、rollback、claim review、pre_publish_gate、provider smoke test 等深度能力。

后续建议：
- 后续产品化重点应放在真实自用的内容修改体验：文案局部重写、封面重生图、版本对比和人工复制发布清单，而不是继续堆左侧状态卡。

## Task Package 41: 修改链路稳定性验收

状态：
```text
已完成。产品台右侧反馈面板已验证文案修改和封面图片修改的入口状态、确认边界和后端保护。
```

结果摘要：
- 主稿/平台文案 tab 下，输入修改建议后可以点击“修改当前文案”；该动作会要求确认额度，并只修订当前 tab 对应 artifact。
- 有封面方案时，文案 tab 也可以直接选择平台并点击“修改封面图片”；该动作会要求确认额度，并只重生所选平台 1 张封面图。
- 封面 tab 下，“修改当前文案”禁用，“修改封面图片”启用，避免用户误以为会改文章正文。
- 后端测试确认：文案修改失败不会覆盖原文，不泄露 key；封面重生图必须确认成本，并只记录单个平台 1 张生成资产。

后续建议：
- 下一步如果继续打磨，应做“修改前后对比”产品化：让用户在产品台看到改前/改后差异，并可选择保留新版或回退。

## Task Package 42: 修改前后对比与回退体验

状态：
```text
已完成。产品台右侧反馈区可以查看当前文案的历史版本、差异预览，并在确认后回退。
```

结果摘要：
- 产品台“当前结果反馈”下新增“修改记录”面板。
- 主稿和平台文案 tab 会自动按当前 artifact ref 读取最近历史版本。
- 选择历史版本后，会显示与当前版本的差异片段。
- “回退到这版”需要用户二次确认，回退后刷新当前内容，并继续写入 history/audit。
- 技术台仍保留完整 artifact、history、diff、rollback、audit 能力；产品台只做轻量版本回看和回退。

后续建议：
- 下一步如果继续打磨，应优先做“文案局部选择修改”：让用户选中某一段后只改这一段，而不是总是重写整篇或整个平台稿。

## Task Package 43: 最终稳定演示案例与文档乱码修复

状态：
```text
已完成。最终演示清单已重写为干净中文，稳定演示案例的推荐使用方式和边界已明确。
```

结果摘要：
- `FINAL_DEMO_CHECKLIST.md` 已重写为干净 UTF-8 中文，不再保留历史乱码段落。
- 最终演示推荐优先使用产品台「载入演示案例」，用固定 demo seed 展示产品闭环。
- 稳定演示案例会创建真实本地 workflow state 和 artifact 文件，但不调用 Sonnet、不调用 GPT Image 2 / LCONAI、不登录平台、不真实发布。
- 最终清单补齐产品台、技术台、本地发布包、修改记录、真实模型费用边界和不能夸大的说法。

后续建议：
- 目前不建议继续加新功能。下一步如果要做，应先做一次完整自用试跑，然后只针对真实使用中卡住的点修小问题。
