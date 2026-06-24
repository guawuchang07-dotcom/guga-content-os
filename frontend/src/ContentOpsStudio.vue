<template>
  <main class="ops-shell">
    <header class="ops-topbar">
      <div class="topbar-brand">
        <div class="brand-mark" aria-hidden="true">AI</div>
        <div>
          <h1>AI 自媒体运营工作台</h1>
          <p>输入素材，生成多平台内容包和本地发布包</p>
        </div>
      </div>
      <nav class="topbar-nav" aria-label="工作台区域">
        <button
          type="button"
          :class="{ active: leftPanelMode === 'progress' }"
          @click="showProgressPanel"
        >
          创作台
        </button>
        <button
          type="button"
          :class="{ active: leftPanelMode === 'library' }"
          @click="showTaskLibraryPanel"
        >
          历史记录
        </button>
        <a href="/guga-os-technical" target="_blank" rel="noreferrer">技术台</a>
      </nav>
      <div class="topbar-actions">
        <button type="button" class="ghost-button small" :disabled="isBusy" @click="loadDemoCase">
          {{ isLoadingDemo ? '载入中' : '演示案例' }}
        </button>
        <button type="button" class="ghost-button small" @click="showProviderDiagnostics = !showProviderDiagnostics">
          {{ showProviderDiagnostics ? '收起状态' : '模型状态' }}
        </button>
        <div class="topbar-status" aria-label="系统状态">
          <span :class="['status-dot', apiError ? 'error' : status ? 'ready' : 'idle']"></span>
          <strong>{{ apiStatusLabel }}</strong>
          <small>{{ shortThreadId }}</small>
        </div>
      </div>
    </header>

    <section v-if="apiError" class="error-banner" role="status">
      <strong>{{ apiErrorTitle }}</strong>
      <p>{{ apiError }}</p>
    </section>

    <section class="studio-grid" aria-label="AI 自媒体运营工作台">
      <aside class="progress-panel">
        <template v-if="leftPanelMode === 'progress'">
        <div class="panel-title">
          <span>任务进度</span>
          <strong>{{ status || '待开始' }}</strong>
        </div>

        <div class="system-status-toggle" aria-label="系统状态摘要">
          <div>
            <span>系统状态</span>
            <strong>{{ systemStatusBriefTitle }}</strong>
            <p>{{ systemStatusBriefText }}</p>
          </div>
          <button type="button" class="ghost-button small" @click="showProviderDiagnostics = !showProviderDiagnostics">
            {{ showProviderDiagnostics ? '收起' : '查看' }}
          </button>
        </div>

        <div v-if="showProviderDiagnostics" class="system-status-detail" aria-label="系统状态详情">
          <div :class="['provider-mode-banner', providerModeTone]" aria-label="真实模型调用状态">
            <strong>{{ providerModeTitle }}</strong>
            <p>{{ providerModeMessage }}</p>
            <small v-if="providerModeRestartHint">{{ providerModeRestartHint }}</small>
          </div>

          <div v-if="providerStatusCards.length" class="provider-summary" aria-label="真实模型状态">
            <div v-for="item in providerStatusCards" :key="item.label" :class="['provider-summary-card', item.tone]">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
              <small>{{ item.note }}</small>
            </div>
          </div>

          <div v-if="sourceAuditMessage" class="source-audit-banner" aria-label="事实来源边界">
            <strong>{{ sourceAuditTitle }}</strong>
            <p>{{ sourceAuditMessage }}</p>
          </div>

          <div class="progress-summary" aria-label="生成结果计数">
            <div>
              <span>候选选题</span>
              <strong>{{ topicCandidates.length }}</strong>
            </div>
            <div>
              <span>平台版本</span>
              <strong>{{ platformDraftCount }}</strong>
            </div>
            <div>
              <span>发布包</span>
              <strong>{{ refs.publish_package_ref ? 'ready' : 'pending' }}</strong>
            </div>
          </div>
        </div>

        <ol class="progress-list">
          <li v-for="step in taskProgress" :key="step.title" :class="step.state">
            <span class="step-marker"></span>
            <div>
              <strong>{{ step.title }}</strong>
              <p>{{ step.note }}</p>
            </div>
          </li>
        </ol>
        </template>

        <section v-else class="task-library standalone" aria-label="本地任务库">
          <div class="task-library-head">
            <div>
              <span>本地任务库</span>
              <strong>{{ taskLibraryCards.length ? `${taskLibraryCards.length} 条任务` : '暂无任务' }}</strong>
            </div>
            <div class="task-library-actions">
              <button type="button" class="ghost-button small" @click="showProgressPanel">返回进度</button>
              <button type="button" class="ghost-button small" :disabled="isBusy" @click="refreshList">刷新</button>
            </div>
          </div>
          <div v-if="taskLibraryStatusMessage" :class="['task-library-health', taskLibraryHealthTone]" aria-label="本地任务库状态">
            <span>{{ taskLibraryStatusLabel }}</span>
            <p>{{ taskLibraryStatusMessage }}</p>
          </div>
          <input
            v-model="taskSearchQuery"
            class="task-library-search"
            type="search"
            placeholder="搜索标题、摘要或状态"
            aria-label="搜索本地任务"
          />
          <div class="task-filter-tabs" role="tablist" aria-label="任务筛选">
            <button
              v-for="filter in taskStatusFilters"
              :key="filter.value"
              type="button"
              :class="{ active: taskStatusFilter === filter.value }"
              @click="taskStatusFilter = filter.value"
            >
              {{ filter.label }}
            </button>
          </div>
          <div v-if="taskLibraryCards.length" class="task-library-list">
            <article
              v-for="item in taskLibraryCards"
              :key="item.threadId"
              :class="['task-library-card', { active: item.threadId === currentThreadId, archived: item.isArchived }]"
            >
              <button
                type="button"
                class="task-card-main"
                :disabled="isBusy"
                @click="openThread(item.threadId)"
              >
                <span>{{ item.badge }}</span>
                <strong>{{ item.title }}</strong>
                <p>{{ item.summary }}</p>
                <small>{{ item.meta }}</small>
              </button>
              <div class="task-card-actions" aria-label="任务操作">
                <button type="button" :disabled="isBusy" @click="renameWorkflow(item)">改名</button>
                <button type="button" :disabled="isBusy" @click="toggleTaskMore(item.threadId)">
                  {{ expandedTaskActionId === item.threadId ? '收起' : '更多' }}
                </button>
                <template v-if="expandedTaskActionId === item.threadId">
                  <button type="button" :disabled="isBusy" @click="duplicateWorkflow(item)">复制</button>
                  <button type="button" :disabled="isBusy" @click="archiveWorkflow(item)">
                    {{ item.isArchived ? '取消归档' : '归档' }}
                  </button>
                  <button type="button" class="danger" :disabled="isBusy" @click="deleteWorkflow(item)">删除</button>
                </template>
              </div>
            </article>
          </div>
          <p v-else class="task-library-empty">{{ taskLibraryEmptyMessage }}</p>
        </section>
      </aside>

      <section class="agent-panel">
        <div class="agent-header">
          <div>
            <span>Agent 对话</span>
            <strong>把长内容变成多平台内容包</strong>
          </div>
          <button type="button" class="ghost-button" :disabled="isBusy" @click="refreshWorkspace">刷新</button>
        </div>

        <div class="agent-thread" aria-label="Agent 对话记录">
          <article v-for="message in agentMessages" :key="message.id" :class="['agent-message', message.role]">
            <span>{{ message.label }}</span>
            <p>{{ message.text }}</p>
            <div v-if="message.summary" class="understanding-card">
              <div>
                <strong>核心观点</strong>
                <p>{{ message.summary.core }}</p>
              </div>
              <div>
                <strong>改写角度</strong>
                <p>{{ message.summary.angle }}</p>
              </div>
              <div>
                <strong>已生成版本</strong>
                <ul>
                  <li v-for="item in message.summary.outputs" :key="item">{{ item }}</li>
                </ul>
              </div>
            </div>
            <div v-if="message.brief" class="agent-brief-card">
              <header class="brief-card-header">
                <div>
                  <span>创作方案</span>
                  <strong>先确认方向，再生成内容包</strong>
                </div>
                <p>这一步只分析素材和写作策略，还没有生成正文或发布到平台。</p>
              </header>
              <div>
                <strong>核心观点</strong>
                <p>{{ briefCorePoint(message.brief) }}</p>
              </div>
              <div>
                <strong>推荐写作角度</strong>
                <p>{{ briefRecommendedAngle(message.brief) }}</p>
              </div>
              <div>
                <strong>主稿结构建议</strong>
                <ol class="brief-outline">
                  <li v-for="item in briefOutlineRows(message.brief)" :key="item">{{ item }}</li>
                </ol>
              </div>
              <div class="brief-grid">
                <section>
                  <span>平台分发建议</span>
                  <p v-for="item in briefPlatformRows(message.brief)" :key="item.label">
                    <strong>{{ item.label }}</strong>{{ item.value }}
                  </p>
                </section>
                <section>
                  <span>封面方向</span>
                  <p v-for="item in briefCoverRows(message.brief)" :key="item.label">
                    <strong>{{ item.label }}</strong>{{ item.value }}
                  </p>
                </section>
              </div>
              <div v-if="briefFactRiskRows(message.brief).length" class="brief-risks">
                <span>事实风险</span>
                <p v-for="item in briefFactRiskRows(message.brief)" :key="item.claim">
                  {{ item.claim }} · {{ item.suggestion || item.reason }}
                </p>
              </div>
              <ul v-if="briefQuestionRows(message.brief).length" class="brief-questions">
                <li v-for="question in briefQuestionRows(message.brief)" :key="question">{{ question }}</li>
              </ul>
              <footer class="brief-card-actions">
                <button type="button" class="brief-confirm-button" :disabled="isBusy || !agentInput.trim()" @click="startRealContentPackageFromBrief">
                  {{ isStartingRealPackage ? '正在生成内容包...' : '按这个方向生成内容包' }}
                </button>
                <small>会复用当前素材进入真实内容包生成；不会登录平台，也不会自动发布。</small>
              </footer>
            </div>
          </article>
        </div>

        <div class="source-composer">
          <label for="source-input">输入素材</label>
          <textarea
            id="source-input"
            v-model="agentInput"
            :disabled="isBusy"
            rows="10"
            placeholder="可以直接粘贴一段素材、文章片段、来源说明，或你自己的长段想法。"
          ></textarea>
          <div class="composer-actions">
            <div class="action-choice action-choice-primary">
              <button type="button" class="brief-button" :disabled="isBusy || !agentInput.trim()" @click="buildAgentBrief">
                {{ isBuildingAgentBrief ? '正在分析素材...' : '分析素材和写作方向' }}
              </button>
              <small>先确认写作角度，不生成正文，不发布平台。</small>
            </div>
            <div class="action-choice real-package-choice">
              <button type="button" class="real-package-button" :disabled="isBusy || !agentInput.trim()" @click="startRealContentPackage">
                {{ isStartingRealPackage ? '正在生成四平台内容和封面...' : '生成真实内容包' }}
              </button>
              <small>真实生成主稿、小红书、公众号、抖音图文、X/Twitter 和四平台封面；不会发布到平台。</small>
            </div>
          </div>
          <div v-if="currentInterrupt === 'review_guga_content'" class="stage-actions">
            <button
              type="button"
              class="stage-button"
              :disabled="isBusy"
              @click="submitReview('approve')"
            >
              确认内容，生成本地发布包
            </button>
            <small>通过后只生成本地发布包，不会登录平台，也不会自动发布。</small>
          </div>
          <p v-if="agentBriefStatus" class="agent-brief-status">{{ agentBriefStatus }}</p>
          <p v-if="agentBriefError" class="agent-brief-error">{{ agentBriefError }}</p>
        </div>

      </section>

      <aside class="output-panel">
        <div class="panel-title">
          <span>生成结果预览</span>
          <strong>{{ activeOutputLabel }}</strong>
        </div>

        <div v-if="outputTabs.length" class="platform-tabs" aria-label="平台内容切换">
          <button
            v-for="tab in outputTabs"
            :key="tab.id"
            type="button"
            :class="{ active: tab.id === activeOutputTab }"
            @click="selectOutputTab(tab.id)"
          >
            {{ tab.label }}
          </button>
        </div>
        <div v-else class="empty-output">
          <div class="planned-tabs" aria-hidden="true">
            <button type="button" disabled>主稿</button>
            <button type="button" disabled>小红书</button>
            <button type="button" disabled>公众号</button>
            <button type="button" disabled>抖音图文</button>
            <button type="button" disabled>X/Twitter</button>
            <button type="button" disabled>封面</button>
            <button type="button" disabled>发布包</button>
          </div>
          <strong>等待生成内容</strong>
          <p>开始任务后，这里会显示主稿和各平台版本。</p>
        </div>

        <section v-if="realArticleError" class="real-article-error" role="alert">
          <strong>真实长文生成失败</strong>
          <p>{{ realArticleError }}</p>
        </section>
        <section v-if="realPackageError" class="real-article-error" role="alert">
          <strong>真实内容包生成失败</strong>
          <p>{{ realPackageError }}</p>
        </section>

        <section v-if="activeOutput" class="output-reader product-output-workspace">
          <div class="output-toolbar product-toolbar">
            <span>{{ productOutputStatus }}</span>
            <div class="toolbar-actions">
              <button type="button" class="ghost-button small" :disabled="!activeOutputText" @click="copyActiveOutput">
                复制
              </button>
              <button
                v-if="canReviseActiveCopy"
                type="button"
                class="ghost-button small"
                :disabled="isSavingManualEdit"
                @click="startManualEdit"
              >
                {{ isEditingOutput ? '继续编辑' : '编辑文案' }}
              </button>
            </div>
          </div>

          <p v-if="outputEditStatus && !isEditingOutput" class="revision-status inline-edit-status">{{ outputEditStatus }}</p>
          <p v-if="outputEditError && !isEditingOutput" class="revision-error inline-edit-status">{{ outputEditError }}</p>

          <section v-if="isEditingOutput && canReviseActiveCopy" class="manual-edit-panel" aria-label="手动编辑当前文案">
            <div class="manual-edit-head">
              <div>
                <span>手动编辑</span>
                <strong>{{ activeOutputLabel }}</strong>
              </div>
              <small>保存后只更新当前文案，不重新生成内容，也不会调用模型。</small>
            </div>
            <textarea
              v-model="editableOutputText"
              :disabled="isSavingManualEdit"
              spellcheck="false"
              class="manual-output-editor"
            ></textarea>
            <div class="manual-edit-actions">
              <button type="button" class="primary-button" :disabled="isSavingManualEdit || !editableOutputText.trim()" @click="saveManualEdit">
                {{ isSavingManualEdit ? '正在保存...' : '保存当前文案' }}
              </button>
              <button type="button" class="ghost-button" :disabled="isSavingManualEdit" @click="cancelManualEdit">
                取消
              </button>
            </div>
            <p v-if="outputEditStatus" class="revision-status">{{ outputEditStatus }}</p>
            <p v-if="outputEditError" class="revision-error">{{ outputEditError }}</p>
          </section>

          <div v-else-if="activeOutputKind === 'cover'" class="cover-preview">
            <article v-for="card in coverPlanCards" :key="`${card.platform}-${card.cover_style}`" class="cover-card">
              <div class="cover-card-head">
                <span>{{ platformName(card.platform) }}</span>
                <strong>{{ card.aspect_ratio || '待定比例' }}</strong>
              </div>
              <h3>{{ card.title_text || '封面标题待生成' }}</h3>
              <button
                v-if="card.staticUrl"
                type="button"
                class="cover-image-button"
                @click="openCoverLightbox(card.staticUrl, `${platformName(card.platform)} 封面样本`)"
              >
                <img class="cover-image-preview" :src="card.staticUrl" :alt="`${platformName(card.platform)} 封面样本`" />
              </button>
              <div v-if="card.textPackRows.length" class="cover-text-pack">
                <span>原生渲染文本</span>
                <p v-for="row in card.textPackRows" :key="`${card.platform}-${row.label}`">
                  <strong>{{ row.label }}</strong>{{ row.value }}
                </p>
              </div>
              <dl>
                <div>
                  <dt>风格路线</dt>
                  <dd>{{ card.cover_style || '待规划' }}</dd>
                </div>
                <div>
                  <dt>生成状态</dt>
                  <dd>{{ card.assetStatus }}</dd>
                </div>
                <div v-if="card.model">
                  <dt>模型</dt>
                  <dd>{{ card.model }}</dd>
                </div>
              </dl>
              <p class="cover-prompt">{{ card.prompt || '等待真实图片生成；当前展示封面方案。' }}</p>
              <p v-if="card.reason" class="skip-note">{{ card.reason }}</p>
            </article>
          </div>

          <div v-else-if="activeOutputKind === 'package'" class="package-preview package-delivery-preview">
            <header class="package-delivery-head">
              <div>
                <span>本地发布就绪包</span>
                <strong>人工复制使用，不自动发布</strong>
              </div>
              <p>这里整理每个平台最终要复制的标题、正文、标签和封面。平台账号登录与真实发布仍需要人工处理。</p>
            </header>

            <article v-for="group in publishPackageGroups" :key="group.platform" class="package-group package-delivery-card">
              <div class="package-group-head">
                <span>{{ group.label }}</span>
                <strong>{{ group.ready ? '已打包' : '待补齐' }}</strong>
              </div>
              <div v-if="group.coverUrl" class="package-cover-thumb">
                <button type="button" class="cover-image-button" @click="openCoverLightbox(group.coverUrl, `${group.label} 发布封面`)">
                  <img :src="group.coverUrl" :alt="`${group.label} 发布封面`" />
                </button>
              </div>
              <div class="package-copy-fields">
                <section v-for="field in group.copyFields" :key="`${group.platform}-${field.label}`">
                  <div>
                    <span>{{ field.label }}</span>
                    <button type="button" class="copy-mini-button" :disabled="!field.value" @click="copyText(field.value)">
                      复制
                    </button>
                  </div>
                  <p>{{ field.value || field.empty }}</p>
                </section>
              </div>
              <ul>
                <li v-for="item in group.items" :key="`${group.platform}-${item.label}`">
                  <span>{{ item.label }}</span>
                  <strong>{{ item.value }}</strong>
                </li>
              </ul>
            </article>
            <article class="package-group package-meta">
              <div class="package-group-head">
                <span>通用资料</span>
                <strong>{{ packageStatus }}</strong>
              </div>
              <ul>
                <li v-for="item in publishPackageMeta" :key="item.label">
                  <span>{{ item.label }}</span>
                  <strong>{{ item.value }}</strong>
                </li>
              </ul>
            </article>
          </div>

          <div v-else-if="activeOutputKind === 'json'" class="product-empty-technical">
            <strong>这个结果属于技术结构</strong>
            <p>产品台默认不展开原始 JSON；需要查看完整结构、history、diff 或 audit 时，请打开技术台。</p>
          </div>

          <article v-else :class="['productized-output-card', productPlatformCard.theme]">
            <section v-if="productPlatformCard.showCover" class="platform-cover-stage">
              <div class="platform-cover-head">
                <span>{{ productPlatformCard.coverLabel }}</span>
                <strong>{{ productPlatformCard.coverStatus }}</strong>
              </div>
              <button
                v-if="productPlatformCard.cover?.staticUrl"
                type="button"
                class="platform-cover-button"
                @click="openCoverLightbox(productPlatformCard.cover.staticUrl, `${productPlatformCard.label} 封面`)"
              >
                <img
                  class="platform-cover-image"
                  :src="productPlatformCard.cover.staticUrl"
                  :alt="`${productPlatformCard.label} 封面`"
                />
              </button>
              <div v-else class="platform-cover-plan">
                <strong>{{ productPlatformCard.cover?.title_text || productPlatformCard.title }}</strong>
                <p>{{ productPlatformCard.cover?.prompt || productPlatformCard.coverFallback }}</p>
              </div>
            </section>

            <header class="platform-product-head">
              <span>{{ productPlatformCard.badge }}</span>
              <h2>{{ productPlatformCard.title }}</h2>
              <p>{{ productPlatformCard.summary }}</p>
            </header>

            <section :class="['platform-product-body', productPlatformCard.bodyClass]">
              <template v-if="activeOutputKind === 'xiaohongshu'">
                <div class="xhs-note-body">
                  <div v-for="(block, index) in contentBodyBlocks" :key="`xhs-${index}`" :class="['article-block', block.type]">
                    {{ block.text }}
                  </div>
                </div>
                <div class="tag-row">
                  <span v-for="tag in contentTags" :key="tag">{{ tag }}</span>
                </div>
              </template>

              <template v-else-if="activeOutputKind === 'wechat'">
                <div v-for="(block, index) in contentBodyBlocks" :key="`wechat-${index}`" :class="['article-block', block.type]">
                  {{ block.text }}
                </div>
              </template>

              <template v-else-if="activeOutputKind === 'douyin'">
                <div class="douyin-pages">
                  <article v-for="(page, index) in douyinPages" :key="`douyin-page-${index}`">
                    <span>图文页 {{ index + 1 }}</span>
                    <p>{{ page }}</p>
                  </article>
                </div>
              </template>

              <template v-else-if="activeOutputKind === 'thread'">
                <div class="thread-list-preview">
                  <article v-for="(item, index) in threadItems" :key="`thread-${index}`">
                    <span>{{ index + 1 }}</span>
                    <p>{{ item }}</p>
                  </article>
                </div>
              </template>

              <template v-else>
                <div
                  v-for="(block, index) in contentBodyBlocks"
                  :key="`${block.type}-${index}`"
                  :class="['article-block', block.type]"
                >
                  {{ block.text }}
                </div>
              </template>
            </section>

            <section class="platform-product-footer">
              <article v-for="item in productPlatformCard.meta" :key="item.label">
                <span>{{ item.label }}</span>
                <strong>{{ item.value }}</strong>
              </article>
            </section>
          </article>
        </section>

        <section v-if="showQualityCards" class="quality-cards product-review-summary" aria-label="质量报告卡片">
          <article v-for="card in qualityCards" :key="card.label" :class="['quality-card', card.tone]">
            <span>{{ card.label }}</span>
            <strong>{{ card.value }}</strong>
            <p>{{ card.explanation }}</p>
          </article>
        </section>

        <section v-if="hasPrePublishGate" :class="['pre-publish-panel', prePublishGateTone]" aria-label="发布前确认">
          <div class="pre-publish-head">
            <span>发布前确认</span>
            <strong>{{ prePublishGateHeadline }}</strong>
          </div>
          <p>{{ prePublishGatePlainSummary }}</p>
          <div v-if="prePublishGateChips.length" class="pre-publish-chips">
            <span v-for="chip in prePublishGateChips" :key="chip">{{ chip }}</span>
          </div>
        </section>

        <section v-if="showFactRiskPanel" class="fact-risk-panel" aria-label="事实风险摘要">
          <div class="fact-risk-head">
            <span>事实风险</span>
            <strong>{{ factRiskSummaryText }}</strong>
          </div>
          <div class="fact-risk-stats">
            <div v-for="item in factRiskStats" :key="item.label">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
            </div>
          </div>
          <ul v-if="factRiskClaims.length" class="fact-risk-list">
            <li v-for="claim in factRiskClaims" :key="claim.claim">
              <strong>{{ evidenceStatusLabel(claim.evidence_status) }}</strong>
              <span>{{ claim.claim }}</span>
            </li>
          </ul>
          <p v-if="factRiskFailures.length" class="fact-risk-warning">
            有 {{ factRiskFailures.length }} 个链接抓取失败，发布前需要人工打开来源确认。
          </p>
        </section>

        <section v-if="activeOutput && canReviseActiveOutput" class="agent-feedback-panel" aria-label="反馈给 Agent">
          <div class="feedback-head">
            <div>
              <span>当前结果反馈</span>
              <strong>{{ feedbackPanelTitle }}</strong>
            </div>
            <small>{{ feedbackPanelNote }}</small>
          </div>
          <label v-if="canRegenerateCoverImage" class="feedback-field">
            <span>选择封面平台</span>
            <select v-model="coverFeedbackPlatform" :disabled="isRevisingOutput">
              <option v-for="item in coverFeedbackPlatformOptions" :key="item.value" :value="item.value">
                {{ item.label }}
              </option>
            </select>
          </label>
          <textarea
            v-model="outputFeedback"
            :disabled="isRevisingOutput"
            rows="4"
            placeholder="写清楚修改要求：比如文案开头更抓人，或小红书封面更像爆款。"
          ></textarea>
          <div class="feedback-actions">
            <button
              type="button"
              class="primary-button"
              :disabled="isRevisingOutput || !outputFeedback.trim() || !canReviseActiveCopy"
              @click="reviseCurrentCopy"
            >
              {{ isRevisingOutput && outputRevisionAction === 'copy' ? '正在修改文案...' : '修改当前文案' }}
            </button>
            <button
              type="button"
              class="image-action-button"
              :disabled="isRevisingOutput || !outputFeedback.trim() || !canRegenerateCoverImage"
              @click="regenerateCoverImageFromFeedback"
            >
              {{ isRevisingOutput && outputRevisionAction === 'cover' ? '正在生成封面...' : '修改封面图片' }}
            </button>
            <button type="button" class="ghost-button" :disabled="isRevisingOutput || !outputFeedback" @click="outputFeedback = ''">
              清空
            </button>
          </div>
          <p v-if="outputRevisionStatus" class="revision-status">{{ outputRevisionStatus }}</p>
          <p v-if="outputRevisionError" class="revision-error">{{ outputRevisionError }}</p>

          <section v-if="canShowCopyHistory" class="revision-history-panel" aria-label="修改记录">
            <div class="revision-history-head">
              <div>
                <span>修改记录</span>
                <strong>{{ outputHistoryHeadline }}</strong>
              </div>
              <button type="button" class="ghost-button small" :disabled="outputHistoryLoading" @click="refreshOutputHistory">
                {{ outputHistoryLoading ? '读取中...' : '刷新' }}
              </button>
            </div>
            <p v-if="outputHistoryError" class="revision-error">{{ outputHistoryError }}</p>
            <p v-else-if="!outputHistoryLoading && !outputHistoryRows.length" class="revision-history-empty">
              暂无可对比的修改记录。完成一次文案修改后，这里会显示改前版本和差异。
            </p>
            <div v-else class="revision-history-body">
              <div class="revision-history-list">
                <button
                  v-for="item in outputHistoryRows"
                  :key="item.version"
                  type="button"
                  :class="{ active: item.version === selectedOutputHistoryVersion }"
                  :disabled="outputHistoryLoading || outputDiffLoading"
                  @click="selectOutputHistory(item.version)"
                >
                  <span>{{ item.label }}</span>
                  <strong>{{ item.preview }}</strong>
                  <small>{{ item.time }}</small>
                </button>
              </div>
              <div class="revision-diff-card">
                <div class="revision-diff-head">
                  <span>{{ outputDiffTitle }}</span>
                  <button
                    type="button"
                    class="ghost-button small danger-ghost"
                    :disabled="!selectedOutputHistoryVersion || isRevisingOutput"
                    @click="rollbackCurrentCopy"
                  >
                    回退到这版
                  </button>
                </div>
                <p v-if="outputDiffLoading" class="revision-history-empty">正在读取差异...</p>
                <div v-else-if="outputDiffPreviewLines.length" class="revision-diff-lines">
                  <div v-for="(line, index) in outputDiffPreviewLines" :key="`${index}-${line.text}`" :class="['revision-diff-line', line.tone]">
                    {{ line.text }}
                  </div>
                </div>
                <p v-else class="revision-history-empty">这版和当前内容差异很小，或暂时没有可显示的文本差异。</p>
              </div>
            </div>
          </section>
        </section>

        <section v-else-if="activeOutputTab && outputLoading" class="empty-output">
          <strong>正在读取内容</strong>
          <p>{{ activeOutputLabel }}</p>
        </section>
      </aside>
    </section>

    <div v-if="expandedCoverImage" class="cover-lightbox" role="dialog" aria-modal="true" @click.self="closeCoverLightbox">
      <div class="cover-lightbox-panel">
        <div class="cover-lightbox-head">
          <strong>{{ expandedCoverImage.label }}</strong>
          <button type="button" class="ghost-button small" @click="closeCoverLightbox">关闭</button>
        </div>
        <img :src="expandedCoverImage.url" :alt="expandedCoverImage.label" />
      </div>
    </div>

    <aside v-if="showProductDebugDocks" class="hover-dock left-dock" aria-label="任务详情悬浮面板">
      <div class="hover-handle">任务详情</div>
      <div class="hover-content">
        <h2>任务详情</h2>
        <div class="detail-grid">
          <div>
            <span>Thread</span>
            <strong>{{ currentThreadId || '未启动' }}</strong>
          </div>
          <div>
            <span>Interrupt</span>
            <strong>{{ currentInterrupt || '无' }}</strong>
          </div>
          <div>
            <span>质量</span>
            <strong>{{ qualitySummary.status || 'pending' }}</strong>
          </div>
        </div>

        <div v-if="workflowList.length" class="thread-list">
          <button
            v-for="item in workflowList.slice(0, 6)"
            :key="item.thread_id"
            type="button"
            :class="{ active: item.thread_id === currentThreadId }"
            @click="openThread(item.thread_id)"
          >
            <span>{{ item.status }}</span>
            <small>{{ item.thread_id }}</small>
          </button>
        </div>
      </div>
    </aside>

    <aside v-if="showProductDebugDocks" class="hover-dock right-dock" aria-label="工程细节悬浮面板">
      <div class="hover-handle">工程细节</div>
      <div class="hover-content">
        <h2>工程细节</h2>
        <section class="detail-section">
          <h3>Artifact refs</h3>
          <div v-if="stateRefs.length" class="ref-list">
            <button v-for="item in stateRefs" :key="item.key" type="button" @click="selectRefOutput(item)">
              <span>{{ item.key }}</span>
              <code>{{ item.value }}</code>
            </button>
          </div>
          <p v-else>暂无文件引用。</p>
        </section>

        <section class="detail-section">
          <h3>质量报告</h3>
          <div class="quality-mini-grid">
            <div v-for="card in qualityCards" :key="`mini-${card.label}`" :class="['quality-mini-card', card.tone]">
              <span>{{ card.label }}</span>
              <strong>{{ card.value }}</strong>
              <p>{{ card.explanation }}</p>
            </div>
          </div>
        </section>

        <section class="detail-section">
          <h3>深度审阅</h3>
          <a href="/guga-os-technical" target="_blank" rel="noreferrer">去技术台检查 provider 和 artifact</a>
        </section>
      </div>
    </aside>
  </main>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import {
  buildGugaAgentBrief,
  deleteGugaWorkflow,
  duplicateGugaWorkflow,
  getGugaArtifact,
  getGugaArtifactDiff,
  getGugaArtifactHistory,
  getGugaProviderStatus,
  getGugaTaskLibraryStatus,
  getGugaWorkflowState,
  listGugaWorkflows,
  reviseGugaArtifactWithAgent,
  reviseGugaCoverWithAgent,
  resumeGugaWorkflow,
  rollbackGugaArtifact,
  saveGugaArtifact,
  seedGugaDemoWorkflow,
  startGugaWorkflow,
  startRealGugaArticle,
  startRealGugaContentPackage,
  updateGugaWorkflowMetadata
} from './api'

const sampleInput = `我想写一篇关于 AI 自媒体工作流的文章。核心观点是：很多人以为自媒体自动化只是让模型写一篇文章，但真正稳定的内容系统应该包括选题、资料整理、长文写作、人工审稿、封面规划、多平台适配和发布前事实检查。请把这个观点改写成适合小红书、公众号、抖音图文和 X/Twitter 发布的内容包。`

const agentInput = ref(sampleInput)
const currentThreadId = ref('')
const currentTaskId = ref('')
const status = ref('')
const topicCandidates = ref([])
const selectedTopicId = ref('')
const selectedTopic = ref({})
const interruptInfo = ref(null)
const isCompleted = ref(false)
const isStarting = ref(false)
const isStartingRealArticle = ref(false)
const isStartingRealPackage = ref(false)
const isBuildingAgentBrief = ref(false)
const isRevisingOutput = ref(false)
const isLoadingDemo = ref(false)
const isLoading = ref(false)
const apiError = ref('')
const workflowList = ref([])
const taskLibraryStatus = ref(null)
const taskLibraryStatusError = ref('')
const expandedTaskActionId = ref('')
const taskSearchQuery = ref('')
const taskStatusFilter = ref('real')
const qualitySummary = ref({})
const workflowPrePublishGate = ref({})
const workflowMetadata = ref({})
const providerStatus = ref({})
const providerConfigStatus = ref({})
const providerStatusError = ref('')
const showProviderDiagnostics = ref(false)
const leftPanelMode = ref('progress')
const generatedAssets = ref([])
const publishTargets = ref([])
const errors = ref([])
const realArticleMetadata = ref({})
const realArticleError = ref('')
const realPackageError = ref('')
const agentBrief = ref(null)
const agentBriefStatus = ref('')
const agentBriefError = ref('')
const showProductDebugDocks = ref(false)
const taskStatusFilters = [
  { value: 'real', label: '真实任务' },
  { value: 'all', label: '全部' },
  { value: 'demo', label: '演示案例' },
  { value: 'active', label: '进行中' },
  { value: 'package-ready', label: '发布包' },
  { value: 'archived', label: '已归档' },
]
const outputFeedback = ref('')
const outputRevisionStatus = ref('')
const outputRevisionError = ref('')
const outputRevisionAction = ref('')
const isEditingOutput = ref(false)
const editableOutputText = ref('')
const isSavingManualEdit = ref(false)
const outputEditStatus = ref('')
const outputEditError = ref('')
const outputHistory = ref([])
const outputHistoryLoading = ref(false)
const outputHistoryError = ref('')
const selectedOutputHistoryVersion = ref('')
const outputDiffResult = ref(null)
const outputDiffLoading = ref(false)
const expandedCoverImage = ref(null)
const coverFeedbackPlatform = ref('xiaohongshu')
const platformWriterMetadata = ref({})
const imageMetadata = ref({})
const activeOutputTab = ref('article')
const outputLoading = ref(false)
const outputCache = reactive({})

const refs = reactive({
  agent_brief_ref: '',
  research_bundle_ref: '',
  article_ref: '',
  quality_report_ref: '',
  visual_plan_ref: '',
  publish_package_ref: '',
  platform_draft_refs: {}
})

const isBusy = computed(() => isStarting.value || isStartingRealArticle.value || isStartingRealPackage.value || isBuildingAgentBrief.value || isRevisingOutput.value || isLoadingDemo.value || isLoading.value || outputLoading.value)
const currentInterrupt = computed(() => interruptInfo.value?.action_required || '')
const canSelectTopic = computed(() => currentInterrupt.value === 'select_guga_topic')
const shortThreadId = computed(() => currentThreadId.value ? currentThreadId.value.replace('guga_local-dev_', '').slice(0, 8) : 'no task')
const isBackendConnectionError = computed(() => apiError.value.includes('无法连接后端'))
const apiStatusLabel = computed(() => {
  if (isBackendConnectionError.value) return '离线'
  if (apiError.value) return '调用失败'
  return status.value ? '已连接' : '待启动'
})
const apiErrorTitle = computed(() => {
  if (!apiError.value) return ''
  if (isBackendConnectionError.value) return '后端暂时连不上'
  if (apiError.value.includes('Sonnet') || apiError.value.includes('真实模型')) return '真实模型调用失败'
  return '请求处理失败'
})
const platformDraftCount = computed(() => Object.keys(refs.platform_draft_refs || {}).length)
const generatedPlatformLabels = computed(() => {
  const labels = Object.keys(refs.platform_draft_refs || {}).map(platformName)
  if (refs.article_ref) labels.unshift('主稿')
  if (refs.visual_plan_ref) labels.push('封面方案')
  if (refs.publish_package_ref) labels.push('发布包')
  return [...new Set(labels)]
})
const taskLibraryCards = computed(() => {
  const query = taskSearchQuery.value.trim().toLowerCase()
  return [...(workflowList.value || [])]
    .filter(item => !item.is_deleted && item.project_status !== 'deleted')
    .filter((item) => {
      const statusValue = item.project_status || (item.is_archived ? 'archived' : item.has_publish_package ? 'package-ready' : 'active')
      const isArchived = Boolean(item.is_archived || statusValue === 'archived')
      const isDemo = workflowIsDemo(item)
      if (taskStatusFilter.value === 'real') return !isArchived && !isDemo
      if (taskStatusFilter.value === 'demo') return !isArchived && isDemo
      if (taskStatusFilter.value === 'archived') return statusValue === 'archived' || item.is_archived
      if (taskStatusFilter.value === 'package-ready') return Boolean(item.has_publish_package) && !item.is_archived
      if (taskStatusFilter.value === 'active') return !item.is_archived && !item.has_publish_package
      return !item.is_archived
    })
    .filter((item) => {
      if (!query) return true
      const haystack = [
        item.title,
        item.summary,
        item.status,
        item.project_status,
        workflowDisplayTitle(item),
        workflowStatusLabel(item.status),
        taskCardBadge(item),
        workflowIsDemo(item) ? '演示案例' : '真实任务',
        item.metadata?.topic_direction,
      ].join(' ').toLowerCase()
      return haystack.includes(query)
    })
    .sort((a, b) => workflowTaskSortValue(b) - workflowTaskSortValue(a))
    .map((item) => {
      const counts = item.content_counts || {}
      const platformCount = Number(counts.platforms || 0)
      const assetCount = Number(counts.assets || 0)
      const hasPackage = Boolean(item.has_publish_package)
      const isArchived = Boolean(item.is_archived || item.project_status === 'archived')
      const badge = taskCardBadge(item)
      const outputs = [
        platformCount ? `${platformCount} 个平台` : '',
        assetCount ? `${assetCount} 张封面` : '',
        hasPackage ? '本地包' : '',
      ].filter(Boolean)
      return {
        threadId: item.thread_id,
        raw: item,
        isArchived,
        title: truncateText(workflowDisplayTitle(item), 34),
        summary: truncateText(item.summary || workflowStatusDescription(item), 48),
        badge,
        meta: [outputs.join(' · ') || workflowStatusLabel(item.status), formatWorkflowTime(item.updated_at || item.created_at)].filter(Boolean).join(' · '),
      }
    })
})

const taskLibraryEmptyMessage = computed(() => {
  if (taskSearchQuery.value.trim()) return '没有匹配的本地任务，可以换个关键词试试。'
  if (taskStatusFilter.value === 'real') return '还没有真实生成任务；点击“生成真实内容包”后会出现在这里。'
  if (taskStatusFilter.value === 'demo') return '还没有演示案例；点击顶部“演示案例”后会创建本地 demo。'
  if (taskStatusFilter.value === 'archived') return '还没有已归档任务。'
  return '生成内容包或点击顶部“演示案例”后，这里会显示本地任务。归档和删除都只影响本地任务库。'
})

const taskLibraryHealthTone = computed(() => {
  if (taskLibraryStatusError.value) return 'error'
  const value = taskLibraryStatus.value?.status || ''
  if (value === 'ok') return 'ok'
  if (value === 'empty' || value === 'missing') return 'empty'
  return 'error'
})

const taskLibraryStatusLabel = computed(() => {
  if (taskLibraryStatusError.value) return '索引需检查'
  const value = taskLibraryStatus.value?.status || ''
  if (value === 'ok') return '索引正常'
  if (value === 'empty') return '暂无任务'
  if (value === 'missing') return '等待创建'
  return '索引需检查'
})

const taskLibraryStatusMessage = computed(() => {
  if (taskLibraryStatusError.value) return taskLibraryStatusError.value
  const data = taskLibraryStatus.value
  if (!data) return ''
  const total = Number(data.current_user_threads ?? data.total_threads ?? 0)
  if (data.status === 'ok') {
    return `已记录 ${total} 条本地任务，重启后可恢复。`
  }
  return data.message || '本地任务库状态已读取。'
})

const providerStatusCards = computed(() => {
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  return [
    {
      label: '写稿',
      value: writer.mode === 'real' ? '真实模型' : writer.configured ? '已配置' : 'placeholder',
      note: writer.mode === 'real'
        ? `${writer.model || 'writer model'} / 已有真实调用记录`
        : writer.workflow_note || writer.reason || (writer.configured ? '写稿 Provider 已配置，普通 workflow 是否调用由安全开关决定。' : '未配置真实写稿模型，当前会返回占位稿。'),
      tone: writer.mode === 'real' || writer.configured ? 'pass' : 'review',
    },
    {
      label: '生图',
      value: image.generated_count > 0 ? '真实图片' : image.configured ? '已配置' : 'skipped',
      note: image.generated_count > 0
        ? `${image.model || 'image model'} / ${image.generated_count} 张样本`
        : image.workflow_note || image.reason || (image.configured ? '生图 Provider 已配置，普通 workflow 是否调用由安全开关决定。' : '未配置图片 provider，当前只展示封面方案。'),
      tone: image.generated_count > 0 || image.configured ? 'pass' : 'review',
    },
  ]
})

const providerModeTone = computed(() => {
  if (providerStatusError.value) return 'warning'
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  const anyConfigured = Boolean(writer.configured || image.configured)
  const workflowEnabled = Boolean(providerConfigStatus.value?.workflow_real_provider_enabled)
  if (!anyConfigured) return 'idle'
  return workflowEnabled ? 'cost' : 'safe'
})

const providerModeTitle = computed(() => {
  if (providerStatusError.value) return '无法读取真实模型状态'
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  const anyConfigured = Boolean(writer.configured || image.configured)
  const workflowEnabled = Boolean(providerConfigStatus.value?.workflow_real_provider_enabled)
  if (!anyConfigured) return '当前使用占位生成'
  if (workflowEnabled) return '普通工作流已允许真实模型调用'
  return '真实模型已配置，但普通工作流不会自动调用'
})

const providerModeMessage = computed(() => {
  if (providerStatusError.value) return `${providerStatusError.value} 这不影响主要演示流程。`
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  const anyConfigured = Boolean(writer.configured || image.configured)
  const workflowEnabled = Boolean(providerConfigStatus.value?.workflow_real_provider_enabled)
  if (!anyConfigured) return '当前使用占位生成：写稿或生图 Provider 尚未配置。'
  if (workflowEnabled) return '普通工作流已允许真实模型调用。本次生成可能消耗 API 额度。'
  return '真实模型已配置，但普通工作流当前不会自动调用。只有点击真实内容包并确认后，才会进行本次受控真实调用。'
})

const providerModeRestartHint = computed(() => providerConfigStatus.value?.requires_restart_hint || '')
const systemStatusBriefTitle = computed(() => {
  if (providerStatusError.value) return '状态读取失败'
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  const workflowEnabled = Boolean(providerConfigStatus.value?.workflow_real_provider_enabled)
  if (workflowEnabled) return '普通工作流可能消耗额度'
  if (writer.configured || image.configured) return '真实模型已配置'
  return '使用占位/本地流程'
})
const systemStatusBriefText = computed(() => {
  if (providerStatusError.value) return '不影响主要创作流程，可到技术台查看详情。'
  const workflowEnabled = Boolean(providerConfigStatus.value?.workflow_real_provider_enabled)
  if (workflowEnabled) return '生成时可能调用真实模型；本地发布包仍不会自动发布到平台。'
  return '默认不自动扣费；只有明确确认真实生成时才会调用模型。'
})
const searchCapability = computed(() => providerConfigStatus.value?.search_capability || {})
const sourceAuditTitle = computed(() => (
  searchCapability.value?.auditable_search_enabled
    ? '可审计来源已接入'
    : '事实来源仍需人工确认'
))
const sourceAuditMessage = computed(() => {
  if (!providerConfigStatus.value?.search_capability) return ''
  return searchCapability.value.product_message
    || '模型回答不等于已完成事实查证；没有来源链接或 citation metadata 时，事实仍需要人工确认。'
})

const taskProgress = computed(() => [
  progressStep('识别输入素材', '把长文本理解成可写作的主题', currentThreadId.value ? 'done' : agentInput.value.trim() ? 'active' : 'waiting'),
  progressStep('提炼核心观点', '生成候选角度并评分', topicCandidates.value.length ? 'done' : currentThreadId.value ? 'active' : 'waiting'),
  progressStep('生成主稿', '形成完整长文和标题方向', refs.article_ref ? 'done' : selectedTopic.value?.id ? 'active' : 'waiting'),
  progressStep('改写多平台版本', '生成小红书、公众号、抖音图文和 X/Twitter', platformDraftCount.value ? 'done' : refs.article_ref ? 'active' : 'waiting'),
  progressStep('生成封面', '规划并生成四个平台封面', refs.visual_plan_ref ? 'done' : refs.article_ref ? 'active' : 'waiting'),
  progressStep('生成发布就绪包', '生成本地可复制包，不自动发布到平台', refs.publish_package_ref ? 'done' : refs.visual_plan_ref ? 'active' : 'waiting')
])

const agentMessages = computed(() => {
  const messages = [
    {
      id: 'system-ready',
      role: 'assistant',
      label: 'Agent',
      text: '我会先理解你的素材，再生成主稿、多平台版本、封面和本地发布就绪包。'
    }
  ]

  if (workflowMetadata.value?.demo_mode) {
    messages.push({
      id: 'agent-demo',
      role: 'assistant',
      label: 'Agent',
      text: '已载入稳定演示案例；这是本地 demo seed，不会调用真实发布平台。'
    })
  }

  if (agentInput.value.trim()) {
    messages.push({
      id: 'user-source',
      role: 'user',
      label: '你',
      text: agentInput.value.trim().slice(0, 220) + (agentInput.value.trim().length > 220 ? '...' : '')
    })
  }

  if (agentBrief.value?.brief) {
    messages.push({
      id: 'agent-brief',
      role: 'assistant',
      label: 'Agent',
      text: '我先按你的素材整理了一版生成方向，确认后可以直接生成真实内容包。',
      brief: agentBrief.value.brief
    })
  }

  if (topicCandidates.value.length) {
    messages.push({
      id: 'agent-topic',
      role: 'assistant',
      label: 'Agent',
      text: `我整理出 ${topicCandidates.value.length} 个候选选题，推荐先写：${recommendedTopic.value?.title || topicCandidates.value[0]?.title}。`,
      summary: understandingSummary.value
    })
  }

  if (refs.article_ref) {
    messages.push({
      id: 'agent-drafts',
      role: 'assistant',
      label: 'Agent',
      text: `已生成主稿和 ${platformDraftCount.value} 个平台版本，右侧可以切换查看。`,
      summary: understandingSummary.value
    })
  }

  if (refs.publish_package_ref) {
    messages.push({
      id: 'agent-package',
      role: 'assistant',
      label: 'Agent',
      text: '本地发布就绪包已生成，可以人工复制到平台；系统没有自动发布。',
      summary: understandingSummary.value
    })
  }

  return messages
})

const recommendedTopic = computed(() => {
  return [...topicCandidates.value].sort((a, b) => Number(b.score || 0) - Number(a.score || 0))[0] || null
})

const understandingSummary = computed(() => {
  if (agentBrief.value?.brief) {
    return {
      core: agentBrief.value.brief.core_point || '已整理核心观点',
      angle: agentBrief.value.brief.recommended_angle || '按平台策略生成内容包。',
      outputs: generatedPlatformLabels.value.length ? generatedPlatformLabels.value : ['等待生成结果'],
    }
  }
  const topic = selectedTopic.value?.title ? selectedTopic.value : (recommendedTopic.value || {})
  const core = topic.title || '把素材整理成可审核、可发布前确认的内容包'
  const angle = topic.angle || topic.hook || '围绕核心观点拆成主稿、平台版本、封面和发布前检查。'
  const outputs = generatedPlatformLabels.value.length
    ? generatedPlatformLabels.value
    : ['等待生成结果']
  return { core, angle, outputs }
})

const PLATFORM_TAB_ORDER = ['xiaohongshu', 'wechat', 'douyin', 'x-twitter']

const outputTabs = computed(() => {
  const tabs = []
  if (refs.article_ref) tabs.push({ id: 'article', label: '主稿', ref: refs.article_ref, kind: 'article' })
  Object.entries(refs.platform_draft_refs || {})
    .sort(([a], [b]) => platformTabIndex(a) - platformTabIndex(b))
    .forEach(([platform, ref]) => {
      tabs.push({ id: `platform:${platform}`, label: platformName(platform), platform, ref, kind: platformPreviewKind(platform) })
    })
  if (refs.visual_plan_ref || generatedAssets.value.length) tabs.push({ id: 'cover', label: '封面', ref: refs.visual_plan_ref, kind: 'cover' })
  if (refs.publish_package_ref) tabs.push({ id: 'package', label: '发布包', ref: refs.publish_package_ref, kind: 'package' })
  return tabs
})

const activeTab = computed(() => outputTabs.value.find(tab => tab.id === activeOutputTab.value) || outputTabs.value[0] || null)
const activeOutputLabel = computed(() => activeTab.value?.label || '等待结果')
const activeOutput = computed(() => activeTab.value?.ref ? outputCache[activeTab.value.ref] : null)
const activeOutputKind = computed(() => activeTab.value?.kind || activeOutput.value?.kind || '')
const activeRevisionPlatform = computed(() => {
  if (activeOutputKind.value === 'cover') return coverFeedbackPlatform.value || coverFeedbackPlatformOptions.value[0]?.value || 'xiaohongshu'
  if (activeTab.value?.platform) return activeTab.value.platform
  if (activeOutputKind.value === 'article') return 'article'
  if (activeOutputKind.value === 'thread') return 'x-twitter'
  return 'platform'
})
const canReviseActiveOutput = computed(() => {
  if (activeOutputKind.value === 'cover') return Boolean(refs.visual_plan_ref)
  return ['article', 'xiaohongshu', 'wechat', 'douyin', 'thread', 'platform', 'markdown', 'text'].includes(activeOutputKind.value)
})
const canReviseActiveCopy = computed(() => {
  return activeOutput.value && ['article', 'xiaohongshu', 'wechat', 'douyin', 'thread', 'platform', 'markdown', 'text'].includes(activeOutputKind.value)
})
const currentCopyRef = computed(() => (canReviseActiveCopy.value ? activeTab.value?.ref || '' : ''))
const canShowCopyHistory = computed(() => Boolean(currentCopyRef.value))
const canRegenerateCoverImage = computed(() => Boolean(refs.visual_plan_ref))
const selectedCoverRevisionPlatform = computed(() => {
  return coverFeedbackPlatform.value || coverFeedbackPlatformOptions.value[0]?.value || 'xiaohongshu'
})
const feedbackPanelTitle = computed(() => {
  if (activeOutputKind.value === 'cover') return `修改 ${platformName(activeRevisionPlatform.value)} 封面方案`
  return `修改 ${activeOutputLabel.value}`
})
const feedbackPanelNote = computed(() => {
  if (activeOutputKind.value === 'cover') {
    return '文案按钮在封面页不可用；封面图片按钮只重生当前平台 1 张图。'
  }
  if (refs.visual_plan_ref) return '文案按钮只改当前 tab；封面图片按钮只改所选平台封面。'
  return '文案按钮会确认后调用 Sonnet，只修订当前 tab。'
})
const activeOutputText = computed(() => {
  if (!activeOutput.value) return ''
  if (activeOutput.value.raw_text) return activeOutput.value.raw_text
  if (activeOutput.value.parsed_json) return JSON.stringify(activeOutput.value.parsed_json, null, 2)
  return ''
})
const outputHistoryRows = computed(() => (
  outputHistory.value || []
).map((item, index) => ({
  ...item,
  label: item.version_label || (index === 0 ? '上一版' : `历史版本 ${index + 1}`),
  preview: truncateText(item.preview_text || item.filename || item.version, 58),
  time: formatShortDateTime(item.created_at) || shortVersion(item.version),
})).slice(0, 4))
const outputHistoryHeadline = computed(() => {
  if (outputHistoryLoading.value) return '正在读取历史版本'
  if (!outputHistoryRows.value.length) return '暂无历史版本'
  return `${outputHistoryRows.value.length} 个可对比版本`
})
const outputDiffTitle = computed(() => {
  if (!selectedOutputHistoryVersion.value) return '选择一个历史版本查看差异'
  const item = outputHistoryRows.value.find(row => row.version === selectedOutputHistoryVersion.value)
  return item ? `与 ${item.label} 对比` : '与历史版本对比'
})
const outputDiffPreviewLines = computed(() => {
  const raw = outputDiffResult.value?.unified_diff || ''
  return raw
    .split('\n')
    .filter(line => line && !line.startsWith('@@') && !line.startsWith('---') && !line.startsWith('+++'))
    .slice(0, 14)
    .map(line => ({
      text: line,
      tone: diffLineTone(line),
    }))
})
const articleArtifactMeta = computed(() => {
  const artifactMeta = activeOutput.value?.metadata?.artifact_meta
  if (artifactMeta && typeof artifactMeta === 'object') return artifactMeta
  return {}
})
const articleProviderSummary = computed(() => {
  if (activeOutputKind.value !== 'article') return null
  const meta = {
    ...(realArticleMetadata.value || {}),
    ...(articleArtifactMeta.value || {}),
  }
  if (!Object.keys(meta).length) return null
  const providerMode = String(meta.provider_mode || meta.mode || '').toLowerCase()
  const usage = meta.usage || {}
  const totalTokens = usage.total_tokens ?? usage.input_tokens ?? ''
  const elapsed = Number(meta.elapsed_ms || 0)
  const isReal = providerMode === 'real'
  return {
    tone: isReal ? 'real' : 'placeholder',
    title: isReal ? 'Sonnet 真实生成' : '这不是 Sonnet 真实生成',
    items: [
      { label: '模型', value: meta.model || 'unknown' },
      { label: 'response_id', value: meta.response_id || '?' },
      { label: 'tokens', value: totalTokens || '未知' },
      { label: '耗时', value: elapsed ? `${elapsed} ms` : '未知' },
    ],
  }
})
const activeMarkdownBlocks = computed(() => toMarkdownBlocks(activeOutputText.value))
const contentTitle = computed(() => {
  const heading = activeMarkdownBlocks.value.find(block => ['h1', 'h2', 'h3'].includes(block.type))
  return heading?.text || selectedTopic.value?.title || recommendedTopic.value?.title || activeOutputLabel.value
})
const contentBodyBlocks = computed(() => {
  let skippedHeading = false
  return activeMarkdownBlocks.value.filter((block) => {
    if (!skippedHeading && ['h1', 'h2', 'h3'].includes(block.type) && block.text === contentTitle.value) {
      skippedHeading = true
      return false
    }
    return true
  })
})
const readableLines = computed(() => contentBodyBlocks.value.map(block => block.text).filter(Boolean))
const firstReadableParagraph = computed(() => readableLines.value[0] || selectedTopic.value?.angle || '等待正文生成。')
const wechatSummary = computed(() => {
  const summary = readableLines.value.slice(0, 2).join(' ')
  return summary || selectedTopic.value?.angle || '等待公众号摘要生成。'
})
const contentTags = computed(() => {
  const base = ['#AI工作流', '#内容生产']
  const topic = selectedTopic.value || recommendedTopic.value || {}
  if (topic.content_type) base.push(`#${topic.content_type}`)
  if (topic.truth_label) base.push(`#${topic.truth_label}`)
  return [...new Set(base)].slice(0, 5)
})
const douyinPages = computed(() => {
  const candidates = readableLines.value
    .map(line => line.replace(/^[-*]\s+/, '').trim())
    .filter(line => line.length > 0)
  if (candidates.length) return candidates.slice(0, 6)
  return ['提炼核心观点', '拆成图文页要点', '发布前人工复核事实风险']
})
const threadItems = computed(() => {
  const lines = activeOutputText.value
    .split(/\r?\n/)
    .map(line => line.replace(/^#{1,4}\s+/, '').replace(/^[-*]\s+/, '').trim())
    .filter(Boolean)
  return lines.length ? lines.slice(0, 8) : [contentTitle.value, firstReadableParagraph.value]
})
const productOutputStatus = computed(() => {
  if (activeOutputKind.value === 'cover') return '封面方案和生成资产'
  if (activeOutputKind.value === 'package') return '本地发布就绪包 · 未真实发布'
  if (activeOutputKind.value === 'json') return '技术结构已隐藏 · 可去技术台查看'
  const statusParts = ['平台成品', activeOutputLabel.value]
  if (activeOutputKind.value === 'article' && articleProviderSummary.value?.tone === 'real') statusParts.push('Sonnet')
  if (['xiaohongshu', 'wechat', 'douyin', 'thread'].includes(activeOutputKind.value)) statusParts.push('待人工审稿')
  return statusParts.filter(Boolean).join(' · ')
})
const productPlatformCard = computed(() => {
  const platform = activeRevisionPlatform.value
  const cover = coverCardForPlatform(platform)
  const writerMeta = platformWriterMetaForPlatform(platform)
  const isRealArticle = activeOutputKind.value === 'article' && articleProviderSummary.value?.tone === 'real'
  const hasRealPlatformWriter = String(writerMeta.provider_mode || writerMeta.mode || '').toLowerCase() === 'real'
  const base = {
    label: activeOutputLabel.value,
    badge: activeOutputLabel.value,
    title: contentTitle.value,
    summary: firstReadableParagraph.value,
    theme: 'product-article',
    bodyClass: 'body-longform',
    showCover: false,
    cover,
    coverLabel: '封面',
    coverStatus: cover?.staticUrl ? '已生成图片' : '仅方案',
    coverFallback: '当前平台暂无封面图，先展示封面文案和生成提示词。',
    meta: [
      { label: '状态', value: '待人工审稿' },
      { label: '发布', value: '不会自动发布' },
      { label: '来源', value: isRealArticle ? 'Sonnet 真实主稿' : 'artifact 内容' },
    ],
  }

  if (activeOutputKind.value === 'xiaohongshu') {
    return {
      ...base,
      badge: '小红书笔记',
      theme: 'product-xhs',
      bodyClass: 'body-note',
      showCover: Boolean(cover),
      coverLabel: '小红书封面',
      title: contentTitle.value,
      summary: firstReadableParagraph.value,
      meta: [
        { label: '形式', value: '标题 + 分段笔记 + 标签' },
        { label: '标签', value: contentTags.value.join(' ') },
        { label: '写稿', value: hasRealPlatformWriter ? '真实平台稿' : '平台适配稿' },
      ],
    }
  }

  if (activeOutputKind.value === 'wechat') {
    return {
      ...base,
      badge: '公众号文章',
      theme: 'product-wechat',
      bodyClass: 'body-article',
      showCover: Boolean(cover),
      coverLabel: '公众号封面',
      summary: wechatSummary.value,
      meta: [
        { label: '形式', value: '标题 + 摘要 + 正文结构' },
        { label: '语气', value: '偏正式，可继续精修' },
        { label: '写稿', value: hasRealPlatformWriter ? '真实平台稿' : '平台适配稿' },
      ],
    }
  }

  if (activeOutputKind.value === 'douyin') {
    return {
      ...base,
      badge: '抖音图文',
      theme: 'product-douyin',
      bodyClass: 'body-card-pages',
      showCover: Boolean(cover),
      coverLabel: '抖音图文封面',
      summary: '当前只做图文文案和发布说明，不生成短视频脚本。',
      meta: [
        { label: '形式', value: '封面文案 + 图文页要点' },
        { label: '页数', value: `${douyinPages.value.length} 页要点` },
        { label: '边界', value: '不做短视频脚本' },
      ],
    }
  }

  if (activeOutputKind.value === 'thread') {
    return {
      ...base,
      badge: 'X/Twitter Thread',
      theme: 'product-thread',
      bodyClass: 'body-thread',
      showCover: Boolean(cover?.staticUrl),
      coverLabel: '可选配图',
      summary: threadItems.value[0] || firstReadableParagraph.value,
      meta: [
        { label: '形式', value: '分条 thread' },
        { label: '条数', value: `${threadItems.value.length} 条` },
        { label: '写稿', value: hasRealPlatformWriter ? '真实平台稿' : '平台适配稿' },
      ],
    }
  }

  return base
})
const outputPreviewClass = computed(() => {
  if (activeOutputKind.value === 'xiaohongshu') return 'xhs-preview'
  if (activeOutputKind.value === 'wechat') return 'wechat-preview'
  if (activeOutputKind.value === 'douyin') return 'douyin-preview'
  if (activeOutputKind.value === 'thread') return 'thread-preview'
  return 'longform-preview'
})
const coverPlans = computed(() => {
  const cachedPlan = refs.visual_plan_ref ? outputCache[refs.visual_plan_ref]?.parsed_json : null
  const plans = activeOutput.value?.parsed_json?.plans || cachedPlan?.plans
  return Array.isArray(plans) ? plans : []
})
const coverPlanCards = computed(() => {
  return coverPlans.value.map((plan) => {
    const asset = coverAssetForPlan(plan)
    const textPack = plan.text_pack || asset.text_pack || {}
    return {
      ...plan,
      staticUrl: assetImageUrl(asset),
      model: asset.model || '',
      assetStatus: asset.status === 'generated' ? '已生成真实图片' : asset.status === 'skipped' ? 'skipped' : '待生成',
      reason: asset.reason || (!asset.status ? '等待封面生成结果' : ''),
      textPackRows: coverTextPackRows(textPack),
    }
  })
})
const coverFeedbackPlatformOptions = computed(() => {
  const items = coverPlans.value.map(plan => ({
    value: String(plan.platform || '').toLowerCase(),
    label: platformName(plan.platform),
  })).filter(item => item.value)
  return items.length ? items : [
    { value: 'xiaohongshu', label: '小红书' },
    { value: 'wechat', label: '公众号' },
    { value: 'douyin', label: '抖音图文' },
    { value: 'x-twitter', label: 'X/Twitter' },
  ]
})
const publishManifest = computed(() => activeOutput.value?.parsed_json || {})
const publishPackageManifest = computed(() => {
  const cached = refs.publish_package_ref ? outputCache[refs.publish_package_ref]?.parsed_json : null
  if (isRecord(cached)) return cached
  if (activeOutputKind.value === 'package' && isRecord(publishManifest.value)) return publishManifest.value
  return {}
})
const packageStatus = computed(() => publishPackageManifest.value?.status || 'ready_for_final_review')
const publishPackageGroups = computed(() => {
  const manifest = publishPackageManifest.value || {}
  const platformDrafts = manifest.text?.platform_drafts || {}
  const images = Array.isArray(manifest.images) ? manifest.images : []
  const targets = Array.isArray(manifest.publish_targets) && manifest.publish_targets.length
    ? manifest.publish_targets
    : PLATFORM_TAB_ORDER
  return targets.map((platform) => {
    const normalizedPlatform = normalizePlatformKey(platform)
    const image = images.find(item => normalizePlatformKey(item.platform) === normalizedPlatform) || {}
    const platformDraft = platformDrafts[normalizedPlatform] || Object.entries(platformDrafts).find(([key]) => normalizePlatformKey(key) === normalizedPlatform)?.[1]
    const manualCopy = manifest.manual_copy?.[normalizedPlatform] || Object.entries(manifest.manual_copy || {}).find(([key]) => normalizePlatformKey(key) === normalizedPlatform)?.[1] || {}
    const body = manualCopy.body || (Array.isArray(manualCopy.thread) ? manualCopy.thread.join('\n\n') : '')
    const copyFields = buildPublishCopyFields(normalizedPlatform, manualCopy, body, image)
    const items = [
      { label: '正文', value: platformDraft ? '已包含' : '待补齐' },
      { label: '可复制内容', value: manualCopy.body || manualCopy.thread ? '已整理' : '跟随平台草稿' },
      { label: '封面图', value: image.status === 'generated' ? '已生成' : 'skipped' },
      { label: '发布材料', value: normalizedPlatform === 'x-twitter' ? 'thread 列表 + hook' : '标题 + 正文' },
    ]
    if (image.reason) items.push({ label: 'skipped 原因', value: image.reason })
    return {
      platform: normalizedPlatform,
      label: platformName(normalizedPlatform),
      ready: Boolean(platformDraft) && Boolean(manifest.manual_copy_ready ?? true),
      coverUrl: assetImageUrl(image),
      copyFields,
      items,
    }
  })
})
const publishPackageMeta = computed(() => {
  const manifest = publishPackageManifest.value || {}
  const factReview = manifest.audit?.fact_review_summary || {}
  return [
    { label: '主稿', value: manifest.text?.article ? '已包含' : '待补齐' },
    { label: '质量报告', value: manifest.audit?.quality_report ? '已包含' : '待补齐' },
    { label: '资料包', value: manifest.source?.research_bundle ? '已包含' : '待补齐' },
    {
      label: '总体状态',
      value: factReview.available
        ? `已确认 ${factReview.confirmed_count || 0} / 待确认 ${factReview.pending_count || 0} / 有争议 ${factReview.disputed_count || 0}`
        : '暂无摘要',
    },
    { label: '发布模式', value: manifest.publish_mode || (manifest.manual_copy_ready ? 'manual_copy_ready' : '待打包') },
    { label: '安全边界', value: manifest.safety_boundary || 'not_published' },
    { label: '真实发布', value: manifest.safety_boundary === 'not_published' ? '没有发布到平台' : '请人工确认' },
    { label: '说明', value: manifest.note || '这是本地发布就绪包，需要人工复制或后续发布适配器处理；系统没有自动发布到平台。' },
  ]
})
const prePublishGate = computed(() => normalizePrePublishGate(
  findPrePublishGate(workflowPrePublishGate.value, qualitySummary.value, publishPackageManifest.value)
))
const hasPrePublishGate = computed(() => Boolean(prePublishGate.value))
const prePublishGateTone = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return 'idle'
  if (gate.canPublish === false || isBlockingStatus(gate.status) || gate.blockedTotal > 0) return 'fail'
  if (gate.warningTotal > 0) return 'review'
  if (gate.canPublish === true || String(gate.status || '').toLowerCase().includes('pass')) return 'pass'
  return 'review'
})
const prePublishGateHeadline = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return '等待检查'
  if (prePublishGateTone.value === 'fail') return '暂不建议发布'
  if (prePublishGateTone.value === 'review') return gate.canPublish === true ? '可人工继续，但需复核' : '需要人工复核'
  return '事实闸门通过'
})
const prePublishGatePlainSummary = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return ''
  if (prePublishGateTone.value === 'fail') {
    const total = gate.blockedTotal || '若干'
    return `还有 ${total} 条阻断项，建议先处理后再进入发布审核。`
  }
  if (prePublishGateTone.value === 'review') {
    const total = gate.warningTotal || '若干'
    return `还有 ${total} 条需要人工复核的事实风险，可继续本地审核但不建议直接发布。`
  }
  return '当前未发现阻断项，可以进入人工最终审核。'
})
const prePublishGateChips = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return []
  const chips = []
  if (gate.counts.disputed_claims) chips.push(`有争议 ${gate.counts.disputed_claims}`)
  if (gate.counts.pending_claims) chips.push(`待确认 ${gate.counts.pending_claims}`)
  if (gate.counts.removed_claims_still_present) chips.push(`移除后仍残留 ${gate.counts.removed_claims_still_present}`)
  if (gate.blockedReasons.length) chips.push(`阻断原因 ${gate.blockedReasons.length}`)
  if (gate.warningReasons.length) chips.push(`提醒 ${gate.warningReasons.length}`)
  if (!chips.length && gate.generatedAt) chips.push(`检查时间 ${formatShortDateTime(gate.generatedAt)}`)
  return chips
})
const showQualityCards = computed(() => Boolean(refs.quality_report_ref || qualitySummary.value?.status))
const factCheckSummary = computed(() => qualitySummary.value?.fact_check_summary || {})
const factRiskCount = computed(() => {
  const factSummary = factCheckSummary.value
  return Number(factSummary.needs_verification_count ?? qualitySummary.value?.claims_to_verify_count ?? 0)
})
const qualityCards = computed(() => {
  const summary = qualitySummary.value || {}
  const factSummary = summary.fact_check_summary || {}
  const readability = summary.readability || {}
  const strictCount = (summary.strict_hits || []).length
  const warnCount = (summary.warn_hits || []).length + (summary.pattern_hits || []).length
  const claimsCount = Number(factSummary.needs_verification_count ?? summary.claims_to_verify_count ?? 0)
  const longSentenceCount = Number(readability.long_sentence_count ?? 0)
  return [
    {
      label: '总体状态',
      value: humanQualityStatus(summary.status),
      tone: qualityToneFromStatus(summary.status),
      explanation: summary.status ? '已完成基础质量检查，仍建议人工复核后再使用。' : '等待质量检查结果。',
    },
    {
      label: 'AI 腔风险',
      value: warnCount ? `${warnCount} 项` : '低',
      tone: warnCount ? 'review' : 'pass',
      explanation: warnCount ? '有一些表达可能偏模板化，发布前建议人工润色。' : '暂未发现明显模板腔。',
    },
    {
      label: '禁用词风险',
      value: strictCount ? `${strictCount} 项` : '未发现',
      tone: strictCount ? 'fail' : 'pass',
      explanation: strictCount ? '命中严格禁用词，发布前需要删除或替换。' : '未命中严格禁用词。',
    },
    {
      label: 'Hook 是否合格',
      value: summary.hook_pass === undefined ? '待检查' : summary.hook_pass ? '合格' : '需加强',
      tone: summary.hook_pass === false ? 'review' : summary.hook_pass ? 'pass' : 'idle',
      explanation: summary.hook_pass ? '开头已经能说明问题和吸引点。' : '开头吸引力不足，建议再明确冲突或收益。',
    },
    {
      label: 'CTA 是否合格',
      value: summary.cta_pass === undefined ? '待检查' : summary.cta_pass ? '合格' : '需加强',
      tone: summary.cta_pass === false ? 'review' : summary.cta_pass ? 'pass' : 'idle',
      explanation: summary.cta_pass ? '结尾已经给出下一步行动。' : '结尾行动指引还不够清楚。',
    },
    {
      label: '事实待核查',
      value: `${claimsCount} 条`,
      tone: claimsCount ? 'review' : 'pass',
      explanation: claimsCount ? '这些事实点只有输入或片段支撑，发布前建议人工确认。' : '当前没有待核查 claim。',
    },
    {
      label: '长句/可读性',
      value: longSentenceCount ? `${longSentenceCount} 处长句` : '正常',
      tone: longSentenceCount ? 'review' : 'pass',
      explanation: longSentenceCount ? '部分句子较长，建议拆短提升阅读体验。' : '句子长度整体可读。',
    },
  ]
})
const showFactRiskPanel = computed(() => {
  const factSummary = factCheckSummary.value
  return Boolean(
    factSummary.available
    || factRiskCount.value
    || Number(factSummary.fetch_failure_count || 0)
    || refs.research_bundle_ref
  )
})
const factRiskSummaryText = computed(() => {
  const factSummary = factCheckSummary.value
  return factSummary.summary_text || '系统已整理事实风险，发布前建议人工确认关键 claim。'
})
const factRiskStats = computed(() => {
  const factSummary = factCheckSummary.value
  const sourceSummary = factSummary.source_summary || {}
  return [
    { label: '待确认', value: String(factSummary.pending_count ?? factRiskCount.value) },
    { label: '已确认', value: String(factSummary.confirmed_count ?? 0) },
    { label: '有争议', value: String(factSummary.disputed_count ?? 0) },
    { label: '已移除', value: String(factSummary.removed_count ?? 0) },
    { label: '高风险来源', value: String(factSummary.high_risk_sources_count ?? 0) },
    { label: '抓取失败', value: String(factSummary.fetch_failure_count ?? sourceSummary.failed_url_count ?? 0) },
  ]
})
const factRiskClaims = computed(() => {
  const claims = factCheckSummary.value.needs_verification_claims || []
  return claims.filter(Boolean).slice(0, 3)
})
const factRiskFailures = computed(() => {
  const failures = factCheckSummary.value.fetch_failures || []
  return failures.filter(Boolean).slice(0, 3)
})

const stateRefs = computed(() => {
  const rows = [
    ['agent_brief_ref', refs.agent_brief_ref],
    ['research_bundle_ref', refs.research_bundle_ref],
    ['article_ref', refs.article_ref],
    ['quality_report_ref', refs.quality_report_ref],
    ['visual_plan_ref', refs.visual_plan_ref],
    ['publish_package_ref', refs.publish_package_ref]
  ]
  Object.entries(refs.platform_draft_refs || {}).forEach(([platform, value]) => {
    rows.splice(2, 0, [`platform_draft_refs.${platform}`, value])
  })
  return rows.filter(([, value]) => value).map(([key, value]) => ({ key, value }))
})

const qualityRows = computed(() => {
  const summary = qualitySummary.value || {}
  const readability = summary.readability || {}
  return [
    { name: '总体状态', result: summary.status || 'pending' },
    { name: 'AI 腔风险', result: String((summary.warn_hits || []).length) },
    { name: '禁用词', result: String((summary.strict_hits || []).length) },
    { name: 'Hook', result: summary.hook_pass === undefined ? 'pending' : summary.hook_pass ? 'pass' : 'review' },
    { name: 'CTA', result: summary.cta_pass === undefined ? 'pending' : summary.cta_pass ? 'pass' : 'review' },
    { name: '事实待核查', result: String(factRiskCount.value) },
    { name: '长句', result: String(readability.long_sentence_count ?? 0) }
  ]
})

watch(outputTabs, (tabs) => {
  if (!tabs.length) return
  if (!tabs.some(tab => tab.id === activeOutputTab.value)) {
    activeOutputTab.value = tabs[0].id
  }
  loadActiveOutput()
}, { deep: true })

watch(activeOutputTab, () => {
  outputRevisionStatus.value = ''
  outputRevisionError.value = ''
  outputEditStatus.value = ''
  outputEditError.value = ''
  cancelManualEdit()
  loadActiveOutput()
})

watch(coverFeedbackPlatformOptions, (items) => {
  if (!items.length) return
  if (!items.some(item => item.value === coverFeedbackPlatform.value)) {
    coverFeedbackPlatform.value = items[0].value
  }
}, { immediate: true })

watch(() => refs.publish_package_ref, (ref) => {
  if (ref) loadArtifact(ref)
})

watch(currentCopyRef, (ref) => {
  resetOutputHistory()
  if (ref) {
    refreshOutputHistory()
  }
})

function progressStep(title, note, stateValue) {
  return { title, note, state: stateValue }
}

function platformName(platform) {
  const key = String(platform || '').toLowerCase()
  if (key.includes('xiaohongshu') || key.includes('xhs')) return '小红书'
  if (key.includes('wechat') || key.includes('weixin')) return '公众号'
  if (key.includes('douyin')) return '抖音图文'
  if (key.includes('twitter') || key === 'x') return 'X/Twitter'
  if (key.includes('cover')) return '封面'
  return platform || '平台'
}

function coverAssetForPlan(plan) {
  const platform = String(plan.platform || '').toLowerCase()
  const style = String(plan.cover_style || '').toLowerCase()
  return generatedAssets.value.find((item) => {
    const itemPlatform = String(item.platform || '').toLowerCase()
    const itemStyle = String(item.cover_style || '').toLowerCase()
    return itemPlatform === platform && (!style || !itemStyle || itemStyle === style)
  }) || {}
}

function assetImageUrl(asset) {
  return asset?.static_url || asset?.image_url || ''
}

function coverTextPackRows(textPack) {
  if (!textPack || typeof textPack !== 'object') return []
  const rows = []
  if (textPack.badge) rows.push({ label: '角标：', value: textPack.badge })
  if (Array.isArray(textPack.main_title_lines) && textPack.main_title_lines.length) {
    rows.push({ label: '主标题：', value: textPack.main_title_lines.join(' / ') })
  }
  if (textPack.subtitle) rows.push({ label: '副标题：', value: textPack.subtitle })
  return rows.slice(0, 5)
}

function platformPreviewKind(platform) {
  const key = String(platform || '').toLowerCase()
  if (key.includes('xiaohongshu') || key.includes('xhs')) return 'xiaohongshu'
  if (key.includes('wechat') || key.includes('weixin')) return 'wechat'
  if (key.includes('douyin')) return 'douyin'
  if (key.includes('twitter') || key === 'x') return 'thread'
  return 'platform'
}

function platformTabIndex(platform) {
  const index = PLATFORM_TAB_ORDER.indexOf(String(platform || '').toLowerCase())
  return index === -1 ? 99 : index
}

function normalizePlatformKey(platform) {
  const key = String(platform || '').toLowerCase()
  if (key.includes('xiaohongshu') || key.includes('xhs')) return 'xiaohongshu'
  if (key.includes('wechat') || key.includes('weixin')) return 'wechat'
  if (key.includes('douyin')) return 'douyin'
  if (key.includes('twitter') || key === 'x' || key === 'thread') return 'x-twitter'
  if (key === 'article' || key.includes('main')) return 'article'
  return key
}

function coverCardForPlatform(platform) {
  const target = normalizePlatformKey(platform)
  return coverPlanCards.value.find((card) => normalizePlatformKey(card.platform) === target) || null
}

function buildPublishCopyFields(platform, manualCopy, body, image) {
  const normalized = normalizePlatformKey(platform)
  if (normalized === 'x-twitter') {
    return [
      {
        label: 'Hook',
        value: manualCopy.hook || '',
        empty: '等待整理 thread 开头。',
      },
      {
        label: 'Thread',
        value: Array.isArray(manualCopy.thread) ? manualCopy.thread.join('\n\n') : body,
        empty: '等待整理 X/Twitter thread。',
      },
    ]
  }

  const fields = [
    {
      label: '标题',
      value: manualCopy.title || '',
      empty: '等待整理标题。',
    },
  ]
  if (normalized === 'wechat') {
    fields.push({
      label: '摘要',
      value: manualCopy.summary || '',
      empty: '等待整理公众号摘要。',
    })
  }
  fields.push({
    label: '正文',
    value: body,
    empty: '等待整理正文。',
  })
  if (Array.isArray(manualCopy.tags) && manualCopy.tags.length) {
    fields.push({
      label: '标签',
      value: manualCopy.tags.join(' '),
      empty: '',
    })
  }
  const coverPath = image.static_url || image.package_path || image.file_path || ''
  if (coverPath) {
    fields.push({
      label: '封面路径',
      value: coverPath,
      empty: '',
    })
  }
  return fields
}

function platformWriterMetaForPlatform(platform) {
  const target = normalizePlatformKey(platform)
  const source = platformWriterMetadata.value || {}
  if (source[target]) return source[target]
  return Object.entries(source).find(([key]) => normalizePlatformKey(key) === target)?.[1] || {}
}

function toMarkdownBlocks(text) {
  return String(text || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const heading = line.match(/^(#{1,4})\s+(.+)$/)
      if (heading) return { type: `h${Math.min(heading[1].length, 3)}`, text: heading[2] }
      if (/^[-*]\s+/.test(line)) return { type: 'li', text: line.replace(/^[-*]\s+/, '') }
      return { type: 'p', text: line }
    })
}

function humanQualityStatus(statusValue) {
  if (!statusValue) return '待检查'
  if (statusValue === 'PASS_WITH_HUMAN_REVIEW') return '可人工复核后继续'
  if (statusValue === 'NEEDS_FIX') return '需要修改'
  if (statusValue === 'BLOCKED') return '暂不建议发布'
  return statusValue
}

function qualityToneFromStatus(statusValue) {
  if (statusValue === 'BLOCKED') return 'fail'
  if (statusValue === 'NEEDS_FIX') return 'review'
  if (statusValue === 'PASS_WITH_HUMAN_REVIEW') return 'pass'
  return 'idle'
}

function findPrePublishGate(...sources) {
  for (const source of sources) {
    if (!isRecord(source)) continue
    if (isPrePublishGateShape(source)) return source
    const candidates = [
      source.pre_publish_gate,
      source.prePublishGate,
      source.quality_summary?.pre_publish_gate,
      source.quality_summary?.prePublishGate,
      source.quality_report?.pre_publish_gate,
      source.quality_report?.prePublishGate,
      source.audit?.pre_publish_gate,
      source.audit?.prePublishGate,
      source.audit?.quality_report?.pre_publish_gate,
      source.audit?.quality_report?.prePublishGate,
    ]
    const match = candidates.find(isRecord)
    if (match) return match
  }
  return null
}

function isPrePublishGateShape(value) {
  return isRecord(value) && (
    Object.prototype.hasOwnProperty.call(value, 'can_publish')
    || Object.prototype.hasOwnProperty.call(value, 'canPublish')
    || Object.prototype.hasOwnProperty.call(value, 'blocked_reasons')
    || Object.prototype.hasOwnProperty.call(value, 'warning_reasons')
    || Object.prototype.hasOwnProperty.call(value, 'disputed_claims')
    || Object.prototype.hasOwnProperty.call(value, 'pending_claims')
  )
}

function normalizePrePublishGate(gate) {
  if (!isRecord(gate)) return null
  const counts = gate.counts && typeof gate.counts === 'object' ? gate.counts : {}
  const normalized = {
    status: gate.status || '',
    canPublish: typeof gate.can_publish === 'boolean' ? gate.can_publish : gate.canPublish,
    generatedAt: gate.generated_at || gate.generatedAt || '',
    blockedReasons: toList(gate.blocked_reasons || gate.blockedReasons),
    warningReasons: toList(gate.warning_reasons || gate.warningReasons),
    blockedClaims: toList(gate.blocked_claims || gate.blockedClaims),
    warningClaims: toList(gate.warning_claims || gate.warningClaims),
    disputedClaims: toList(gate.disputed_claims || gate.disputedClaims),
    pendingClaims: toList(gate.pending_claims || gate.pendingClaims),
    removedClaimsStillPresent: toList(gate.removed_claims_still_present || gate.removedClaimsStillPresent),
    counts: {},
  }
  normalized.counts = {
    blocked_claims: countGateItems(counts, gate, 'blocked_claims', normalized.blockedClaims),
    warning_claims: countGateItems(counts, gate, 'warning_claims', normalized.warningClaims),
    disputed_claims: countGateItems(counts, gate, 'disputed_claims', normalized.disputedClaims),
    pending_claims: countGateItems(counts, gate, 'pending_claims', normalized.pendingClaims),
    removed_claims_still_present: countGateItems(counts, gate, 'removed_claims_still_present', normalized.removedClaimsStillPresent),
  }
  normalized.blockedTotal = normalized.blockedReasons.length
    + normalized.counts.blocked_claims
    + normalized.counts.disputed_claims
    + normalized.counts.removed_claims_still_present
  normalized.warningTotal = normalized.warningReasons.length
    + normalized.counts.warning_claims
    + normalized.counts.pending_claims
  return normalized
}

function countGateItems(counts, gate, key, fallbackItems) {
  const camelKey = key.replace(/_([a-z])/g, (_, char) => char.toUpperCase())
  const countKey = key.replace(/_claims$/, '_count')
  const candidates = [counts[key], counts[camelKey], gate[`${key}_count`], gate[`${camelKey}Count`], gate[countKey]]
  const found = candidates.find((value) => Number.isFinite(Number(value)))
  return found === undefined ? fallbackItems.length : Number(found)
}

function isBlockingStatus(statusValue) {
  const normalized = String(statusValue || '').toLowerCase()
  return normalized.includes('block') || normalized.includes('fail') || normalized.includes('reject')
}

function isRecord(value) {
  return Boolean(value && typeof value === 'object' && !Array.isArray(value))
}

function toList(value) {
  if (Array.isArray(value)) return value.filter(Boolean)
  if (typeof value === 'string' && value.trim()) return [value.trim()]
  if (isRecord(value)) return Object.values(value).filter(Boolean)
  return []
}

function formatShortDateTime(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString()
}

function evidenceStatusLabel(value) {
  const statusText = String(value || '')
  if (statusText === 'source_fetched') return '已抓取来源'
  if (statusText === 'supported_by_input') return '来自用户输入'
  if (statusText === 'fetch_failed') return '抓取失败'
  if (statusText === 'needs_verification') return '待核查'
  return statusText || '待核查'
}

function cleanBriefText(value, fallback) {
  const text = String(value || '').trim()
  if (!text || text === 'undefined' || text === 'null') return fallback
  return text
}

function briefCorePoint(brief) {
  return cleanBriefText(brief?.core_point, '这篇内容会先围绕输入素材提炼一个明确观点，再展开成可发布的多平台内容。')
}

function briefRecommendedAngle(brief) {
  return cleanBriefText(brief?.recommended_angle, '先把核心观点讲清楚，再解释为什么重要、适合谁、如何落地。')
}

function briefOutlineRows(brief) {
  const raw = brief?.article_outline || brief?.outline || brief?.main_article_outline
  const items = Array.isArray(raw)
    ? raw
    : String(raw || '')
      .split(/\n|[；;]/)
      .map(item => item.replace(/^\s*[-\d.、)）]+/, '').trim())
      .filter(Boolean)
  const normalized = items.map(item => cleanBriefText(item, '')).filter(Boolean).slice(0, 5)
  return normalized.length ? normalized : [
    '开头先点出核心矛盾，让读者知道这篇内容要解决什么问题。',
    '中段拆解原因和方法，把素材里的观点整理成清楚的步骤。',
    '结尾给出适合多平台分发的总结，并提示发布前需要确认的事实。'
  ]
}

function briefPlatformRows(brief) {
  const strategy = brief?.platform_strategy || {}
  return [
    { label: '主稿：', value: cleanBriefText(strategy.article || strategy.main, '写成完整长文，先讲清观点，再展开方法和边界。') },
    { label: '小红书：', value: cleanBriefText(strategy.xiaohongshu, '突出标题、分段和清单感，适合快速种草和收藏。') },
    { label: '公众号：', value: cleanBriefText(strategy.wechat, '保留完整论证结构，语气更稳，适合深度阅读。') },
    { label: '抖音图文：', value: cleanBriefText(strategy.douyin, '只做图文文案，突出封面句和每页要点。') },
    { label: 'X/Twitter：', value: cleanBriefText(strategy.x_twitter || strategy['x-twitter'], '拆成 thread，每条只讲一个清楚观点。') },
  ].filter(item => item.value)
}

function briefCoverRows(brief) {
  const direction = brief?.cover_direction || {}
  return [
    { label: '小红书：', value: cleanBriefText(direction.xiaohongshu, '3:4 竖图，标题要强，第一眼看懂价值点。') },
    { label: '公众号：', value: cleanBriefText(direction.wechat, '宽幅头图，偏正式、克制，像文章封面。') },
    { label: '抖音图文：', value: cleanBriefText(direction.douyin, '9:16 竖图，强调封面文案和图文页节奏。') },
    { label: 'X/Twitter：', value: cleanBriefText(direction.x_twitter || direction['x-twitter'], '16:9 卡片图，突出观点和流程感。') },
  ].filter(item => item.value)
}

function briefFactRiskRows(brief) {
  return Array.isArray(brief?.fact_risks) ? brief.fact_risks.slice(0, 4) : []
}

function briefQuestionRows(brief) {
  return Array.isArray(brief?.questions_for_user) ? brief.questions_for_user.slice(0, 4) : []
}

function workflowSortValue(item) {
  const raw = item?.updated_at || item?.created_at || item?.thread_id || ''
  const parsed = Date.parse(raw)
  if (Number.isFinite(parsed)) return parsed
  const suffix = String(raw).match(/([a-f0-9]{8,}|[0-9]{8,})/i)?.[1] || ''
  return Number.parseInt(suffix.slice(0, 10), 16) || 0
}

function workflowTaskSortValue(item) {
  const demoPenalty = workflowIsDemo(item) ? -10_000_000_000_000 : 0
  return workflowSortValue(item) + demoPenalty
}

function workflowIsDemo(item) {
  const metadata = item?.metadata || {}
  const taskId = String(item?.task_id || '')
  const threadId = String(item?.thread_id || '')
  return Boolean(metadata.demo_mode) || taskId.startsWith('demo_content_ops') || threadId.includes('_demo_')
}

function workflowIsRealGenerated(item) {
  const metadata = item?.metadata || {}
  const statusValue = String(item?.status || '').toLowerCase()
  const threadId = String(item?.thread_id || '').toLowerCase()
  return !workflowIsDemo(item) && (
    Boolean(metadata.real_content_package_entry)
    || Boolean(metadata.real_article_entry)
    || statusValue.includes('real_content_package')
    || statusValue.includes('real_article')
    || threadId.includes('_real_package_')
    || threadId.includes('_real_article_')
  )
}

function taskCardBadge(item) {
  if (item?.is_archived || item?.project_status === 'archived') return '已归档'
  if (workflowIsDemo(item)) return '演示案例'
  const statusValue = String(item?.status || '').toLowerCase()
  if (statusValue.includes('real_content_package') || item?.metadata?.real_content_package_entry) return '真实内容包'
  if (statusValue.includes('real_article') || item?.metadata?.real_article_entry) return '真实长文'
  if (workflowIsRealGenerated(item)) return '真实任务'
  if (item?.has_publish_package) return '本地包'
  return workflowStatusLabel(item?.status)
}

function workflowStatusLabel(rawStatus) {
  const value = String(rawStatus || '').toLowerCase()
  if (value.includes('real_content_package')) return '真实内容包'
  if (value.includes('real_article')) return '真实长文'
  if (value.includes('publish_package')) return '发布包'
  if (value.includes('review')) return '待审核'
  if (value.includes('topic')) return '选题中'
  if (value.includes('article')) return '主稿'
  return rawStatus || '进行中'
}

function workflowStatusDescription(item) {
  if (item?.has_publish_package) return '本地发布包已生成，可以恢复查看和复制。'
  const interrupt = item?.interrupt_info?.action_required || ''
  if (interrupt === 'review_guga_publish_package') return '等待确认本地发布包，不会真实发布。'
  if (interrupt === 'review_guga_content') return '等待内容审核，通过后生成本地发布包。'
  if (interrupt === 'select_guga_topic') return '等待选择推荐选题。'
  return '点击恢复这条内容任务。'
}

function workflowDisplayTitle(item) {
  const rawTitle = item?.title || ''
  if (rawTitle && !isOpaqueWorkflowTitle(rawTitle)) return rawTitle
  const taskId = item?.task_id || ''
  if (taskId && !isOpaqueWorkflowTitle(taskId)) return taskId
  if (item?.metadata?.demo_mode) return '演示内容包'
  return `${workflowStatusLabel(item?.status)}任务`
}

function isOpaqueWorkflowTitle(value) {
  const text = String(value || '').trim()
  if (!text) return true
  if (/^[a-f0-9-]{18,}$/i.test(text)) return true
  if (/^guga[_-]/i.test(text)) return true
  if (/^demo_content_ops_\d{8}_\d{6}/i.test(text)) return true
  return false
}

function formatWorkflowTime(rawValue) {
  if (!rawValue) return ''
  const date = new Date(rawValue)
  if (Number.isNaN(date.getTime())) return ''
  const now = Date.now()
  const diffMs = now - date.getTime()
  if (diffMs >= 0 && diffMs < 60_000) return '刚刚'
  if (diffMs >= 0 && diffMs < 3_600_000) return `${Math.max(1, Math.round(diffMs / 60_000))} 分钟前`
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hour = String(date.getHours()).padStart(2, '0')
  const minute = String(date.getMinutes()).padStart(2, '0')
  return `${month}-${day} ${hour}:${minute}`
}

function truncateText(value, maxLength = 40) {
  const text = String(value || '').replace(/\s+/g, ' ').trim()
  if (text.length <= maxLength) return text || '未命名内容任务'
  return `${text.slice(0, maxLength - 1)}…`
}

async function refreshList() {
  await runApi(async () => {
    const data = await listGugaWorkflows()
    workflowList.value = data.workflows || []
    await refreshTaskLibraryStatus()
  }, { quiet: true })
}

async function refreshWorkspace() {
  await runApi(async () => {
    if (currentThreadId.value) {
      const state = await getGugaWorkflowState(currentThreadId.value)
      applyWorkflowResponse(state)
      await loadActiveOutput()
    }
    const data = await listGugaWorkflows()
    workflowList.value = data.workflows || []
    await refreshTaskLibraryStatus()
  }, { quiet: true })
}

async function refreshTaskLibraryStatus() {
  try {
    const data = await getGugaTaskLibraryStatus()
    taskLibraryStatus.value = data
    taskLibraryStatusError.value = ''
  } catch (error) {
    taskLibraryStatusError.value = '无法读取本地任务库状态，不影响生成流程。'
  }
}

function toggleTaskMore(threadId) {
  expandedTaskActionId.value = expandedTaskActionId.value === threadId ? '' : threadId
}

function showProgressPanel() {
  leftPanelMode.value = 'progress'
}

async function showTaskLibraryPanel() {
  leftPanelMode.value = 'library'
  await refreshList()
}

async function renameWorkflow(item) {
  if (!item?.threadId) return
  const nextTitle = window.prompt('给这条本地任务起一个好识别的名字：', item.title || '')
  if (nextTitle === null) return
  const title = nextTitle.trim()
  if (!title) return
  await runApi(async () => {
    const data = await updateGugaWorkflowMetadata(item.threadId, { title })
    if (item.threadId === currentThreadId.value) {
      applyWorkflowResponse(data)
    }
    await refreshList()
  })
}

async function archiveWorkflow(item) {
  if (!item?.threadId) return
  const archived = !item.isArchived
  const confirmed = window.confirm(archived ? '归档后会从默认任务库隐藏，可在“已归档”里找回。是否继续？' : '把这条任务恢复到默认任务库？')
  if (!confirmed) return
  await runApi(async () => {
    const data = await updateGugaWorkflowMetadata(item.threadId, { archived })
    if (item.threadId === currentThreadId.value) {
      applyWorkflowResponse(data)
    }
    await refreshList()
  })
}

async function duplicateWorkflow(item) {
  if (!item?.threadId) return
  const nextTitle = window.prompt('复制为新的本地任务：', `${item.title || '内容任务'} 副本`)
  if (nextTitle === null) return
  await runApi(async () => {
    const data = await duplicateGugaWorkflow(item.threadId, nextTitle.trim())
    applyWorkflowResponse(data)
    activeOutputTab.value = refs.article_ref ? 'article' : outputTabs.value[0]?.id || 'article'
    await loadActiveOutput()
    await refreshList()
  })
}

async function deleteWorkflow(item) {
  if (!item?.threadId) return
  const confirmed = window.confirm('删除只会从本地任务库隐藏这条任务，不会真实发布或调用模型。是否继续？')
  if (!confirmed) return
  await runApi(async () => {
    await deleteGugaWorkflow(item.threadId)
    if (item.threadId === currentThreadId.value) {
      resetTask()
    }
    await refreshList()
  })
}

async function buildAgentBrief() {
  const input = agentInput.value.trim()
  if (!input) return
  const confirmed = window.confirm('这会调用 Sonnet 分析素材和写作方向，可能消耗 API 额度。不会生成正文，也不会发布到平台。是否继续？')
  if (!confirmed) return
  isBuildingAgentBrief.value = true
  agentBriefError.value = ''
  agentBriefStatus.value = ''
  apiError.value = ''
  try {
    const data = await buildGugaAgentBrief(input, true)
    agentBrief.value = data
    refs.agent_brief_ref = data.agent_brief_ref || ''
    const mode = data.provider_metadata?.mode === 'real' ? 'Sonnet 已完成素材分析' : '已用本地规则整理生成方向'
    agentBriefStatus.value = `${mode}；已生成创作方案，还没有开始生成正文。`
  } catch (error) {
    agentBriefError.value = formatApiError(error)
    apiError.value = agentBriefError.value
  } finally {
    isBuildingAgentBrief.value = false
  }
}

async function startRealContentPackageFromBrief() {
  await startRealContentPackage()
}

async function startTask() {
  isStarting.value = true
  await runApi(async () => {
    resetTask()
    const data = await startGugaWorkflow(agentInput.value.trim())
    applyWorkflowResponse(data)
    selectedTopicId.value = recommendedTopic.value?.id || topicCandidates.value[0]?.id || ''
    await refreshList()
  })
  isStarting.value = false
}

async function startRealArticle() {
  const input = agentInput.value.trim()
  if (!input) return
  const confirmed = window.confirm('这只会调用 Sonnet 生成一篇真实主稿，可能消耗 API 额度；不会生成小红书、公众号、抖音图文、X/Twitter，也不会生成封面。需要四平台和封面请点“生成真实内容包”。是否继续？')
  if (!confirmed) return

  isStartingRealArticle.value = true
  realArticleError.value = ''
  await runApi(async () => {
    resetTask()
    const data = await startRealGugaArticle(input, true)
    applyWorkflowResponse(data)
    realArticleMetadata.value = data.writer_metadata || {}
    if (data.article_ref) {
      refs.article_ref = data.article_ref
      activeOutputTab.value = 'article'
      delete outputCache[data.article_ref]
      await loadArtifact(data.article_ref)
    }
    await refreshList()
  })
  if (apiError.value) {
    realArticleError.value = apiError.value
  }
  isStartingRealArticle.value = false
}

async function startRealContentPackage() {
  const input = agentInput.value.trim()
  if (!input) return
  const confirmed = window.confirm('本次会调用 Sonnet 生成主稿和四个平台内容，并调用 GPT Image 2 生成四个平台封面，可能消耗 API 额度；不会发布到任何平台，也不需要登录平台账号。是否继续？')
  if (!confirmed) return

  isStartingRealPackage.value = true
  realPackageError.value = ''
  realArticleError.value = ''
  await runApi(async () => {
    resetTask()
    const data = await startRealGugaContentPackage(input, {
      confirmCost: true,
      targets: ['xiaohongshu', 'wechat', 'douyin', 'x-twitter'],
      generateCover: true,
    })
    applyWorkflowResponse(data)
    realArticleMetadata.value = data.writer_metadata || {}
    if (data.article_ref) {
      refs.article_ref = data.article_ref
      activeOutputTab.value = 'article'
      delete outputCache[data.article_ref]
      await loadArtifact(data.article_ref)
    }
    if (data.visual_plan_ref) {
      delete outputCache[data.visual_plan_ref]
      await loadArtifact(data.visual_plan_ref)
    }
    if (data.publish_package_ref) {
      delete outputCache[data.publish_package_ref]
      await loadArtifact(data.publish_package_ref)
    }
    await refreshList()
  })
  if (apiError.value) {
    realPackageError.value = apiError.value
  }
  isStartingRealPackage.value = false
}

async function regenerateCoverImageFromFeedback() {
  const feedback = outputFeedback.value.trim()
  if (!feedback || !refs.visual_plan_ref) return
  outputRevisionStatus.value = ''
  outputRevisionError.value = ''
  apiError.value = ''

  const coverPlatform = selectedCoverRevisionPlatform.value
  const confirmed = window.confirm(`这会调用 GPT Image 2 / LCONAI，按你的反馈重新生成 ${platformName(coverPlatform)} 1 张封面图，可能消耗 API 额度。是否继续？`)
  if (!confirmed) return
  isRevisingOutput.value = true
  outputRevisionAction.value = 'cover'
  try {
    const data = await reviseGugaCoverWithAgent(
      refs.visual_plan_ref,
      coverPlatform,
      feedback,
      {
        regenerateImage: true,
        confirmCost: true,
        versionLabel: '封面图片反馈重生版',
      }
    )
    refs.visual_plan_ref = data.updated_ref || refs.visual_plan_ref
    delete outputCache[refs.visual_plan_ref]
    await loadArtifact(refs.visual_plan_ref)
    if (data.generated_asset && Object.keys(data.generated_asset).length) {
      const platform = String(data.generated_asset.platform || coverPlatform).toLowerCase()
      generatedAssets.value = [
        data.generated_asset,
        ...generatedAssets.value.filter(item => String(item.platform || '').toLowerCase() !== platform),
      ]
    }
    activeOutputTab.value = 'cover'
    outputRevisionStatus.value = '已按反馈重新生成当前平台 1 张封面图。'
    outputFeedback.value = ''
  } catch (error) {
    outputRevisionError.value = formatCoverRevisionError(error)
  } finally {
    isRevisingOutput.value = false
    outputRevisionAction.value = ''
  }
}

async function reviseCurrentCopy() {
  const feedback = outputFeedback.value.trim()
  if (!feedback || !activeOutput.value || !canReviseActiveCopy.value) return
  outputRevisionStatus.value = ''
  outputRevisionError.value = ''
  apiError.value = ''
  const ref = activeTab.value?.ref
  if (!ref) return
  const confirmed = window.confirm('这会调用 Sonnet 修改当前内容，可能消耗 API 额度；系统会先备份当前 artifact，并写入 history/audit。是否继续？')
  if (!confirmed) return
  isRevisingOutput.value = true
  outputRevisionAction.value = 'copy'
  try {
    const data = await reviseGugaArtifactWithAgent(ref, feedback, {
      platform: activeRevisionPlatform.value,
      confirmCost: true,
      expectedVersion: activeOutput.value.version || null,
      versionLabel: '用户反馈修订版',
    })
    delete outputCache[ref]
    await loadArtifact(ref)
    await refreshOutputHistory()
    if (activeRevisionPlatform.value === 'article') {
      realArticleMetadata.value = data.writer_metadata || realArticleMetadata.value
    } else if (data.writer_metadata) {
      platformWriterMetadata.value = {
        ...platformWriterMetadata.value,
        [activeRevisionPlatform.value]: data.writer_metadata,
      }
    }
    outputRevisionStatus.value = '当前内容已按反馈修订，并写入 history/audit。'
    outputFeedback.value = ''
  } catch (error) {
    outputRevisionError.value = formatApiError(error)
  } finally {
    isRevisingOutput.value = false
    outputRevisionAction.value = ''
  }
}

function resetOutputHistory() {
  outputHistory.value = []
  outputHistoryError.value = ''
  selectedOutputHistoryVersion.value = ''
  outputDiffResult.value = null
  outputDiffLoading.value = false
}

async function refreshOutputHistory() {
  const ref = currentCopyRef.value
  if (!ref) {
    resetOutputHistory()
    return
  }
  outputHistoryLoading.value = true
  outputHistoryError.value = ''
  try {
    const data = await getGugaArtifactHistory(ref)
    outputHistory.value = Array.isArray(data.history) ? data.history : []
    const firstVersion = outputHistory.value[0]?.version || ''
    if (firstVersion) {
      await selectOutputHistory(firstVersion)
    } else {
      selectedOutputHistoryVersion.value = ''
      outputDiffResult.value = null
    }
  } catch (error) {
    outputHistory.value = []
    selectedOutputHistoryVersion.value = ''
    outputDiffResult.value = null
    outputHistoryError.value = formatApiError(error)
  } finally {
    outputHistoryLoading.value = false
  }
}

async function selectOutputHistory(version) {
  const ref = currentCopyRef.value
  if (!ref || !version) return
  selectedOutputHistoryVersion.value = version
  outputDiffLoading.value = true
  outputHistoryError.value = ''
  try {
    outputDiffResult.value = await getGugaArtifactDiff(ref, version)
  } catch (error) {
    outputDiffResult.value = null
    outputHistoryError.value = formatApiError(error)
  } finally {
    outputDiffLoading.value = false
  }
}

async function rollbackCurrentCopy() {
  const ref = currentCopyRef.value
  const version = selectedOutputHistoryVersion.value
  if (!ref || !version) return
  const confirmed = window.confirm('这会把当前文案回退到所选历史版本，并把当前版本写入历史记录。是否继续？')
  if (!confirmed) return
  isRevisingOutput.value = true
  outputRevisionAction.value = 'rollback'
  outputRevisionStatus.value = ''
  outputRevisionError.value = ''
  apiError.value = ''
  try {
    await rollbackGugaArtifact(ref, version, '产品台回退到历史版本', '产品台回退版本')
    delete outputCache[ref]
    await loadArtifact(ref)
    await refreshOutputHistory()
    outputRevisionStatus.value = '已回退到所选历史版本；当前版本也已写入 history/audit。'
  } catch (error) {
    outputRevisionError.value = formatApiError(error)
  } finally {
    isRevisingOutput.value = false
    outputRevisionAction.value = ''
  }
}

function diffLineTone(line) {
  const value = String(line || '')
  if (value.startsWith('+')) return 'add'
  if (value.startsWith('-')) return 'remove'
  if (value.startsWith('\\')) return 'meta'
  return 'context'
}

function shortVersion(value) {
  const text = String(value || '')
  return text ? text.slice(0, 8) : ''
}

async function loadDemoCase() {
  isLoadingDemo.value = true
  await runApi(async () => {
    resetTask()
    const data = await seedGugaDemoWorkflow(true)
    applyWorkflowResponse(data)
    selectedTopicId.value = selectedTopic.value?.id || recommendedTopic.value?.id || topicCandidates.value[0]?.id || ''
    activeOutputTab.value = refs.article_ref ? 'article' : activeOutputTab.value
    await loadActiveOutput()
    await refreshList()
  })
  isLoadingDemo.value = false
}

async function submitTopic() {
  if (!currentThreadId.value || !selectedTopicId.value) return
  await runApi(async () => {
    const data = await resumeGugaWorkflow(currentThreadId.value, 'select_topic', {
      selected_topic_id: selectedTopicId.value
    })
    applyWorkflowResponse(data)
    await syncCurrentState()
    await refreshList()
  })
}

async function submitReview(action) {
  if (!currentThreadId.value) return
  await runApi(async () => {
    const data = await resumeGugaWorkflow(currentThreadId.value, action, { feedback: '' })
    applyWorkflowResponse(data)
    await syncCurrentState()
    await refreshList()
  })
}

async function openThread(threadId) {
  await runApi(async () => {
    resetTask()
    const data = await getGugaWorkflowState(threadId)
    applyWorkflowResponse(data)
    activeOutputTab.value = refs.article_ref ? 'article' : outputTabs.value[0]?.id || 'article'
    await loadActiveOutput()
  })
}

async function syncCurrentState() {
  if (!currentThreadId.value) return
  const state = await getGugaWorkflowState(currentThreadId.value)
  applyWorkflowResponse(state)
}

async function selectOutputTab(tabId) {
  activeOutputTab.value = tabId
  await loadActiveOutput()
}

async function selectRefOutput(item) {
  const existing = outputTabs.value.find(tab => tab.ref === item.value)
  if (existing) {
    await selectOutputTab(existing.id)
    return
  }
  await loadArtifact(item.value)
}

async function loadActiveOutput() {
  if (!activeTab.value?.ref) return
  await loadArtifact(activeTab.value.ref)
}

async function loadArtifact(ref) {
  if (!ref || outputCache[ref]) return
  outputLoading.value = true
  try {
    outputCache[ref] = await getGugaArtifact(ref)
  } catch (error) {
    apiError.value = formatApiError(error)
  } finally {
    outputLoading.value = false
  }
}

function startManualEdit() {
  if (!canReviseActiveCopy.value) return
  editableOutputText.value = activeOutputText.value
  isEditingOutput.value = true
  outputEditStatus.value = ''
  outputEditError.value = ''
}

function cancelManualEdit() {
  isEditingOutput.value = false
  editableOutputText.value = ''
  isSavingManualEdit.value = false
}

async function saveManualEdit() {
  const ref = currentCopyRef.value
  const text = editableOutputText.value
  if (!ref || !text.trim() || !activeOutput.value) return
  isSavingManualEdit.value = true
  outputEditStatus.value = ''
  outputEditError.value = ''
  try {
    await saveGugaArtifact(
      ref,
      text,
      activeOutput.value.version || null,
      '产品台手动编辑当前文案',
      '产品台手动编辑版'
    )
    outputCache[ref] = await getGugaArtifact(ref)
    await refreshOutputHistory()
    isEditingOutput.value = false
    editableOutputText.value = ''
    outputEditStatus.value = '已保存当前文案；没有重新生成，也没有调用模型。'
  } catch (error) {
    outputEditError.value = formatApiError(error)
  } finally {
    isSavingManualEdit.value = false
  }
}

function openCoverLightbox(url, label = '封面图片') {
  if (!url) return
  expandedCoverImage.value = { url, label }
}

function closeCoverLightbox() {
  expandedCoverImage.value = null
}

async function copyActiveOutput() {
  if (!activeOutputText.value) return
  await copyText(activeOutputText.value)
}

async function copyText(text) {
  const value = String(text || '')
  if (!value) return
  await navigator.clipboard?.writeText(value)
}

async function refreshProviderModeStatus() {
  providerStatusError.value = ''
  try {
    providerConfigStatus.value = await getGugaProviderStatus()
  } catch (error) {
    providerStatusError.value = formatApiError(error)
    providerConfigStatus.value = {}
  }
}

async function runApi(task, options = {}) {
  isLoading.value = true
  if (!options.quiet) apiError.value = ''
  try {
    await task()
    apiError.value = ''
  } catch (error) {
    apiError.value = formatApiError(error)
  } finally {
    isLoading.value = false
  }
}

function applyWorkflowResponse(data) {
  const values = data.values || data
  currentThreadId.value = data.thread_id || values.thread_id || currentThreadId.value
  currentTaskId.value = data.task_id || values.task_id || currentTaskId.value
  status.value = data.status || values.status || status.value
  interruptInfo.value = data.interrupt_info ?? null
  isCompleted.value = Boolean(data.is_completed ?? false)

  if (data.topic_candidates || values.topic_candidates) {
    topicCandidates.value = data.topic_candidates || values.topic_candidates || []
  }
  if (values.selected_topic && Object.keys(values.selected_topic).length) {
    selectedTopic.value = values.selected_topic
    selectedTopicId.value = values.selected_topic.id || selectedTopicId.value
  }

  refs.research_bundle_ref = values.research_bundle_ref || refs.research_bundle_ref
  refs.agent_brief_ref = values.agent_brief_ref || values.agentBriefRef || refs.agent_brief_ref
  refs.article_ref = values.article_ref || refs.article_ref
  refs.platform_draft_refs = values.platform_draft_refs || refs.platform_draft_refs || {}
  refs.quality_report_ref = values.quality_report_ref || refs.quality_report_ref
  refs.visual_plan_ref = values.visual_plan_ref || refs.visual_plan_ref
  refs.publish_package_ref = values.publish_package_ref || refs.publish_package_ref
  qualitySummary.value = values.quality_summary || qualitySummary.value || {}
  workflowPrePublishGate.value = values.pre_publish_gate || values.prePublishGate || workflowPrePublishGate.value || {}
  workflowMetadata.value = values.metadata || workflowMetadata.value || {}
  providerStatus.value = values.provider_status || values.providerStatus || providerStatus.value || {}
  realArticleMetadata.value = values.writer_metadata || values.writerMetadata || realArticleMetadata.value || {}
  platformWriterMetadata.value = values.platform_writer_metadata || values.platformWriterMetadata || platformWriterMetadata.value || {}
  imageMetadata.value = values.image_metadata || values.imageMetadata || imageMetadata.value || {}
  generatedAssets.value = values.generated_assets || generatedAssets.value || []
  publishTargets.value = values.publish_targets || publishTargets.value || []
  errors.value = values.errors || errors.value || []
}

function resetTask() {
  currentThreadId.value = ''
  currentTaskId.value = ''
  status.value = ''
  topicCandidates.value = []
  selectedTopicId.value = ''
  selectedTopic.value = {}
  interruptInfo.value = null
  isCompleted.value = false
  qualitySummary.value = {}
  workflowPrePublishGate.value = {}
  workflowMetadata.value = {}
  providerStatus.value = {}
  agentBrief.value = null
  agentBriefStatus.value = ''
  agentBriefError.value = ''
  outputFeedback.value = ''
  outputRevisionStatus.value = ''
  outputRevisionError.value = ''
  outputRevisionAction.value = ''
  outputEditStatus.value = ''
  outputEditError.value = ''
  cancelManualEdit()
  closeCoverLightbox()
  resetOutputHistory()
  realArticleMetadata.value = {}
  realArticleError.value = ''
  realPackageError.value = ''
  platformWriterMetadata.value = {}
  imageMetadata.value = {}
  generatedAssets.value = []
  publishTargets.value = []
  errors.value = []
  refs.agent_brief_ref = ''
  refs.research_bundle_ref = ''
  refs.article_ref = ''
  refs.quality_report_ref = ''
  refs.visual_plan_ref = ''
  refs.publish_package_ref = ''
  refs.platform_draft_refs = {}
  Object.keys(outputCache).forEach(key => delete outputCache[key])
}

function formatApiError(error) {
  const detail = error?.response?.data?.detail
  if (detail) {
    if (typeof detail === 'string') return detail
    if (detail.user_message) return detail.user_message
    const providerError = detail.writer_metadata?.provider_error
    if (detail.message === 'Cover revision failed; original visual plan was not changed') {
      return [
        '封面图片修改失败，原来的封面方案没有被覆盖。',
        detail.error ? `原因：${detail.error}` : '',
        '当前内容仍然保留，可以调整提示词后稍后重试。',
      ].filter(Boolean).join(' ')
    }
    if (detail.message === 'Sonnet revision failed; original artifact was not changed') {
      return [
        '文案修改失败，当前文案没有被覆盖。',
        detail.error ? `原因：${detail.error}` : '',
        '当前内容仍然保留，可以稍后重试。',
      ].filter(Boolean).join(' ')
    }
    if (detail.message === 'Sonnet real article generation did not produce a real article') {
      return [
        'Sonnet 上游在生成主稿时断开了连接，本次没有拿到可用主稿。',
        detail.stopped_before_platforms ? '系统已停止后续平台稿和封面调用，避免继续消耗额度。' : '',
        providerError ? `上游错误：${providerError}` : '',
      ].filter(Boolean).join(' ')
    }
    if (detail.message) return String(detail.message)
    if (detail.platform_errors?.length) return '部分平台稿没有成功生成真实内容，请稍后重试。'
    return '请求失败，但后端返回了无法直接展示的结构化错误。'
  }
  if (error?.message === 'Network Error' || error?.code === 'ERR_NETWORK') {
    return '无法连接后端。请先启动 FastAPI，推荐端口 8201。'
  }
  return error?.message || '未知 API 错误'
}

function formatCoverRevisionError(error) {
  const detail = error?.response?.data?.detail
  if (!detail || typeof detail === 'string') return formatApiError(error)
  const providerError = detail.provider_error || {}
  const parts = [
    detail.message || '封面图片修改失败，原来的封面方案没有被覆盖。',
  ]
  if (detail.error) parts.push(`原因：${detail.error}`)
  if (providerError.error_type) parts.push(`上游类型：${providerError.error_type}`)
  if (providerError.http_status) parts.push(`HTTP 状态：${providerError.http_status}`)
  if (providerError.response_text_preview) parts.push(`上游返回：${providerError.response_text_preview}`)
  if (detail.suggestion) {
    parts.push(`建议：${detail.suggestion}`)
  } else {
    parts.push('当前内容仍然保留，可以稍后重试。')
  }
  return parts.filter(Boolean).join(' ')
}

function mergedProviderStatus(kind) {
  return {
    ...(providerStatus.value?.[kind] || {}),
    ...(providerConfigStatus.value?.[kind] || {}),
  }
}

onMounted(() => {
  refreshProviderModeStatus()
  refreshList()
})
</script>

<style scoped>
.ops-shell {
  --ink: #151713;
  --muted: #6c7068;
  --paper: #f3f5f1;
  --panel: #ffffff;
  --line: #d6ddd2;
  --strong: #262721;
  --blue: #2456c6;
  --green: #2e7650;
  --gold: #a36925;
  --red: #b43d32;
  min-height: 100vh;
  overflow-x: hidden;
  background:
    linear-gradient(90deg, rgba(31, 42, 35, 0.045) 1px, transparent 1px),
    linear-gradient(0deg, rgba(31, 42, 35, 0.045) 1px, transparent 1px),
    var(--paper);
  background-size: 28px 28px;
  color: var(--ink);
  font-family: "Microsoft YaHei", "Noto Sans SC", "Segoe UI", sans-serif;
  padding: 16px 28px;
}

.ops-topbar {
  min-height: 58px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  border: 1px solid var(--strong);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 5px 5px 0 rgba(21, 23, 19, 0.1);
  padding: 9px 12px;
}

.topbar-brand {
  min-width: 270px;
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr);
  gap: 10px;
  align-items: center;
}

.brand-mark {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 1px solid var(--strong);
  border-radius: 8px;
  background: #20221e;
  color: #f8f4e9;
  box-shadow: 3px 3px 0 rgba(21, 23, 19, 0.16);
  font-size: 13px;
  font-weight: 900;
}

.topbar-brand p {
  margin-top: 2px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.25;
}

.topbar-nav {
  display: flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #f7f8f4;
  padding: 4px;
}

.topbar-nav button,
.topbar-nav a {
  min-height: 31px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  padding: 0 13px;
  font-size: 12px;
  font-weight: 900;
  text-decoration: none;
  cursor: pointer;
}

.topbar-nav button.active {
  background: #e8eefc;
  color: var(--blue);
  box-shadow: inset 0 0 0 1px rgba(36, 86, 198, 0.12);
}

.topbar-nav a:hover,
.topbar-nav button:not(.active):hover {
  background: #fff;
  color: var(--strong);
}

.topbar-actions {
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.eyebrow,
.panel-title span,
.agent-header span,
.source-composer label,
.detail-grid span,
.cover-preview span,
.package-group-head span {
  color: var(--gold);
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0;
  text-transform: uppercase;
}

.agent-header span {
  text-transform: none;
}

.ops-topbar h1 {
  margin: 0;
  font-size: 18px;
  line-height: 1.15;
  letter-spacing: 0;
}

.topbar-status {
  min-width: 146px;
  min-height: 42px;
  display: grid;
  grid-template-columns: 12px minmax(0, 1fr);
  gap: 4px 9px;
  align-items: center;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfcf9;
  padding: 7px 9px;
}

.topbar-status strong,
.topbar-status small {
  min-width: 0;
  overflow-wrap: anywhere;
}

.topbar-status small {
  grid-column: 2;
  color: var(--muted);
  font-size: 12px;
}

.provider-mode-banner {
  display: grid;
  gap: 6px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 11px 12px;
}

.provider-mode-banner strong {
  color: var(--strong);
  font-size: 14px;
  line-height: 1.35;
}

.provider-mode-banner p,
.provider-mode-banner small {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.provider-mode-banner.safe {
  border-color: rgba(36, 86, 198, 0.34);
  background: #f3f6ff;
}

.provider-mode-banner.cost {
  border-color: rgba(180, 61, 50, 0.34);
  background: #fff6f4;
}

.provider-mode-banner.idle,
.provider-mode-banner.warning {
  border-color: rgba(163, 105, 37, 0.34);
  background: #fff9eb;
}

.source-audit-banner {
  display: grid;
  gap: 5px;
  border: 1px solid rgba(163, 105, 37, 0.24);
  border-radius: 8px;
  background: #fffdf4;
  padding: 9px 10px;
}

.source-audit-banner strong {
  color: var(--strong);
  font-size: 13px;
  line-height: 1.35;
}

.source-audit-banner p {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.system-status-toggle {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
  align-items: center;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 9px 10px;
}

.system-status-toggle span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
}

.system-status-toggle strong {
  display: block;
  margin-top: 2px;
  color: var(--strong);
  font-size: 13px;
  line-height: 1.35;
}

.system-status-toggle p {
  margin-top: 2px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
}

.system-status-detail {
  display: grid;
  gap: 8px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 8px;
}

.status-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--muted);
}

.status-dot.ready {
  background: var(--green);
}

.status-dot.error {
  background: var(--red);
}

.error-banner {
  margin-top: 14px;
  border: 1px solid rgba(180, 61, 50, 0.42);
  border-radius: 8px;
  background: #fff6f1;
  padding: 12px 14px;
}

.error-banner p {
  margin-top: 5px;
  color: var(--red);
  font-size: 13px;
}

.studio-grid {
  height: calc(100vh - 100px);
  min-height: 650px;
  display: grid;
  grid-template-columns: minmax(245px, 0.72fr) minmax(450px, 0.96fr) minmax(440px, 1.34fr);
  gap: 10px;
  margin-top: 10px;
}

.progress-panel,
.agent-panel,
.output-panel {
  min-width: 0;
  min-height: 0;
  border: 1px solid var(--strong);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.96);
  padding: 12px;
}

.progress-panel,
.output-panel {
  overflow: auto;
}

.agent-panel {
  display: flex;
  flex-direction: column;
  gap: 7px;
  overflow: hidden;
}

.provider-summary {
  display: grid;
  gap: 8px;
}

.provider-summary-card {
  border: 1px solid rgba(156, 120, 44, 0.18);
  border-radius: 8px;
  background: #fffdf8;
  padding: 9px;
}

.provider-summary-card span,
.provider-summary-card small {
  display: block;
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  line-height: 1.45;
}

.provider-summary-card strong {
  display: block;
  margin: 3px 0;
  color: var(--ink);
  font-size: 14px;
}

.provider-summary-card.pass {
  border-color: rgba(34, 139, 86, 0.25);
  background: #f2fbf5;
}

.provider-summary-card.review {
  border-color: rgba(216, 133, 42, 0.22);
  background: #fff8ef;
}

.panel-title,
.agent-header,
.output-toolbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.panel-title strong,
.agent-header strong {
  display: block;
  margin-top: 3px;
  font-size: 14px;
  line-height: 1.35;
}

.progress-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 8px 0 10px;
  padding: 0;
}

.progress-list li {
  display: grid;
  grid-template-columns: 14px minmax(0, 1fr);
  gap: 8px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 8px;
}

.step-marker {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  margin-top: 5px;
  background: var(--muted);
}

.progress-list li.done .step-marker {
  background: var(--green);
}

.progress-list li.active {
  border-color: rgba(183, 117, 43, 0.62);
  background: #fff8ec;
}

.progress-list li.active .step-marker {
  background: var(--gold);
}

.progress-list strong {
  font-size: 13px;
}

.progress-list p {
  margin-top: 2px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.42;
}

.progress-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.progress-summary div {
  min-height: 46px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #20221e;
  color: #f8f4e9;
  padding: 8px;
}

.progress-summary span {
  color: #c9c3b6;
  font-size: 10px;
  font-weight: 800;
}

.progress-summary strong {
  font-size: 15px;
  overflow-wrap: anywhere;
}

.task-library {
  display: grid;
  gap: 8px;
  border-top: 1px solid var(--line);
  margin-top: 10px;
  padding-top: 10px;
}

.task-library.standalone {
  min-height: 100%;
  border-top: 0;
  margin-top: 0;
  padding-top: 0;
}

.task-library-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.task-library-head span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.task-library-head strong {
  display: block;
  margin-top: 2px;
  color: var(--strong);
  font-size: 13px;
  line-height: 1.35;
}

.task-library-actions {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.task-library-health {
  border: 1px solid var(--line);
  border-radius: 7px;
  background: #fbfaf5;
  padding: 7px 8px;
}

.task-library-health span {
  display: block;
  font-size: 10px;
  font-weight: 900;
}

.task-library-health p,
.task-library-health small {
  display: block;
  margin-top: 3px;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.35;
}

.task-library-health.ok {
  border-color: rgba(46, 118, 80, 0.24);
  background: #f2f8f0;
}

.task-library-health.ok span {
  color: var(--green);
}

.task-library-health.empty {
  border-color: rgba(163, 105, 37, 0.24);
  background: #fff8ec;
}

.task-library-health.empty span {
  color: var(--gold);
}

.task-library-health.error {
  border-color: rgba(180, 61, 50, 0.28);
  background: #fff3f0;
}

.task-library-health.error span {
  color: var(--red);
}

.task-library-search {
  width: 100%;
  min-height: 30px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: #fffdf8;
  padding: 0 9px;
  color: var(--ink);
  font-size: 11px;
  font-weight: 800;
}

.task-library-search:focus {
  outline: 2px solid rgba(36, 86, 198, 0.18);
  border-color: rgba(36, 86, 198, 0.45);
}

.task-filter-tabs {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 4px;
}

.task-filter-tabs button {
  min-height: 26px;
  border-color: var(--line);
  background: #fbfaf5;
  color: var(--muted);
  padding: 0 4px;
  font-size: 10px;
  white-space: nowrap;
}

.task-filter-tabs button.active {
  border-color: rgba(36, 86, 198, 0.42);
  background: #eef3ff;
  color: var(--blue);
}

.task-library-list {
  display: grid;
  gap: 6px;
  max-height: 340px;
  overflow: auto;
  padding-right: 2px;
}

.task-library.standalone .task-library-list {
  max-height: calc(100vh - 316px);
}

.task-library-card {
  display: grid;
  gap: 6px;
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 8px;
  color: var(--ink);
  text-align: left;
  box-shadow: none;
}

.task-library-card:hover,
.task-library-card.active {
  border-color: rgba(36, 86, 198, 0.36);
  background: #f4f7ff;
}

.task-library-card.archived {
  background: #f4f1e9;
}

.task-card-main {
  display: grid;
  gap: 4px;
  border: 0;
  background: transparent;
  padding: 0;
  color: inherit;
  text-align: left;
  box-shadow: none;
}

.task-card-main:hover {
  transform: none;
  box-shadow: none;
}

.task-card-main span {
  width: fit-content;
  border-radius: 999px;
  background: rgba(36, 86, 198, 0.08);
  padding: 3px 7px;
  color: var(--blue);
  font-size: 10px;
  font-weight: 900;
}

.task-card-main strong {
  color: var(--strong);
  font-size: 12px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.task-card-main p {
  color: var(--muted);
  font-size: 11px;
  line-height: 1.4;
}

.task-card-main small {
  color: #787c72;
  font-size: 10px;
  line-height: 1.35;
}

.task-card-actions {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(42px, 1fr));
  gap: 4px;
}

.task-card-actions button {
  min-height: 24px;
  border-color: var(--line);
  background: #fffdf8;
  color: var(--muted);
  padding: 0 3px;
  font-size: 10px;
}

.task-card-actions button.danger {
  color: #a53b31;
}

.task-library-empty {
  color: var(--muted);
  font-size: 11px;
  line-height: 1.55;
}

button,
textarea {
  font: inherit;
}

button {
  border: 1px solid var(--strong);
  border-radius: 7px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 900;
  transition: transform 0.15s ease, box-shadow 0.15s ease, opacity 0.15s ease;
}

button:not(:disabled):hover {
  transform: translateY(-1px);
  box-shadow: 3px 3px 0 rgba(21, 23, 19, 0.12);
}

button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.primary-button,
.real-article-button,
.real-package-button,
.brief-button,
.brief-confirm-button,
.ghost-button {
  min-height: 34px;
  padding: 0 11px;
  font-size: 12px;
}

.brief-button {
  background: #2456c6;
  color: #f8fbff;
}

.brief-confirm-button {
  background: #205a3c;
  color: #f8fff8;
}

.real-article-button {
  background: #205a3c;
  color: #f8fff8;
}

.real-package-button {
  background: #7a3f18;
  color: #fff9f1;
}

.primary-button {
  background: var(--strong);
  color: #f8f4e9;
}

.ghost-button {
  background: #fbfaf5;
  color: var(--ink);
}

.ghost-button.small {
  min-height: 28px;
  padding: 0 10px;
  font-size: 12px;
}

.agent-thread {
  min-height: 0;
  max-height: none;
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #f7f4ea;
  padding: 14px;
}

.agent-message {
  max-width: 86%;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  padding: 10px 12px;
}

.agent-message.user {
  align-self: flex-end;
  border-color: rgba(36, 86, 198, 0.28);
  background: #f2f5ff;
}

.agent-message span {
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.agent-message p {
  margin-top: 5px;
  font-size: 13px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.understanding-card {
  display: grid;
  gap: 8px;
  margin-top: 10px;
  border-top: 1px solid var(--line);
  padding-top: 10px;
}

.understanding-card div {
  border: 1px solid rgba(36, 86, 198, 0.16);
  border-radius: 8px;
  background: #fbfcff;
  padding: 9px;
}

.understanding-card strong {
  display: block;
  color: var(--strong);
  font-size: 12px;
}

.understanding-card ul {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 7px 0 0;
  padding: 0;
  list-style: none;
}

.understanding-card li {
  border: 1px solid rgba(36, 86, 198, 0.22);
  border-radius: 999px;
  background: #f2f5ff;
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
  padding: 4px 8px;
}

.agent-brief-card {
  display: grid;
  gap: 9px;
  margin-top: 10px;
  border: 1px solid rgba(46, 118, 80, 0.26);
  border-radius: 10px;
  background: #fbfffb;
  padding: 10px;
  box-shadow: 0 10px 24px rgba(26, 72, 48, 0.08);
}

.brief-card-header {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid rgba(46, 118, 80, 0.18);
  padding-bottom: 8px;
}

.brief-card-header span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.brief-card-header strong {
  display: block;
  margin-top: 3px;
  font-size: 15px;
}

.brief-card-header p {
  max-width: 230px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
  text-align: right;
}

.agent-brief-card > div,
.agent-brief-card section {
  border: 1px solid rgba(46, 118, 80, 0.18);
  border-radius: 8px;
  background: #fbfffb;
  padding: 9px;
}

.agent-brief-card strong {
  color: var(--strong);
  font-size: 12px;
}

.agent-brief-card p {
  margin: 5px 0 0;
  font-size: 12px;
  line-height: 1.6;
}

.brief-outline {
  margin: 6px 0 0;
  padding-left: 18px;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.6;
}

.brief-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  border: 0 !important;
  background: transparent !important;
  padding: 0 !important;
}

.brief-grid span,
.brief-risks span {
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.brief-grid p strong {
  margin-right: 4px;
}

.brief-questions {
  margin: 0;
  padding-left: 18px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.65;
}

.brief-card-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  border-top: 1px solid rgba(46, 118, 80, 0.18);
  padding-top: 8px;
}

.brief-card-actions small {
  flex: 1;
  min-width: 180px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
}

.source-composer {
  flex: 0 0 auto;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffdf8;
  padding: 7px;
}

.source-composer label {
  display: block;
  margin-bottom: 6px;
  font-size: 12px;
}

.source-composer textarea {
  width: 100%;
  min-height: 58px;
  max-height: 104px;
  resize: vertical;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.42;
  padding: 7px 9px;
}

.composer-actions {
  display: grid;
  grid-template-columns: 1fr 1.08fr 104px;
  align-items: flex-start;
  gap: 6px;
  margin-top: 6px;
}

.action-choice {
  min-width: 0;
  width: 100%;
  display: grid;
  gap: 3px;
}

.action-choice button {
  width: 100%;
}

.action-choice small {
  color: var(--muted);
  font-size: 10px;
  font-weight: 700;
  line-height: 1.35;
}

.action-choice-primary {
  width: 100%;
}

.real-package-choice {
  width: 100%;
}

.demo-load-button {
  width: 104px;
  flex: 0 0 auto;
}

.stage-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  border-top: 1px solid var(--line);
  padding-top: 10px;
}

.stage-actions small {
  color: var(--muted);
  font-size: 11px;
  font-weight: 700;
  line-height: 1.45;
}

.stage-button {
  min-height: 34px;
  background: #205a3c;
  color: #f8fff8;
  padding: 0 11px;
  font-size: 12px;
}

.agent-brief-status,
.agent-brief-error {
  margin: 6px 0 0;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.agent-brief-status {
  color: var(--green);
  font-weight: 800;
}

.agent-brief-error {
  color: var(--red);
  font-weight: 800;
}

.platform-tabs {
  display: flex;
  gap: 4px;
  overflow-x: auto;
  margin: 6px 0;
  padding-bottom: 2px;
}

.platform-tabs button,
.planned-tabs button {
  min-height: 24px;
  white-space: nowrap;
  border-color: var(--line);
  background: #fbfcf9;
  color: var(--muted);
  padding: 0 7px;
  font-size: 10px;
}

.platform-tabs button.active {
  border-color: var(--strong);
  background: var(--strong);
  color: #f8f4e9;
}

.empty-output {
  border: 1px dashed var(--line);
  border-radius: 8px;
  background: #fbfcf9;
  padding: 14px;
}

.planned-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  overflow-x: auto;
  margin-bottom: 12px;
}

.planned-tabs button {
  min-height: 28px;
  opacity: 0.7;
  padding: 0 9px;
  font-size: 11px;
}

.empty-output p {
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.quality-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
  margin-bottom: 9px;
}

.quality-card,
.quality-mini-card {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 8px;
}

.quality-card.pass,
.quality-mini-card.pass {
  border-color: rgba(46, 118, 80, 0.32);
  background: #f3fbf5;
}

.quality-card.review,
.quality-mini-card.review {
  border-color: rgba(163, 105, 37, 0.34);
  background: #fff8ec;
}

.quality-card.fail,
.quality-mini-card.fail {
  border-color: rgba(180, 61, 50, 0.34);
  background: #fff4f1;
}

.quality-card span,
.quality-mini-card span {
  color: var(--muted);
  font-size: 10px;
  font-weight: 900;
}

.quality-card strong,
.quality-mini-card strong {
  display: block;
  margin-top: 3px;
  font-size: 14px;
  line-height: 1.25;
}

.quality-card p,
.quality-mini-card p {
  margin-top: 4px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
}

.fact-risk-panel {
  display: grid;
  gap: 10px;
  border: 1px solid rgba(36, 86, 198, 0.18);
  border-radius: 8px;
  background: #f8fbff;
  padding: 12px;
  margin-bottom: 12px;
}

.fact-risk-head {
  display: grid;
  gap: 4px;
}

.fact-risk-head span {
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
  text-transform: uppercase;
}

.fact-risk-head strong {
  font-size: 13px;
  line-height: 1.55;
}

.fact-risk-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.fact-risk-stats div {
  border: 1px solid rgba(36, 86, 198, 0.12);
  border-radius: 8px;
  background: #fff;
  padding: 10px;
}

.fact-risk-stats span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.fact-risk-stats strong {
  display: block;
  margin-top: 4px;
  font-size: 15px;
}

.fact-risk-list {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.fact-risk-list li {
  display: grid;
  gap: 4px;
  border-left: 3px solid rgba(36, 86, 198, 0.32);
  background: #fff;
  border-radius: 8px;
  padding: 9px 11px;
}

.fact-risk-list strong {
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
}

.fact-risk-list span {
  color: var(--ink);
  font-size: 12px;
  line-height: 1.55;
}

.fact-risk-warning {
  color: var(--red);
  font-size: 12px;
  line-height: 1.6;
}

.pre-publish-panel {
  display: grid;
  gap: 7px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
  margin-bottom: 9px;
}

.pre-publish-panel.pass {
  border-color: rgba(46, 118, 80, 0.32);
  background: #f3fbf5;
}

.pre-publish-panel.review {
  border-color: rgba(163, 105, 37, 0.34);
  background: #fff8ec;
}

.pre-publish-panel.fail {
  border-color: rgba(180, 61, 50, 0.34);
  background: #fff4f1;
}

.pre-publish-head {
  display: grid;
  gap: 4px;
}

.pre-publish-head span {
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
  text-transform: uppercase;
}

.pre-publish-head strong {
  font-size: 14px;
  line-height: 1.35;
}

.pre-publish-panel p {
  color: var(--muted);
  font-size: 11px;
  line-height: 1.5;
}

.pre-publish-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.pre-publish-chips span {
  border: 1px solid rgba(21, 23, 19, 0.13);
  border-radius: 999px;
  background: #fff;
  color: var(--ink);
  font-size: 10px;
  font-weight: 900;
  padding: 3px 7px;
}

.output-reader {
  display: flex;
  min-height: 0;
  flex-direction: column;
  gap: 10px;
}

.product-output-workspace {
  height: min(720px, calc(100vh - 210px));
}

.output-toolbar {
  align-items: center;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 8px 10px;
}

.product-toolbar {
  min-height: 34px;
  flex: 0 0 auto;
  background: #fffdf8;
}

.toolbar-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 5px;
}

.toolbar-actions .ghost-button.small {
  min-height: 24px;
  padding: 0 8px;
  font-size: 11px;
}

.output-toolbar span {
  min-width: 0;
  overflow-wrap: anywhere;
  color: var(--muted);
  font-size: 12px;
  font-weight: 800;
}

.real-article-error,
.real-article-meta {
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 10px 12px;
}

.real-article-error {
  background: #fff5f2;
  border-color: rgba(180, 61, 50, 0.38);
}

.real-article-error strong {
  color: var(--red);
  font-size: 13px;
}

.real-article-error p {
  margin-top: 5px;
  color: var(--red);
  font-size: 12px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.real-article-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  align-items: center;
  background: #f2fbf5;
  border-color: rgba(46, 118, 80, 0.34);
}

.real-article-meta.placeholder {
  background: #fff5f2;
  border-color: rgba(180, 61, 50, 0.38);
}

.real-article-meta strong,
.real-article-meta span {
  font-size: 12px;
  line-height: 1.45;
}

.real-article-meta strong {
  color: var(--green);
}

.real-article-meta.placeholder strong {
  color: var(--red);
}

.real-article-meta span {
  border: 1px solid rgba(46, 118, 80, 0.2);
  border-radius: 999px;
  background: #fff;
  color: var(--muted);
  font-weight: 800;
  padding: 4px 8px;
  overflow-wrap: anywhere;
}

.product-empty-technical {
  border: 1px dashed rgba(36, 86, 198, 0.3);
  border-radius: 8px;
  background: #f6f8ff;
  padding: 12px;
}

.product-empty-technical strong {
  display: block;
  color: var(--strong);
  font-size: 15px;
}

.product-empty-technical p {
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.productized-output-card {
  min-height: 0;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffefb;
}

.platform-cover-stage {
  display: grid;
  gap: 9px;
  border-bottom: 1px solid var(--line);
  background: #f7f4eb;
  padding: 12px;
}

.platform-cover-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.platform-cover-head span {
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.platform-cover-head strong {
  color: var(--muted);
  font-size: 12px;
}

.platform-cover-button,
.cover-image-button {
  display: block;
  width: 100%;
  border: 0;
  border-radius: 8px;
  background: transparent;
  padding: 0;
  cursor: zoom-in;
  box-shadow: none;
}

.platform-cover-button:not(:disabled):hover,
.cover-image-button:not(:disabled):hover {
  transform: none;
  box-shadow: none;
}

.platform-cover-button:focus-visible,
.cover-image-button:focus-visible {
  outline: 2px solid var(--blue);
  outline-offset: 3px;
}

.platform-cover-image {
  display: block;
  width: 100%;
  max-height: 240px;
  object-fit: contain;
  border: 1px solid rgba(21, 23, 19, 0.14);
  border-radius: 8px;
  background: #eeebe2;
}

.platform-cover-plan {
  border: 1px dashed rgba(21, 23, 19, 0.18);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.72);
  padding: 12px;
}

.platform-cover-plan strong {
  display: block;
  color: var(--strong);
  font-size: 16px;
  line-height: 1.35;
}

.platform-cover-plan p {
  margin-top: 6px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
  max-height: 96px;
  overflow: auto;
}

.platform-product-head {
  display: grid;
  gap: 7px;
  border-bottom: 1px solid var(--line);
  padding: 14px 16px;
}

.platform-product-head span {
  width: fit-content;
  border: 1px solid rgba(21, 23, 19, 0.14);
  border-radius: 999px;
  background: #fff;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
  padding: 4px 8px;
}

.platform-product-head h2 {
  color: var(--strong);
  font-size: 20px;
  line-height: 1.34;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.platform-product-head p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.platform-product-body {
  padding: 14px 16px;
  font-size: 13px;
}

.platform-product-body.body-article {
  padding: 16px 18px;
}

.productized-output-card .article-block {
  font-size: 13px;
  line-height: 1.78;
}

.productized-output-card .article-block + .article-block {
  margin-top: 9px;
}

.productized-output-card .article-block.h1 {
  font-size: 19px;
}

.productized-output-card .article-block.h2 {
  margin-top: 14px;
  padding-top: 10px;
  font-size: 16px;
}

.productized-output-card .article-block.h3 {
  font-size: 14px;
}

.platform-product-footer {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  border-top: 1px solid var(--line);
  background: #fbfaf5;
  padding: 12px;
}

.platform-product-footer article {
  min-width: 0;
  border: 1px solid rgba(21, 23, 19, 0.1);
  border-radius: 8px;
  background: #fff;
  padding: 9px;
}

.platform-product-footer span {
  display: block;
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.platform-product-footer strong {
  display: block;
  margin-top: 4px;
  overflow-wrap: anywhere;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.4;
}

.product-article {
  background: #fffefb;
}

.product-article .platform-product-head {
  background: linear-gradient(180deg, #fffdf7, #fffefb);
}

.product-xhs {
  background: #fff8fa;
}

.product-xhs .platform-cover-stage,
.product-xhs .platform-product-head {
  background: #fff1f6;
}

.product-xhs .platform-product-head span,
.product-xhs .tag-row span {
  border-color: rgba(213, 72, 116, 0.24);
  color: #b72d5d;
}

.product-wechat {
  background: #fffefb;
}

.product-wechat .platform-cover-stage,
.product-wechat .platform-product-head {
  background: #f4fbf5;
}

.product-wechat .platform-product-head span {
  color: var(--green);
}

.product-douyin {
  background: #fbfbfd;
}

.product-douyin .platform-cover-stage,
.product-douyin .platform-product-head {
  background: #20221e;
  color: #f8f4e9;
}

.product-douyin .platform-product-head h2,
.product-douyin .platform-cover-head strong {
  color: #f8f4e9;
}

.product-douyin .platform-product-head p,
.product-douyin .platform-cover-head span {
  color: #f1c46a;
}

.product-thread {
  background: #f7f9ff;
}

.product-thread .platform-cover-stage,
.product-thread .platform-product-head {
  background: #eef3ff;
}

.product-thread .platform-product-head span {
  color: var(--blue);
}

.agent-feedback-panel {
  display: grid;
  gap: 10px;
  margin-top: 12px;
  border: 1px solid rgba(36, 86, 198, 0.24);
  border-radius: 8px;
  background: #f6f8ff;
  padding: 12px;
}

.feedback-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.feedback-head span,
.feedback-field span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.feedback-head strong {
  display: block;
  margin-top: 3px;
  color: var(--strong);
  font-size: 14px;
}

.feedback-head small {
  max-width: 220px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
}

.feedback-field {
  display: grid;
  gap: 6px;
}

.feedback-field select {
  min-height: 36px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: #fff;
  color: var(--ink);
  padding: 0 9px;
}

.agent-feedback-panel textarea {
  width: 100%;
  resize: vertical;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fff;
  color: var(--ink);
  font-size: 13px;
  line-height: 1.65;
  padding: 10px;
}

.feedback-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.feedback-actions .primary-button,
.feedback-actions .ghost-button,
.feedback-actions .image-action-button,
.manual-edit-actions .primary-button,
.manual-edit-actions .ghost-button {
  min-height: 30px;
  padding: 0 10px;
  font-size: 11px;
}

.image-action-button {
  border: 1px solid rgba(199, 124, 40, 0.34);
  border-radius: 7px;
  background: #fff7ed;
  color: #8a4a0d;
  cursor: pointer;
  font-size: 11px;
  font-weight: 900;
  padding: 0 10px;
}

.image-action-button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.revision-status,
.revision-error {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  font-weight: 800;
}

.revision-status {
  color: var(--green);
}

.revision-error {
  color: var(--red);
}

.inline-edit-status {
  border: 1px solid rgba(46, 118, 80, 0.22);
  border-radius: 8px;
  background: #f4fbf5;
  padding: 7px 9px;
}

.inline-edit-status.revision-error {
  border-color: rgba(180, 61, 50, 0.28);
  background: #fff5f2;
}

.manual-edit-panel {
  display: grid;
  gap: 9px;
  border: 1px solid rgba(36, 86, 198, 0.22);
  border-radius: 8px;
  background: #f7f9ff;
  padding: 10px;
}

.manual-edit-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.manual-edit-head span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.manual-edit-head strong {
  display: block;
  margin-top: 2px;
  color: var(--strong);
  font-size: 14px;
}

.manual-edit-head small {
  max-width: 260px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
  text-align: right;
}

.manual-output-editor {
  width: 100%;
  min-height: 320px;
  max-height: 58vh;
  resize: vertical;
  border: 1px solid rgba(36, 86, 198, 0.2);
  border-radius: 8px;
  background: #fff;
  color: var(--ink);
  font-size: 13px;
  line-height: 1.72;
  padding: 11px;
}

.manual-edit-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.revision-history-panel {
  display: grid;
  gap: 10px;
  border-top: 1px solid rgba(36, 86, 198, 0.16);
  padding-top: 12px;
}

.revision-history-head,
.revision-diff-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.revision-history-head span,
.revision-diff-head span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.revision-history-head strong {
  display: block;
  margin-top: 2px;
  color: var(--strong);
  font-size: 13px;
}

.revision-history-empty {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.revision-history-body {
  display: grid;
  grid-template-columns: minmax(220px, 0.75fr) minmax(360px, 1.45fr);
  gap: 10px;
}

.revision-history-list {
  display: grid;
  gap: 6px;
  align-content: start;
}

.revision-history-list button {
  display: grid;
  gap: 3px;
  width: 100%;
  border-color: rgba(36, 86, 198, 0.14);
  background: #fffdf8;
  min-height: 66px;
  padding: 9px;
  color: var(--ink);
  text-align: left;
  box-shadow: none;
}

.revision-history-list button:hover {
  transform: none;
}

.revision-history-list button.active {
  border-color: rgba(36, 86, 198, 0.45);
  background: #eef3ff;
}

.revision-history-list span {
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
}

.revision-history-list strong {
  color: var(--strong);
  font-size: 12px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.revision-history-list small {
  color: var(--muted);
  font-size: 10px;
}

.revision-diff-card {
  min-width: 0;
  border: 1px solid rgba(36, 86, 198, 0.14);
  border-radius: 8px;
  background: #fffdf8;
  padding: 10px;
}

.danger-ghost {
  border-color: rgba(180, 61, 50, 0.28);
  color: var(--red);
}

.revision-diff-lines {
  display: grid;
  gap: 4px;
  max-height: 320px;
  overflow: auto;
  margin-top: 8px;
}

.revision-diff-line {
  border-left: 3px solid transparent;
  border-radius: 5px;
  padding: 4px 7px;
  color: var(--muted);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
  line-height: 1.45;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.revision-diff-line.add {
  border-left-color: rgba(46, 118, 80, 0.56);
  background: #f0fbf3;
  color: #1d5d3a;
}

.revision-diff-line.remove {
  border-left-color: rgba(180, 61, 50, 0.56);
  background: #fff1ed;
  color: #9f352b;
}

.revision-diff-line.context {
  background: #f7f8f3;
}

.revision-diff-line.meta {
  background: #f1f1ea;
  color: #7a7d73;
}

.content-preview,
.json-preview,
.cover-preview,
.package-preview {
  max-height: calc(100vh - 270px);
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffefb;
  padding: 18px;
}

.content-preview {
  display: block;
}

.longform-preview {
  background:
    linear-gradient(90deg, transparent 0 28px, rgba(36, 86, 198, 0.08) 28px 29px, transparent 29px),
    #fffefb;
  padding: 24px 24px 24px 44px;
}

.article-header {
  margin-bottom: 18px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 14px;
}

.article-header span,
.wechat-header span,
.douyin-cover-copy span {
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.article-header h2,
.wechat-header h2 {
  margin-top: 6px;
  font-size: 24px;
  line-height: 1.28;
}

.article-block {
  font-size: 14px;
  line-height: 1.9;
  overflow-wrap: anywhere;
}

.article-block + .article-block {
  margin-top: 11px;
}

.article-block.h1,
.article-block.h2,
.article-block.h3 {
  color: var(--strong);
  font-weight: 900;
  line-height: 1.35;
}

.article-block.h1 {
  font-size: 24px;
}

.article-block.h2 {
  margin-top: 18px;
  border-top: 1px solid var(--line);
  padding-top: 14px;
  font-size: 19px;
}

.article-block.h3 {
  font-size: 16px;
}

.article-block.li {
  border-left: 3px solid rgba(36, 86, 198, 0.32);
  padding-left: 10px;
  color: var(--muted);
}

.xhs-preview {
  background: #fff7f9;
}

.xhs-header {
  border: 1px solid rgba(213, 72, 116, 0.22);
  border-radius: 8px;
  background: #fff;
  padding: 14px;
}

.xhs-header strong {
  display: block;
  font-size: 22px;
  line-height: 1.28;
}

.xhs-header p {
  margin-top: 8px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.xhs-note-body {
  margin-top: 12px;
}

.xhs-preview .article-block.li,
.xhs-preview .article-block.p {
  border: 1px solid rgba(213, 72, 116, 0.16);
  border-left: 4px solid #d54874;
  border-radius: 8px;
  background: #fff;
  padding: 9px 11px;
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 14px;
}

.tag-row span {
  border: 1px solid rgba(213, 72, 116, 0.24);
  border-radius: 999px;
  background: #fff;
  color: #b72d5d;
  font-size: 12px;
  font-weight: 900;
  padding: 5px 9px;
}

.wechat-preview {
  background: #fffefb;
}

.wechat-header {
  margin-bottom: 18px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 16px;
}

.wechat-header p {
  margin-top: 9px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.75;
}

.wechat-preview .article-block.h2,
.wechat-preview .article-block.h3 {
  border-left: 4px solid var(--green);
  border-top: 0;
  padding-top: 0;
  padding-left: 10px;
}

.douyin-preview {
  background: #fbfbfd;
}

.douyin-cover-copy {
  border: 1px solid #20221e;
  border-radius: 8px;
  background: #20221e;
  color: #f8f4e9;
  padding: 14px;
}

.douyin-cover-copy span {
  color: #f1c46a;
}

.douyin-cover-copy strong {
  display: block;
  margin-top: 6px;
  font-size: 22px;
  line-height: 1.25;
}

.douyin-pages {
  display: grid;
  gap: 9px;
  margin-top: 12px;
}

.douyin-pages article {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fff;
  padding: 11px;
}

.douyin-pages span {
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.douyin-pages p,
.publish-note p {
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.65;
}

.publish-note {
  margin-top: 12px;
  border: 1px dashed rgba(36, 86, 198, 0.35);
  border-radius: 8px;
  background: #f2f5ff;
  padding: 11px;
}

.thread-preview {
  background: #f7f9ff;
}

.thread-list-preview {
  display: grid;
  gap: 10px;
}

.thread-list-preview article {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr);
  gap: 10px;
  border: 1px solid rgba(36, 86, 198, 0.18);
  border-radius: 8px;
  background: #fff;
  padding: 11px;
}

.thread-list-preview span {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 999px;
  background: var(--blue);
  color: #fff;
  font-size: 12px;
  font-weight: 900;
}

.thread-list-preview p {
  color: var(--ink);
  font-size: 13px;
  line-height: 1.7;
}

.json-preview pre {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: #f8f4e9;
  border-radius: 8px;
  background: #20221e;
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 12px;
  line-height: 1.7;
  padding: 14px;
}

.cover-preview {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cover-card,
.package-group {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 12px;
}

.cover-card-head,
.package-group-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.cover-card-head strong,
.package-group-head strong {
  color: var(--muted);
  font-size: 12px;
}

.cover-card h3 {
  margin-top: 8px;
  font-size: 19px;
  line-height: 1.28;
}

.cover-image-preview {
  display: block;
  width: 100%;
  max-height: 260px;
  object-fit: contain;
  margin-top: 10px;
  border: 1px solid rgba(36, 86, 198, 0.14);
  border-radius: 8px;
  background: #f3f1ea;
}

.cover-text-pack {
  margin-top: 10px;
  border: 1px solid rgba(36, 86, 198, 0.12);
  border-radius: 8px;
  background: #fff;
  padding: 9px;
}

.cover-text-pack span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.cover-text-pack p {
  margin-top: 5px;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.45;
}

.cover-text-pack strong {
  display: inline;
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

.cover-card dl {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin: 12px 0 0;
}

.cover-card dl div {
  border: 1px solid rgba(36, 86, 198, 0.12);
  border-radius: 8px;
  background: #fff;
  padding: 8px;
}

.cover-card dt {
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.cover-card dd {
  margin: 4px 0 0;
  color: var(--ink);
  font-size: 12px;
  font-weight: 900;
  overflow-wrap: anywhere;
}

.cover-preview strong {
  display: block;
  margin-top: 4px;
  font-size: 15px;
  line-height: 1.35;
}

.cover-preview p {
  margin-top: 7px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.cover-prompt {
  max-height: 140px;
  overflow: auto;
  border-left: 3px solid rgba(36, 86, 198, 0.28);
  padding-left: 10px;
}

.skip-note {
  border-radius: 8px;
  background: #fff6f1;
  color: var(--red) !important;
  padding: 8px;
}

.package-preview {
  display: grid;
  gap: 10px;
}

.package-delivery-preview {
  padding: 12px;
}

.package-delivery-head {
  display: grid;
  gap: 6px;
  border: 1px solid rgba(46, 118, 80, 0.22);
  border-radius: 8px;
  background: #f5fbf5;
  padding: 12px;
}

.package-delivery-head span {
  color: var(--green);
  font-size: 11px;
  font-weight: 900;
}

.package-delivery-head strong {
  display: block;
  margin-top: 3px;
  color: var(--strong);
  font-size: 16px;
  line-height: 1.35;
}

.package-delivery-head p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.package-delivery-card {
  background: #fffefb;
}

.package-cover-thumb {
  margin-top: 10px;
  border: 1px solid rgba(21, 23, 19, 0.12);
  border-radius: 8px;
  background: #f3f1ea;
  padding: 8px;
}

.package-cover-thumb img {
  display: block;
  width: 100%;
  max-height: 180px;
  object-fit: contain;
}

.package-copy-fields {
  display: grid;
  gap: 8px;
  margin-top: 10px;
}

.package-copy-fields section {
  min-width: 0;
  border: 1px solid rgba(36, 86, 198, 0.14);
  border-radius: 8px;
  background: #fff;
  padding: 9px;
}

.package-copy-fields section > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.package-copy-fields span {
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
}

.package-copy-fields p {
  max-height: 112px;
  overflow: auto;
  margin-top: 7px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.65;
}

.copy-mini-button {
  border: 1px solid rgba(36, 86, 198, 0.24);
  border-radius: 7px;
  background: #f2f5ff;
  color: var(--blue);
  cursor: pointer;
  font-size: 11px;
  font-weight: 900;
  padding: 5px 8px;
}

.copy-mini-button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.package-group ul {
  display: grid;
  gap: 7px;
  margin: 10px 0 0;
  padding: 0;
  list-style: none;
}

.package-group li {
  display: grid;
  grid-template-columns: 82px minmax(0, 1fr);
  gap: 8px;
  border-top: 1px solid var(--line);
  padding-top: 7px;
}

.package-group li span {
  color: var(--muted);
  font-size: 12px;
  font-weight: 900;
}

.package-group li strong {
  min-width: 0;
  overflow-wrap: anywhere;
  font-size: 12px;
  line-height: 1.5;
}

.package-meta {
  background: #f2f5ff;
}

.hover-dock {
  position: fixed;
  top: 118px;
  z-index: 20;
  display: grid;
  transition: transform 0.22s ease;
}

.left-dock {
  left: 0;
  grid-template-columns: 360px 34px;
  transform: translateX(-360px);
}

.right-dock {
  right: 0;
  grid-template-columns: 34px 360px;
  transform: translateX(360px);
}

.hover-dock:hover,
.hover-dock:focus-within {
  transform: translateX(0);
}

.hover-handle {
  min-height: 160px;
  display: grid;
  place-items: center;
  border: 1px solid var(--strong);
  background: var(--strong);
  color: #f8f4e9;
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0;
  writing-mode: vertical-rl;
}

.right-dock .hover-handle {
  grid-column: 1;
}

.right-dock .hover-content {
  grid-column: 2;
  grid-row: 1;
}

.left-dock .hover-handle {
  grid-column: 2;
}

.left-dock .hover-content {
  grid-column: 1;
  grid-row: 1;
}

.hover-content {
  max-height: calc(100vh - 150px);
  overflow: auto;
  border: 1px solid var(--strong);
  background: rgba(255, 253, 248, 0.98);
  box-shadow: 8px 8px 0 rgba(21, 23, 19, 0.12);
  padding: 16px;
}

.hover-content h2 {
  font-size: 18px;
  line-height: 1.3;
}

.detail-grid {
  display: grid;
  gap: 8px;
  margin-top: 14px;
}

.detail-grid div,
.detail-section,
.thread-list button,
.ref-list button {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
}

.detail-grid strong,
.thread-list small,
.ref-list code {
  display: block;
  min-width: 0;
  margin-top: 4px;
  overflow-wrap: anywhere;
  color: var(--ink);
  font-size: 12px;
}

.thread-list,
.ref-list {
  display: grid;
  gap: 7px;
  margin-top: 12px;
}

.thread-list button,
.ref-list button {
  text-align: left;
  border-color: var(--line);
  box-shadow: none;
}

.thread-list button.active {
  border-color: var(--blue);
  background: #f2f5ff;
}

.thread-list span,
.ref-list span {
  display: block;
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.detail-section {
  margin-top: 12px;
}

.detail-section h3 {
  margin-bottom: 8px;
  font-size: 14px;
}

.detail-section p,
.detail-section a {
  color: var(--blue);
  font-size: 13px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.quality-list {
  list-style: none;
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
}

.quality-list li {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 6px;
  color: var(--muted);
  font-size: 12px;
}

.quality-list li:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}

.quality-list strong {
  color: var(--ink);
}

.cover-lightbox {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  background: rgba(15, 17, 14, 0.66);
  padding: 24px;
}

.cover-lightbox-panel {
  width: min(1120px, 96vw);
  max-height: 94vh;
  display: grid;
  gap: 10px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 8px;
  background: #fffdf8;
  box-shadow: 0 26px 80px rgba(0, 0, 0, 0.36);
  padding: 12px;
}

.cover-lightbox-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.cover-lightbox-head strong {
  min-width: 0;
  overflow-wrap: anywhere;
  color: var(--strong);
  font-size: 14px;
  line-height: 1.35;
}

.cover-lightbox-panel img {
  display: block;
  width: 100%;
  max-height: 82vh;
  object-fit: contain;
  border-radius: 8px;
  background: #eeebe2;
}

@media (max-width: 1180px) {
  .studio-grid {
    height: auto;
    grid-template-columns: 1fr;
  }

  .progress-panel,
  .agent-panel,
  .output-panel {
    min-height: auto;
  }

  .article-preview,
  .json-preview,
  .cover-preview {
    max-height: 600px;
  }

  .revision-history-body {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .ops-shell {
    padding: 12px;
  }

  .ops-topbar {
    align-items: stretch;
    flex-direction: column;
  }

  .ops-topbar h1 {
    font-size: 24px;
  }

  .topbar-status {
    width: 100%;
  }

  .quality-cards,
  .fact-risk-stats,
  .platform-product-footer {
    grid-template-columns: 1fr;
  }

  .manual-edit-head,
  .feedback-head,
  .cover-lightbox-head {
    align-items: stretch;
    flex-direction: column;
  }

  .manual-edit-head small,
  .feedback-head small {
    max-width: none;
    text-align: left;
  }

  .manual-output-editor {
    min-height: 260px;
  }

  .cover-lightbox {
    padding: 12px;
  }

  .composer-actions,
  .stage-actions,
  .panel-title,
  .agent-header,
  .output-toolbar {
    align-items: stretch;
    flex-direction: column;
  }

  .composer-actions {
    grid-template-columns: 1fr;
  }

  .action-choice,
  .action-choice-primary,
  .real-package-choice,
  .demo-load-button,
  .stage-button {
    width: 100%;
  }

  .hover-dock {
    display: none;
  }
}
</style>
