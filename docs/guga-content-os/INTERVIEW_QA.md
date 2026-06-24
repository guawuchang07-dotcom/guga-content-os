# AI 自媒体运营工作台 Interview Q&A

Updated: 2026-06-22

这份问答用于面试准备。回答策略是：先讲白话价值，再补专业名词，不夸大当前能力。

## 1. 这个项目一句话是什么？

这是一个 AI 自媒体运营工作台，可以把一段长素材生成主稿、多平台草稿、封面方案和本地发布包，并保留人工审核、历史版本对比和回滚能力。

专业说法是：FastAPI + Vue + LangGraph 的可恢复内容工作流系统，生成物文件（artifact）独立落盘，人工审核点（interrupt）控制关键节点。

## 2. 它和普通文案生成脚本有什么区别？

普通脚本一般是一次性执行：输入、生成、结束。这个项目是工作流系统：

- 有明确节点和状态。
- 可以在选题、内容、发布包处暂停。
- 人工审核后可以继续执行。
- 生成物可以查看、编辑、历史对比和回滚。
- 最终只生成本地发布包，不直接自动发布。

所以它解决的是内容生产流程问题，不只是 prompt 问题。

## 3. 为什么用 LangGraph？

因为这个流程需要暂停、继续和恢复。LangGraph 适合把长流程拆成节点，并在关键节点加人工审核点（interrupt）。比如选题生成后先暂停，人选择选题后再继续写稿；内容审核通过后再继续生成封面和发布包。

## 4. 为什么不直接写一个 FastAPI 函数串起来？

一个函数串起来也能跑 demo，但后续会遇到问题：

- 中间失败不好恢复。
- 人工审核要自己硬编码状态机。
- 流程节点不够清晰。
- 后续扩展重试、分支、暂停继续会越来越乱。

LangGraph 让这些节点和状态更显式。

## 5. 为什么要保留人工审核？

因为内容发布有品牌风险和事实风险。AI 可以辅助生成，但选题是否值得做、事实是否可靠、语气是否合适、是否能发布，都需要人判断。这个项目保留人工审核，是为了让系统更像真实内容团队，而不是盲目全自动。

## 6. 为什么不直接自动发布到平台？

真实发布是强副作用。只要误发、重复发、账号被风控，后果就很难回滚。所以当前阶段只生成本地发布包，让人审核后再决定是否接真实发布适配器。

面试时可以强调：我没有把“生成发布包”说成“已经真实发布”。

## 7. 为什么把正文和 JSON 保存成 artifact？

因为主稿、平台草稿、质量报告、视觉计划和发布包都可能很长，也经常需要人工修改。把它们保存成生成物文件（artifact）有几个好处：

- 工作流状态更轻。
- 产物可以单独查看和编辑。
- 保存前可以做历史快照。
- 可以对比差异（diff）。
- 可以回滚（rollback）。

状态里只保存 ref，更适合可恢复流程。

## 8. artifact 写回安全吗？

当前安全边界是清楚的：

- 只允许 `artifact://` 引用。
- 文件必须解析到 `static/guga_artifacts` 目录内。
- 只允许写 `.md`、`.txt`、`.json`。
- 不允许写图片、`.py`、`.env` 或越界路径。
- JSON 保存前会校验合法性。
- publish package manifest 有必需字段校验。
- 写入前会创建 `.history` 备份。

后续多用户场景还应该把 artifact ref 和 user/thread 做更强绑定。

## 9. 质量报告现在能做什么？

当前质量报告能把技术字段转成普通人能看懂的卡片，包括：

- 总体状态。
- AI 腔风险。
- 禁用词风险。
- Hook 是否合格。
- CTA 是否合格。
- 事实待核查数量。
- 长句和可读性风险。

它的定位不是替代人工审稿，而是把最该看的风险提前标出来。

## 10. 当前有没有接真实 Claude/Sonnet？

已经接了最小真实样本路径，但不是大规模真实生成。项目会读取环境变量 `GUGA_CLAUDE_BASE_URL / GUGA_CLAUDE_MODEL / GUGA_CLAUDE_API_KEY`；普通 workflow 默认不自动调用真实写稿 provider，除非显式打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`。没有配置时继续走 placeholder，并在页面和 artifact metadata 里说明未配置真实写稿模型。

Task Package 13 后，技术台还提供手动 smoke test：只有用户点击并确认“可能消耗额度”后，才会调用一次写稿 provider。没有 key 时返回 skipped 和缺失变量名，不显示 key。

Task Package 16 做过一次受控普通 workflow 真实调用演示：Sonnet 写稿只尝试 1 次，使用 `claude-sonnet-4-6`，但上游返回 `Server disconnected without sending a response.`，所以没有拿到真实正文、response_id 或 usage。这个结果应该讲成“真实调用边界已跑到上游，但当前还要排查断连”，不能讲成 Sonnet 写稿已经稳定成功。

Task Package 17 已经把这个问题收敛到 writer smoke test 层修复：最小 HTTP 直连确认 `https://how88.top/v1/chat/completions` 可用，provider 增加 `stream=false`、`Connection: close`、禁用 keep-alive 和结构化错误；技术台 writer smoke test 已成功返回一段中文正文、response_id 和 usage。注意：Task 17 验证的是“Sonnet 连通性”，普通 workflow 默认仍关闭真实调用，避免自动扣费。

Task Package 18 又做了普通 workflow 的最小验证：临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true` 后，从普通产品 workflow 的 `start -> select_topic` 跑到内容审核节点，Sonnet 主稿真实调用 1 次成功。主稿 artifact metadata 记录 `provider_mode=real`、`model=claude-sonnet-4-6`、`response_id=chatcmpl-mqlre2k0vi4583`、`elapsed_ms=33802`、`total_tokens=8685`。验证完成后开关已经恢复 `false`，所以默认不自动扣费。

Task Package 20 为了改善演示体验，新增了“生成真实长文”单次入口。它不要求打开全局 workflow 真实调用开关；用户在产品台点击按钮并确认可能消耗额度后，后端只允许本次请求调用 Sonnet 1 次生成主稿。这个入口不会调用图片模型，也不会真实发布。成功时右侧主稿区直接展示真实长文，并显示 model、response_id、usage 和耗时；如果返回 placeholder，会按失败处理。

## 11. 当前有没有接真实图片模型？

已经接了最小真实样本路径，但默认控制成本。项目会读取 `LCONAI_BASE_URL / LCONAI_API_KEY / GUGA_IMAGE_MODEL`；普通 workflow 默认不自动生图，只有显式打开 workflow 真实 provider 开关或在技术台手动 smoke test 时才会尝试真实调用。没有配置时继续生成封面方案，图片资产显示 skipped。

图片 smoke test 同样只在技术台手动触发，并且需要二次确认。未配置时只显示 skipped，不生成图片、不消耗额度。

Task Package 16 先验证过 1 张小红书封面样本；Task Package 22 又把它升级成四平台封面样张，模型仍是 `gpt-image-2`，覆盖小红书、公众号、抖音图文、X/Twitter。为了避免误扣费，仍然需要用户在真实入口里确认额度。

## 12. 当前有没有真实发布？

没有。当前只生成本地 publish package，不连接真实小红书、公众号、抖音或 X/Twitter。发布包通过只是记录本地审核结果，不代表真实发布。

Task Package 30 后，产品台的发布包页更接近实际自用：它会把每个平台要复制的标题、正文、标签、Thread 和封面路径整理出来，并提供复制按钮。这个动作只是复制到剪贴板，不会登录平台账号，也不会向任何平台发送发布请求。

## 13. research bundle 是真实检索吗？

现在它已经不是纯占位。当前 research bundle 会从用户输入里识别 URL 和长文本来源片段，抓取普通网页的标题、描述和正文片段，并用规则抽取数字、日期、模型名、公司名和判断性说法，标成初步事实和待人工核查事实。

但它还不是完整事实认证：没有接真实搜索 API，没有做跨来源一致性检查，也不会自动判断事实真假。面试时可以说“已经有资料整理、来源提示和事实风险提示的最小闭环”，不要说成“事实已经全自动验证”。

## 14. claim 审核现在能做什么？

claim 可以理解成“文章里可能需要确认的一条事实说法”。现在技术台打开 `research_bundle_ref` 后，可以逐条把 claim 标成：

- `pending`：待确认。
- `confirmed`：已确认。
- `disputed`：有争议。
- `removed`：已移除。

每次修改都可以写审核备注；如果移除，还可以写移除原因。保存后系统会记录审核人、审核时间、旧状态、新状态，并写入审计日志。

## 15. “人工确认”是不是代表绝对真实？

不是。这个项目不会把“人工已确认”说成“绝对真实”。更准确的表达是：系统拆出了事实点，人基于自己掌握的资料做了审核标记，并留下了备注和审计记录。

这比“让模型直接判断真假”更稳妥，因为它把 AI 的能力和人的责任分开了：AI 帮忙发现风险，人负责确认发布前能否接受。

## 16. 来源可信度现在怎么做？

当前做的是来源类型和可信度提示，不是权威真伪判定。系统会给来源补充类似这样的分类：

- 官方文档。
- 公司公告。
- 媒体报道。
- 博客或社区。
- 用户粘贴内容。
- 已抓取网页。
- 抓取失败。

比如官方文档通常更可靠，用户粘贴内容需要人工确认，抓取失败不能作为事实依据。这个设计的重点是提醒审稿人优先看哪里，不是替人下最终结论。

## 17. claim 修改会进入审计日志吗？

会。每次 claim 状态修改都会记录一条 `claim_review_update`，包括：

- 哪条 claim 被改了。
- 旧状态和新状态是什么。
- 审核人是谁。
- 审核备注是什么。
- 修改前后的 artifact 版本是什么。

所以系统能回答“谁在什么时候把哪条事实改成了已确认或有争议，理由是什么”。

## 18. 产品台和技术台为什么分开？

因为面试官和内容运营更关心结果：生成了什么、各平台有什么不同、哪里需要审核。开发者更关心状态、ref、history、diff、rollback、audit 和 claim review。

所以：

- `/guga-os-preview` 是产品展示页，只展示白话事实确认摘要。
- `/guga-os-technical` 是技术审稿页，可以看 claim 列表、来源列表、artifact、history、diff、rollback 和审计时间线。

这让展示更清楚，也避免把技术字段堆在主界面里。

## 19. 这个项目最有工程含量的地方是什么？

不是 prompt，而是工作流和产物治理：

- 可恢复流程（LangGraph）。
- 人工审核点（interrupt）。
- 生成物文件（artifact）。
- 历史版本对比（diff）。
- 一键回滚（rollback）。
- 审计日志（audit log）。
- claim 人工确认和来源可信度提示。
- 本地发布包边界。
- 产品台和技术台分层。

## 20. 如果让你继续做，下一步是什么？

我会按风险顺序推进：

1. 接真实搜索和引用来源，补跨来源一致性检查。
2. 把本地审计日志、claim review、pre-publish gate 和 artifact metadata 迁移到生产级数据库。
3. 扩大真实 Claude/Sonnet 样本评估。
4. 扩大真实图片 provider 样本评估。
5. 最后再接真实平台发布适配器，并处理幂等、重试和风控。

## 21. 发布前事实闸门是什么？

发布前事实闸门是最终审核前的一层规则检查。它不会自动判断真假，而是检查系统已经记录下来的人工审核状态：

- 如果还有 `disputed` 有争议事实，最终发布包通过会被拦下。
- 如果有 `pending` 待确认事实，页面会提示 review，建议先人工确认。
- 如果某条 claim 已经被标成 `removed`，但原文或平台草稿里还残留这句话，也会被拦截。
- 如果没有抽出任何 claim，不会默认通过，而是提示需要人工留意。

它的价值是把“事实风险提示”变成发布前规则，避免有争议事实被静默带进发布包。

## 22. 怎么控制模型成本？

不是所有节点都用最贵模型。可以分层：

- 规则脚本做禁用词、句长、结构检查。
- 规则和低成本模型做分类、标签、摘要和初步事实抽取。
- Claude/Sonnet 只负责长文和关键改写。
- 图片模型只在封面方案通过后调用。

当前系统已经把 provider 边界拆开，后续可以按成本替换。

Task Package 12 后，真实 provider 最小样本能力已经按成本拆到独立 provider 层；普通 workflow 默认不自动调用，需要显式打开开关才会在 workflow 内试跑。

Task Package 13 又加了一层手动 smoke test 边界：页面加载、启动 workflow、普通 resume、载入稳定 demo 默认都不会自动调用 provider；只有技术台按钮确认后才会调用一次。接口也要求 `confirm_cost=true`，否则直接拒绝。

Task Package 15 进一步把“provider 是否配置”和“普通 workflow 是否允许真实调用”拆开显示。Task Package 16 验证完成后已经把 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED` 恢复为 `false`，所以当前普通 workflow 默认不会自动扣费。

Task Package 17 没有打开普通 workflow 开关，只跑了 writer smoke test。当前默认成本边界仍是：页面加载、demo seed、普通 start/resume 都不会自动调用真实 Sonnet。

Task Package 20 额外增加了一个单次请求级入口：`/api/v1/guga-workflow/start-real-article`。它仍然需要用户二次确认 `confirm_cost=true`，最多只调用 Sonnet 1 次，不调用图片模型，不真实发布。这样既能现场看到真实长文，又不需要把普通 workflow 长期开成自动扣费模式。

## 23. 怎么避免 AI 胡说？

当前做法不是假装 AI 自动判定事实，而是把风险显式暴露出来：

- research bundle 整理用户输入、URL 和来源片段。
- 每个事实 claim 绑定来源或来源标签。
- 质量报告标出待确认、有争议、抓取失败和高风险来源。
- 技术台支持人工把 claim 标成已确认、有争议或已移除。
- 审计日志记录每次事实状态修改。

这也是为什么当前不直接自动发布。

## 24. 这个项目能上线吗？

当前更准确的状态是本地可演示 MVP，还不是生产上线版。它已经验证了核心链路，但上线前还需要：

- 真实认证和权限。
- 生产级数据库。
- provider 密钥管理。
- 真实搜索和更强事实核查。
- 真实发布适配器。
- 更强的多用户 artifact 权限。
- 跨任务审计查询和更完整的权限审计。

## 25. 稳定演示案例是不是 mock？

不是纯前端 mock。点击“载入演示案例”会通过后端 `POST /api/v1/guga-workflow/demo/seed` 创建一条真实的本地 Guga workflow state，并写入真实 artifact 文件、publish package manifest、审计日志和版本标签。

但它也不是实时生产链路：demo source 是内置演示资料，不抓实时网页；写稿和图片不调用真实模型 key；publish package 是本地审核包，不代表真实发布。它的作用是保证面试现场稳定展示工作流、artifact、claim review、pre-publish gate 和 skipped asset 边界。

## 26. 你在项目里负责什么？

可以这样回答：

我负责把内容自动化能力从脚本形态整理成一个可演示的工作流产品，包括后端 Guga workflow、artifact API、前端产品台和技术台、质量报告展示、资料研究和事实风险、claim 人工审核、发布前事实闸门、审计日志、版本历史、diff、rollback、稳定演示包，以及真实 provider 的最小样本路径。我也刻意保留了当前边界：真实模型只做受控小样本，真实发布还没接，不把 placeholder/skipped 夸大成真实生产能力。

## 27. 面试官应该从哪里看这个项目？

建议从简历网站进入：

```text
http://127.0.0.1:3001/resume
```

在项目经历里点击“AI 自媒体运营工作台”的独立详情页：

```text
http://127.0.0.1:3001/projects/ai-content-ops
```

这个详情页会先用白话说明项目价值，再展示系统流程、真实验证证据、技术亮点、当前边界和截图。讲完详情页后，再打开产品台 `/guga-os-preview` 看真实工作台，最后打开技术台 `/guga-os-technical` 看 artifact metadata、history/diff/rollback、audit 和 provider 状态。

## 28. 项目详情页会不会夸大真实能力？

不会。详情页明确写了当前边界：

- 平台草稿仍有 placeholder/fallback。
- 本地 publish package 不代表真实发布。
- 事实闸门不是自动判断真假。
- 默认不自动调用真实模型，避免误扣费。
- Task 18 证明普通 workflow 真实调用 Sonnet 1 次生成主稿；Task 22 证明 GPT Image 2 / LCONAI 已能按四个平台比例生成封面样张。


## Task Package 18 补充：普通 workflow 是否真的跑通过 Sonnet？

跑通过一次最小样本。Task Package 18 临时打开 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=true`，从普通产品 workflow 的 `start -> select_topic` 跑到内容审核节点，Sonnet 主稿真实调用 1 次成功。主稿 artifact 是 `artifact://e90c7260-6313-4ffe-b7b1-f8e320525c47/012_sonnet_final_article.md`，metadata 里有 `provider_mode=real`、`model=claude-sonnet-4-6`、`response_id=chatcmpl-mqlre2k0vi4583`、`elapsed_ms=33802`、`total_tokens=8685`。

但不要夸大：这只是 1 次普通 workflow 主稿验证，不是批量生产评估；平台草稿仍是 placeholder；本任务没有运行图片调用；真实平台发布仍没有接入。验证完成后 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false`，当前普通 workflow 默认不自动调用真实 provider。

## Task Package 20 补充：为什么又加“生成真实长文”按钮？

因为面试和作品集演示里，用户不应该先理解“选题中断、采用推荐选题、全局真实 provider 开关、placeholder”这些内部机制，才看到一篇真实长文。Task Package 20 新增了一个更直接的受控入口：输入素材，点击“生成真实长文”，确认额度后只调用 Sonnet 1 次，右侧主稿区直接显示文章。

边界仍然清楚：默认 `GUGA_WORKFLOW_REAL_PROVIDER_ENABLED=false` 不变；普通 workflow 不会自动扣费；这个按钮不调用图片模型、不接真实平台发布，也不会把 placeholder 冒充成真实长文。

## Task Package 21 补充：现在能生成真实三平台内容包了吗？

能，已经完成一次受控验证。产品台新增“生成真实内容包”入口，用户确认额度后，后端会生成主稿、小红书、公众号和 X/Twitter 三份真实 Sonnet 输出，并调用 GPT Image 2 / LCONAI 生成四个平台封面样张。

这次真实验证里，Sonnet 调用了 4 次，分别用于主稿和三平台版本；GPT Image 2 / LCONAI 调用了 1 次，生成本地封面图。所有正文 artifact metadata 都记录了 `provider_mode=real`、model、response_id、usage 和 elapsed_ms。

但边界也要讲清楚：生成的是本地发布就绪包（manual copy ready），不是自动发布。系统没有登录小红书、公众号或 X/Twitter，也没有向任何平台发送发布请求。平台内容需要人工复制，或者后续单独做发布适配器。

## Task Package 22 补充：封面为什么从 1 张升级到 4 张？

因为不同平台封面比例和阅读场景不一样。小红书适合 `3:4` 竖图，公众号适合 `2.35:1` 横幅，抖音图文适合 `9:16`，X/Twitter 适合 `16:9`。之前只生成 1 张小红书样本，不能证明多平台视觉适配能力。

Task Package 22 的修复不是本地贴字，而是继续坚持纯提示词生图。系统现在会为每个平台生成 `text_pack`，明确要求模型原生渲染哪些文字；同时 prompt 会写清用途、比例、风格模板、构图、主体、文字规则和避坑项。

已验证结果：GPT Image 2 / LCONAI 成功生成小红书、公众号、抖音图文、X/Twitter 四张样张。边界仍然要讲清楚：图片文字需要人工目检；偶发上游断连会被记录为失败或 skipped；本地发布包不代表真实发布。

## Task Package 21 后，是否还需要平台账号？

不需要。Task Package 21 的目标是“生成真实内容包”和“生成本地可复制发布包”，不是自动发布。因此本任务不需要用户登录平台账号，也不需要提供平台 Cookie、OAuth 或发布 API。

如果以后要做真实平台发布，那会是单独任务：需要账号授权、二次确认、幂等处理、失败重试和撤回/回滚策略。当前项目仍明确保持“未真实发布”的安全边界。

## Task Package 23 后，Agent 现在真的能对话修改了吗？

能做第一版受控闭环，但不是无限自主 Agent。当前实现是“提示词约束 + 当前 artifact 上下文”：

- 生成前，Agent 先读用户素材并输出理解总结：核心观点、推荐角度、平台策略、封面方向、事实风险。
- 生成后，用户可以在右侧当前 tab 下面写反馈，比如“公众号写深一点”“小红书标题别太夸张”“封面更专业”。
- 文本修订会读取当前 artifact 内容、平台规则和用户反馈，用户确认后调用 Sonnet 输出完整修订版。
- 修订成功后写入 `.history` 和审计日志，可以 diff 和 rollback。
- 封面反馈默认只修 prompt，不调用图片模型；如果用户勾选重生图，才确认后只生成当前平台 1 张封面。

边界也要讲清楚：封面反馈当前没有视觉理解模型读取旧图像像素，系统只是基于 prompt、`text_pack`、metadata 和用户反馈改方案；修订内容仍需要人工确认事实，不代表自动事实验证。

## Task Package 25 后，“分析素材和写作方向”存在的意义是什么？

它不是写正文，而是生成前的创作方案步骤。用户把长素材粘进来后，系统先用白话说明：

- 这段素材的核心观点是什么。
- 推荐从哪个角度写。
- 主稿可以怎么组织。
- 各个平台应该怎么分发。
- 封面大概走什么方向。
- 哪些事实说法发布前要人工确认。

这样用户不用直接赌一次完整生成结果。先看方向，觉得方向对，再点击「按这个方向生成内容包」。如果方向不对，可以先改输入或补充要求，避免浪费真实模型调用。

边界也要说明：创作方案不是事实认证，不代表正文已经生成，也不会调用图片模型或真实发布。

## Task Package 29 后，第一版产品闭环完成到什么程度？

第一版闭环已经覆盖从输入到本地交付的主流程：

```text
输入素材 -> 分析素材和写作方向 -> 生成真实内容包 -> 多平台成品预览 -> 修改文案/封面 -> 生成本地发布包 -> 技术台深度审稿
```

产品台负责让普通用户看懂结果：主稿、小红书、公众号、抖音图文、X/Twitter、封面和发布包。技术台负责深度审稿：artifact、history、diff、rollback、audit、claim review、pre_publish_gate 和 provider smoke test。

仍然不能夸大：

- 本地发布包不等于真实发布。
- 没有登录小红书、公众号、抖音或 X/Twitter。
- 事实确认仍需要人工判断。
- 默认普通 workflow 不自动扣费。
- 真实 provider 调用必须由用户明确点击并确认。


## Task Package 31 后，为什么要做“最近任务”？

因为真实使用时用户不会记住 thread_id。现在产品台左侧会列出最近 workflow，显示标题、摘要、状态和内容数量。点击某条任务后，系统会恢复已有 workflow state 和右侧预览。

这不是重新生成，也不会调用 Sonnet、生图模型或真实发布平台；它只是把本地已有任务找回来。

## Task Package 32 后，为什么要移除 Tailwind CDN？

因为 CDN 版 Tailwind 会在浏览器里提示“不建议生产环境使用”。Task Package 32 已改成本地 Tailwind/PostCSS 构建，页面样式仍由构建产物提供，浏览器控制台不再出现这条生产环境 warning。

## Task Package 33 后，产品台主要改了什么？

Task Package 33 没有加新功能，主要做产品体验收口：右侧生成结果预览变宽，左侧任务进度和最近任务变紧凑，中间输入区少占首屏空间。这样用户进入产品台后，注意力更容易落在“已经生成了什么”和“下一步怎么改”上。

同时，最近任务不再直接显示 UUID、`thread_id` 或 `demo_content_ops_*` 这种机器 ID，而是显示更容易理解的任务名称。这个改动不触发 Sonnet、不触发生图，也不真实发布，只是让产品台更像普通用户能用的工作台。

## Task Package 34 后，为什么不直接做真实搜索？

因为“模型可能知道或搜索过”不等于“系统拿到了可审计来源”。如果 provider API 没有明确返回来源链接、citation metadata，或者没有把来源写进 research bundle，产品就不能说事实已经被自动查证。

Task Package 34 的处理是先把边界讲清楚：

- Provider 已配置，只代表可以调用模型，不代表已经启用可审计联网搜索。
- 当前状态接口会返回 `search_capability`。
- 产品台提示事实来源仍需人工确认。
- 技术台显示 `Auditable search / citations` 当前没有启用。

后续如果要做真正的引用增强，应要求搜索结果、来源片段和 citation metadata 都落入 research bundle，再进入 claim review 和发布前事实闸门。

## Task Package 35 后，“本地任务库”解决了什么？

它解决的是长期自用时的任务管理问题，而不是内容生成问题。之前左侧只是最近任务，用户只能快速恢复少量 workflow。Task Package 35 后，左侧变成本地任务库：

- 可以搜索任务标题、摘要和状态。
- 可以按进行中、发布包、已归档筛选。
- 可以打开已有任务，不需要记 thread_id。
- 可以改名、复制、归档/取消归档和软删除。

边界要讲清楚：这些操作只改本地 workflow metadata，不会调用 Sonnet，不会调用图片模型，也不会发布到任何平台。复制任务只是复制 workflow state 并复用 artifact refs，不代表重新生成内容。

## Task Package 36 后，后端重启还会丢任务吗？

本地单机使用场景下，已经不会只依赖后端进程内存了。

Task Package 36 增加了本地任务库索引：`static/guga_artifacts/.task_library/workflows.json`。生成、演示案例、真实内容包、发布包重建和任务 metadata 操作都会写入 workflow state 快照。后端重启后：

- `/list` 会从本地索引恢复任务列表。
- `/state/{thread_id}` 会在内存 state 为空时恢复 task_id、status 和 artifact refs。
- 审核中的 next_nodes / interrupt_info 也会尽量保留。

边界是：这仍然是本地 JSON 索引，不是生产数据库。它适合本地自用和演示；如果要多人协作、云端同步、权限隔离或可靠备份，下一步应该升级为 SQLite/Postgres 项目空间。

## Task Package 37 后，本地任务库怎么知道是否正常？能备份吗？

Task Package 37 给本地任务库补了一个健康检查和手动备份入口。

产品台左侧会显示本地任务库索引状态，例如“索引正常”。后端对应接口是：

- `GET /api/v1/guga-workflow/task-library/status`
- `POST /api/v1/guga-workflow/task-library/backup`

状态接口会告诉系统：索引文件是否存在、当前用户有多少任务、归档/删除数量、索引大小和检查时间。备份接口会把 `static/guga_artifacts/.task_library/workflows.json` 复制到 `.task_library/backups/`。

边界要讲清楚：这只是备份任务库索引，不是完整项目迁移包；它不会调用 Sonnet、不会调用生图模型，也不会发布平台。如果要完整迁移，还需要把任务引用的 artifact 文件一起打包。

## Task Package 38 后，能不能把某个任务完整导出来？

可以。Task Package 38 新增了单条任务导出包。

入口：

- 产品台任务卡片里的“导出”按钮。
- 后端接口：`POST /api/v1/guga-workflow/task/{thread_id}/export`

导出的 ZIP 里包含：

- `workflow_state.json`
- `export_manifest.json`
- `README.md`
- 任务引用到的 artifact 文件
- artifact 对应的 `.meta.json`
- 可以安全解析到 `static/` 下的本地图片

边界：它不是平台发布包，也不会登录平台；它不包含 `.env` 或 API key。外部临时目录里的图片不会被越界读取，只会记录到 `skipped_files`。

## Task Package 39 后，为什么产品台隐藏了导出和备份？

因为产品台是日常创作界面，不是维护后台。导出、备份、归档、删除这些能力有价值，但不是用户每次写内容都需要看的按钮。

Task Package 39 后：

- 产品台任务库头部只保留“刷新”。
- 任务卡片默认只显示“改名”和“更多”。
- 复制、归档、删除进入“更多”。
- 导出和备份从产品台隐藏，但后端 API 没删。

边界：这不是删功能，而是做信息分层。高频创作动作留在产品台，低频维护能力以后可以放到技术台或维护页。

## Task Package 40 后，为什么产品台把模型状态和事实来源信息收起来了？

因为这些信息对排查和证明很重要，但不是用户每天写内容时最先需要看的东西。

Task Package 40 后：

- 产品台左侧默认只显示任务进度、本地任务库和一条“系统状态”摘要。
- “系统状态”会用白话说明当前是否会自动扣费。
- 点击“查看”后，仍能看到 Provider 详情、事实来源边界和生成计数。
- 技术台继续保留完整的 artifact、audit、provider、claim review、pre_publish_gate。

边界：这不是隐藏风险，也不是删除能力，而是把产品台和技术台分工拉清楚。产品台先保证创作顺畅，技术台负责审计和排查。

## Task Package 41 后，用户写修改建议时会同时改文章和封面吗？

不会。系统把两条修改路径拆开了：

- 点“修改当前文案”：只修改当前打开的主稿或平台文案。
- 点“修改封面图片”：只按反馈重生所选平台的 1 张封面图。
- 在封面 tab 下，“修改当前文案”是禁用的，避免用户误以为会改正文。
- 两个真实调用动作都会先弹确认，说明可能消耗额度。

边界：Task 41 本身只做验收，没有实际触发真实 Sonnet 或生图调用。后端测试已经覆盖失败不覆盖原文、不泄露 key、封面重生图必须确认成本。

## Task Package 42 后，文案改坏了能看到差异并回退吗？

可以。Task Package 42 把技术台已有的 history / diff / rollback 能力下沉到了产品台右侧反馈区。

现在用户打开主稿或某个平台文案时，反馈区下面会出现“修改记录”：

- 可以看到最近几个历史版本。
- 点某个历史版本后，可以看到它和当前内容的差异片段。
- 如果确认要恢复，可以点“回退到这版”。
- 回退前会二次确认，回退动作仍然写入 history 和 audit。

边界：产品台只展示轻量差异预览，完整 artifact、任意版本 diff、rollback 记录和 audit timeline 仍在技术台。Task 42 不调用 Sonnet、不调用生图模型，也不真实发布。

## Task Package 43 后，最终演示应该怎么跑最稳？

推荐优先用产品台的「载入演示案例」。

它不是纯前端 mock。点击后，后端 demo seed 会创建一条真实的本地 workflow state，并写入对应 artifact 文件、质量摘要、事实风险、本地发布包和审计信息。这样演示时可以稳定展示从内容预览到技术台审计的完整闭环。

这条演示路径的边界也很清楚：

- 不调用 Sonnet。
- 不调用 GPT Image 2 / LCONAI。
- 不登录小红书、公众号、抖音或 X/Twitter。
- 不真实发布。
- 不依赖实时网页抓取。

如果需要展示真实模型能力，可以另行点击真实生成按钮并确认额度；但最终演示默认不建议依赖实时模型调用。
