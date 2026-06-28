<template>
  <main class="ops-shell">
    <header class="ops-topbar">
      <div class="topbar-brand">
        <div class="brand-mark" aria-hidden="true">AI</div>
        <div>
          <h1>{{ topbarTitle }}</h1>
          <p>{{ topbarSubtitle }}</p>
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
          :class="{ active: leftPanelMode === 'knowledge' }"
          @click="showKnowledgePanel"
        >
          私有资料库
        </button>
        <button
          type="button"
          :class="{ active: leftPanelMode === 'agentSettings' }"
          @click="showAgentSettingsPanel"
        >
          Agent 设置
        </button>
        <button
          type="button"
          :class="{ active: leftPanelMode === 'library' }"
          @click="showTaskLibraryPanel"
        >
          历史记录
        </button>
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

    <section v-if="leftPanelMode === 'agentSettings'" class="agent-settings-workspace" aria-label="Agent 设置工作区">
      <header class="workspace-page-header agent-settings-workspace-hero">
        <div class="workspace-title-block">
          <span class="workspace-kicker">Agent 设置</span>
          <h2>配置 AI 员工规则</h2>
          <p>选择业务角色，编辑文案和封面提示词。</p>
        </div>
        <div class="workspace-header-actions agent-settings-status-strip" aria-label="当前设置状态">
          <button type="button" class="ghost-button small" :disabled="agentSettingsLoading" @click="loadAgentSettings">
            {{ agentSettingsLoading ? '读取中' : '刷新设置' }}
          </button>
          <button type="button" class="ghost-button small" :disabled="agentSettingsBusy" @click="loadAgentPresets">
            {{ agentPresetLoading ? '读取中' : '刷新方案' }}
          </button>
        </div>
      </header>

      <p v-if="agentSettingsError" class="knowledge-error agent-settings-alert" role="alert">
        <span class="knowledge-error-icon">⚠</span>{{ agentSettingsError }}
      </p>
      <p v-if="agentSettingsStatus" class="knowledge-import-status success agent-settings-alert" role="status">{{ agentSettingsStatus }}</p>

      <div class="agent-settings-layout">
        <aside class="agent-settings-agent-list" aria-label="业务角色列表">
          <div class="agent-settings-list-head">
            <span>选择业务角色</span>
            <strong>角色方案</strong>
          </div>
          <div class="agent-settings-list-note">
            <p>切换只替换当前 Agent 设置，不会删除资料库和历史记录。</p>
          </div>
          <div class="agent-settings-preset-box">
            <button
              v-for="preset in agentPresetList"
              :key="preset.preset_id"
              type="button"
              class="agent-settings-preset-item"
              :class="{ active: agentSettingsForm.preset_id === preset.preset_id }"
              :disabled="agentSettingsBusy"
              @click="applyAgentPreset(preset)"
            >
              <span>
                <strong>{{ preset.preset_name || preset.name }}</strong>
                <em v-if="agentPresetApplying === preset.preset_id">切换中</em>
                <em v-else-if="agentSettingsForm.preset_id === preset.preset_id">当前方案</em>
              </span>
              <small>{{ agentPresetShortLabel(preset) }}</small>
            </button>
            <button type="button" class="ghost-button small" :disabled="agentSettingsBusy" @click="loadAgentPresets">
              {{ agentPresetLoading ? '读取中' : '刷新方案' }}
            </button>
          </div>
        </aside>

        <section class="agent-settings-form-shell" aria-label="Agent 设置表单">
          <div class="agent-settings-form-head">
            <div>
              <span>配置表单</span>
              <strong>内容运营 Agent</strong>
              <p>填写客户业务、角色设定、输出规范和资料引用方式。</p>
            </div>
            <button type="button" class="ghost-button small" :disabled="agentSettingsLoading" @click="loadAgentSettings">
              {{ agentSettingsLoading ? '读取中' : '刷新设置' }}
            </button>
          </div>

          <div class="agent-settings-grid">
            <section class="agent-settings-card wide prompt-total-card">
              <div class="agent-settings-card-head">
                <span>文案总提示词</span>
                <small>主稿和平台短文都会优先遵守这段提示词</small>
              </div>
              <textarea
                v-model="agentSettingsForm.text_prompt"
                rows="14"
                :disabled="agentSettingsBusy"
                placeholder="角色设定：&#10;你是一名...&#10;&#10;输出规范：&#10;先给观点，再展开方法。&#10;&#10;禁用表达：&#10;不要使用夸张承诺。"
              ></textarea>
            </section>

            <section class="agent-settings-card wide prompt-total-card">
              <div class="agent-settings-card-head">
                <span>封面总提示词</span>
                <small>封面和生图提示词会优先遵守这段提示词</small>
              </div>
              <textarea
                v-model="agentSettingsForm.cover_prompt"
                rows="14"
                :disabled="agentSettingsBusy"
                placeholder="封面生成原则：&#10;请先完整阅读文章或原始素材。&#10;&#10;标题规则：&#10;封面标题建议 6-12 个字。&#10;&#10;禁止出现：&#10;不要为了套模板强行出现不适合文章的元素。"
              ></textarea>
            </section>

            <section class="agent-settings-card">
              <div class="agent-settings-card-head">
                <span>基础信息</span>
                <small>面向客户业务场景</small>
              </div>
              <label>Agent 名称
                <input v-model.trim="agentSettingsForm.name" type="text" :disabled="agentSettingsBusy" />
              </label>
              <label>Agent 类型 / 场景
                <select v-model="agentSettingsForm.agent_type" :disabled="agentSettingsBusy">
                  <option value="content_ops">内容运营</option>
                  <option value="customer_service">客服回复</option>
                  <option value="sales_script">销售话术</option>
                  <option value="product_image_prompt">商品图 Prompt</option>
                  <option value="short_video_script">短视频脚本</option>
                  <option value="custom">自定义</option>
                </select>
              </label>
              <label>行业 / 业务类型
                <select v-model="agentSettingsForm.industry" :disabled="agentSettingsBusy">
                  <option v-if="agentSettingsCustomIndustryOption" :value="agentSettingsCustomIndustryOption">
                    {{ agentSettingsCustomIndustryOption }}
                  </option>
                  <option value="自定义">自定义</option>
                  <option value="服装">服装</option>
                  <option value="美妆">美妆</option>
                  <option value="本地生活">本地生活</option>
                  <option value="教育">教育</option>
                  <option value="数字人">数字人</option>
                  <option value="AI 自媒体">AI 自媒体</option>
                </select>
              </label>
            </section>

            <section class="agent-settings-card wide">
              <div class="agent-settings-card-head">
                <span>角色设定</span>
                <small>告诉 AI 员工它应该以什么身份工作</small>
              </div>
              <textarea
                v-model="agentSettingsForm.role_prompt"
                rows="5"
                :disabled="agentSettingsBusy"
                placeholder="你是一个专业内容运营助手，会基于企业资料生成符合业务场景的内容。"
              ></textarea>
            </section>

            <section class="agent-settings-card">
              <div class="agent-settings-card-head">
                <span>语气风格</span>
                <small>逗号或换行分隔</small>
              </div>
              <input
                v-model="agentSettingsForm.style_tagsText"
                type="text"
                :disabled="agentSettingsBusy"
                placeholder="专业, 口语化, 高端感, 克制"
              />
              <div class="agent-settings-chip-row">
                <button v-for="tag in agentStyleQuickTags" :key="tag" type="button" class="ghost-button tiny" @click="appendAgentStyleTag(tag)">
                  + {{ tag }}
                </button>
              </div>
            </section>

            <section class="agent-settings-card">
              <div class="agent-settings-card-head">
                <span>输出格式</span>
                <small>定义交付结构</small>
              </div>
              <select v-model="agentSettingsForm.output_format" :disabled="agentSettingsBusy">
                <option value="标题 + 正文 + 标签">标题 + 正文 + 标签</option>
                <option value="问答格式">问答格式</option>
                <option value="分镜脚本">分镜脚本</option>
                <option value="表格">表格</option>
                <option value="自定义">自定义</option>
              </select>
            </section>

            <section class="agent-settings-card wide">
              <div class="agent-settings-card-head">
                <span>输出规范</span>
                <small>一行一条规则</small>
              </div>
              <textarea
                v-model="agentSettingsForm.output_rulesText"
                rows="6"
                :disabled="agentSettingsBusy"
                placeholder="标题要短&#10;正文必须包含真实使用场景&#10;不要夸大效果"
              ></textarea>
            </section>

            <section class="agent-settings-card">
              <div class="agent-settings-card-head">
                <span>禁用词 / 禁止表达</span>
                <small>逗号或换行分隔</small>
              </div>
              <textarea
                v-model="agentSettingsForm.forbidden_wordsText"
                rows="6"
                :disabled="agentSettingsBusy"
                placeholder="最强&#10;100%有效&#10;保证转化"
              ></textarea>
            </section>

            <section class="agent-settings-card knowledge-policy-card">
              <div class="agent-settings-card-head">
                <span>知识库引用</span>
                <small>控制 AI 员工如何使用资料</small>
              </div>
              <label>引用方式
                <select v-model="agentSettingsForm.knowledge_policy.mode" :disabled="agentSettingsBusy">
                  <option value="auto">自动引用</option>
                  <option value="manual_select">生成前选择</option>
                  <option value="required">必须引用</option>
                  <option value="off">不使用知识库</option>
                </select>
              </label>
              <label>最少引用资料数
                <input v-model.number="agentSettingsForm.knowledge_policy.min_hits" type="number" min="0" :disabled="agentSettingsBusy" />
              </label>
              <label>优先引用分类
                <input v-model="agentSettingsForm.preferred_categoriesText" type="text" :disabled="agentSettingsBusy" placeholder="产品资料, 客户案例" />
              </label>
            </section>


            <section class="agent-settings-card wide visual-rules-card">
              <div class="agent-settings-card-head">
                <span>封面与视觉规则</span>
                <small>控制封面风格、画面元素、文字边界和禁止出现的视觉表达</small>
              </div>
              <div class="agent-visual-rules-grid">
                <label>封面风格
                  <textarea
                    v-model="agentSettingsForm.visual_style_tagsText"
                    rows="3"
                    :disabled="agentSettingsBusy"
                    placeholder="轻奢, 通勤, 干净高级, 真实试穿"
                  ></textarea>
                </label>
                <label>画面元素
                  <textarea
                    v-model="agentSettingsForm.visual_elementsText"
                    rows="3"
                    :disabled="agentSettingsBusy"
                    placeholder="模特试穿, 面料细节, 办公室场景, 产品特写"
                  ></textarea>
                </label>
                <label>封面文字规则
                  <textarea
                    v-model="agentSettingsForm.cover_text_rulesText"
                    rows="3"
                    :disabled="agentSettingsBusy"
                    placeholder="标题 8-12 个字，避免夸张促销，突出通勤场景"
                  ></textarea>
                </label>
                <label>禁止出现
                  <textarea
                    v-model="agentSettingsForm.visual_negative_rulesText"
                    rows="3"
                    :disabled="agentSettingsBusy"
                    placeholder="低价促销感, 大红大黄促销贴, 夸张对比图, 虚假效果承诺"
                  ></textarea>
                </label>
              </div>
              <label>补充视觉提示词
                <textarea
                  v-model="agentSettingsForm.visual_prompt_extra"
                  rows="3"
                  :disabled="agentSettingsBusy"
                  placeholder="画面要像高端品牌 lookbook，不要像直播间促销图"
                ></textarea>
              </label>
            </section>
          </div>
        </section>

        <aside class="agent-settings-summary-panel" aria-label="Agent 设置摘要">
          <div class="agent-settings-summary-card primary">
            <span>当前 Agent 会如何工作</span>
            <strong>{{ agentSettingsForm.name || '内容运营 Agent' }}</strong>
            <p>默认以“文案总提示词”和“封面总提示词”为准，旧结构化字段仅作为兼容数据保留。</p>
          </div>
          <div class="agent-settings-summary-card">
            <span>当前角色方案</span>
            <strong>{{ agentPresetLabel }}</strong>
            <p>保存后，主稿、平台短文和封面提示词都会读取这套 Agent 设置。</p>
          </div>
          <div class="agent-settings-summary-card">
            <span>知识库引用策略</span>
            <strong>{{ agentKnowledgePolicyLabel }}</strong>
            <p>最少引用 {{ agentSettingsForm.knowledge_policy.min_hits || 0 }} 条资料；优先分类：{{ agentPreferredCategoryLabel }}</p>
          </div>
          <div class="agent-settings-summary-grid">
            <div>
              <span>文案提示词字数</span>
              <strong>{{ agentTextPromptCharCount }}</strong>
            </div>
            <div>
              <span>封面提示词字数</span>
              <strong>{{ agentCoverPromptCharCount }}</strong>
            </div>
          </div>
          <div class="agent-settings-summary-card">
            <span>文案链路</span>
            <strong>主稿 + 平台短文</strong>
            <p>保存后，主稿和平台改写都会优先读取文案总提示词。</p>
          </div>
          <div class="agent-settings-summary-card">
            <span>封面链路</span>
            <strong>封面 / 生图 Prompt</strong>
            <p>保存后，封面规划会优先读取封面总提示词，并保留文章优先原则。</p>
          </div>
          <div class="agent-settings-summary-actions">
            <button type="button" class="primary-button" :disabled="agentSettingsBusy" @click="saveAgentSettings">
              <span v-if="agentSettingsSaving" class="knowledge-spinner small" aria-hidden="true"></span>
              {{ agentSettingsSaving ? '保存中' : '保存设置' }}
            </button>
            <button type="button" class="ghost-button" :disabled="agentSettingsBusy" @click="resetAgentSettings">
              <span v-if="agentSettingsResetting" class="knowledge-spinner small" aria-hidden="true"></span>
              {{ agentSettingsResetting ? '恢复中' : '恢复默认' }}
            </button>
            <p class="agent-settings-reset-note">恢复默认会回到通用内容运营，不会删除资料库或历史记录。</p>
          </div>
          <div class="knowledge-boundary-box agent-settings-boundary">
            <strong>生效规则</strong>
            <ul>
              <li>优先级：默认配置 → 客户保存设置 → 管理员确认的优化建议 → 本次用户输入。</li>
              <li>优化建议不会自动生效，必须由管理员确认，且支持回滚。</li>
              <li>这里不会调用真实模型、不会自动发布、不会上传外部平台。</li>
            </ul>
          </div>
        </aside>
      </div>
    </section>

    <section
      v-else-if="leftPanelMode === 'knowledge'"
      :class="['knowledge-workspace', 'knowledge-panel', knowledgeViewMode === 'advanced' ? 'advanced' : 'simple']"
      aria-label="私有资料库工作区"
    >
      <div class="workspace-page-header knowledge-head">
        <div class="workspace-title-block">
          <span class="workspace-kicker">{{ knowledgeViewMode === 'simple' ? '私有资料库' : '私有知识库 · 高级管理' }}</span>
          <h2>{{ knowledgeViewMode === 'simple' ? '管理企业资料' : '查看系统整理结果' }}</h2>
          <p>{{ knowledgeViewMode === 'simple' ? '上传企业资料，系统会整理成 AI 可引用的知识。' : '查看系统整理结果、检索链路和管理员工具。' }}</p>
        </div>
        <div class="workspace-header-actions knowledge-head-actions">
          <button type="button" class="primary-button small" @click="focusKnowledgeUpload">上传资料</button>
          <button type="button" class="ghost-button small" @click="openKnowledgeAdvanced">高级管理</button>
          <button type="button" class="ghost-button small" :disabled="knowledgeExportLoading" @click="exportKnowledgeData">
            {{ knowledgeExportLoading ? '导出中' : '导出' }}
          </button>
        </div>
      </div>
      <p v-if="knowledgeError" class="knowledge-error" role="alert">
        <span class="knowledge-error-icon">⚠</span>{{ knowledgeError }}
        <button v-if="knowledgeError.startsWith('加载文档列表失败')" type="button" class="knowledge-retry-link" @click="loadKnowledgeDocuments">重试</button>
      </p>

      <template v-if="knowledgeViewMode === 'simple'">
        <div class="knowledge-customer-hero" aria-label="私有资料库说明">
          <div>
            <span>企业资料库</span>
            <strong>上传企业资料，AI 员工会自动引用</strong>
            <p>上传资料后，系统会自动整理成 AI 可用知识。后续内容 Agent、客服 Agent 会优先引用这些资料。</p>
          </div>
          <button type="button" class="ghost-button small" @click="openKnowledgeAdvanced">
            高级管理
          </button>
        </div>

        <div class="knowledge-customer-status" aria-label="AI 可用状态">
          <article v-for="item in customerKnowledgeStatusCards" :key="item.label" class="knowledge-status-card">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.note }}</small>
          </article>
        </div>

        <div id="knowledge-upload-card" class="knowledge-import-box customer-import">
          <div class="knowledge-card-title-row">
            <div>
              <label>上传资料</label>
              <p class="knowledge-layer-note">粘贴文本或上传文件，系统会自动分类和打标签。</p>
            </div>
            <span class="knowledge-mode-pill">粘贴文本</span>
          </div>
          <input
            v-model.trim="knowledgeNewTitle"
            type="text"
            placeholder="资料标题（必填）"
            :disabled="knowledgeImporting"
            aria-label="资料标题"
          />
          <textarea
            v-model="knowledgeNewContent"
            rows="4"
            placeholder="粘贴企业资料正文，例如产品介绍、FAQ、销售话术、客户案例"
            :disabled="knowledgeImporting"
            aria-label="资料正文"
          ></textarea>
          <button
            type="button"
            class="primary-button small"
            :disabled="knowledgeImporting || !knowledgeNewTitle || !knowledgeNewContent.trim()"
            @click="importKnowledgeDoc"
          >
            <span v-if="knowledgeImporting" class="knowledge-spinner" aria-hidden="true"></span>
            {{ knowledgeImporting ? '上传中...' : '保存到资料库' }}
          </button>
          <p v-if="knowledgeImportStatus" class="knowledge-import-status" :class="{ 'success': knowledgeImportSuccess }" role="status">
            {{ knowledgeImportStatus }}
          </p>
          <p v-else-if="!knowledgeNewTitle && knowledgeNewContent.trim()" class="knowledge-hint">请填写标题</p>
          <p v-else-if="knowledgeNewTitle && !knowledgeNewContent.trim()" class="knowledge-hint">请填写正文内容</p>

          <div class="knowledge-upload-box">
            <div class="knowledge-upload-head">
              <label>上传文件</label>
              <small>支持 PDF / Word / TXT / Markdown；扫描版 PDF 暂不支持 OCR。</small>
            </div>
            <input
              ref="knowledgeFileInput"
              type="file"
              accept=".txt,.md,.docx,.pdf"
              class="knowledge-file-input"
              :disabled="knowledgeUploading"
              @change="onKnowledgeFileSelected"
            />
            <button
              type="button"
              class="ghost-button small"
              :disabled="knowledgeUploading || knowledgeImporting"
              @click="triggerKnowledgeFilePick"
            >
              <span v-if="knowledgeUploading" class="knowledge-spinner" aria-hidden="true"></span>
              {{ knowledgeUploading ? '上传中...' : '选择 PDF / Word / TXT / Markdown' }}
            </button>
            <p v-if="knowledgeUploadSuccess && knowledgeUploadStatus" class="knowledge-import-status success" role="status">
              {{ knowledgeUploadStatus }}
            </p>
            <p v-else-if="knowledgeUploadError" class="knowledge-error" role="alert">
              <span class="knowledge-error-icon">⚠</span>{{ knowledgeUploadError }}
            </p>
          </div>

          <div class="knowledge-upload-box media-upload-box">
            <div class="knowledge-upload-head">
              <label>上传录音 / 视频</label>
              <small>系统会先保存原文件，再尝试本地转写成文字并整理进资料库。</small>
            </div>
            <input
              ref="knowledgeMediaInput"
              type="file"
              accept=".mp3,.wav,.m4a,.aac,.flac,.ogg,.mp4,.mov,.mkv,.webm,.avi"
              class="knowledge-file-input"
              :disabled="knowledgeMediaUploading"
              @change="onKnowledgeMediaSelected"
            />
            <button
              type="button"
              class="ghost-button small"
              :disabled="knowledgeMediaUploading || knowledgeImporting"
              @click="triggerKnowledgeMediaPick"
            >
              <span v-if="knowledgeMediaUploading" class="knowledge-spinner" aria-hidden="true"></span>
              {{ knowledgeMediaUploading ? '上传转写中...' : '选择音频 / 视频文件' }}
            </button>
            <p class="knowledge-hint">如果当前电脑未配置本地转写工具，文件会先保存，后续可补转写或上传文字稿。</p>
            <p v-if="knowledgeMediaStatus" class="knowledge-import-status" :class="{ 'success': knowledgeMediaSuccess }" role="status">
              {{ knowledgeMediaStatus }}
            </p>
            <p v-if="knowledgeMediaError" class="knowledge-error" role="alert">
              <span class="knowledge-error-icon">⚠</span>{{ knowledgeMediaError }}
            </p>
          </div>
        </div>

        <div class="knowledge-list-box">
          <div class="knowledge-list-head">
            <div>
              <span>{{ knowledgeHasSearched && knowledgeRetrieveResult ? '搜索结果' : '最近资料' }}</span>
              <small>{{ knowledgeHasSearched && knowledgeRetrieveResult ? `${knowledgeRetrieveResult.total || 0} 条命中` : `${recentKnowledgeDocuments.length} 份资料` }}</small>
            </div>
            <button type="button" class="ghost-button small" :disabled="knowledgeLoadingDocs" @click="loadKnowledgeDocuments">
              <span v-if="knowledgeLoadingDocs" class="knowledge-spinner small" aria-hidden="true"></span>
              {{ knowledgeLoadingDocs ? '加载中' : '刷新' }}
            </button>
          </div>
          <div v-if="knowledgeLoadingDocs && !knowledgeDocuments.length" class="knowledge-skeleton" aria-label="加载中">
            <div class="knowledge-skeleton-line"></div>
            <div class="knowledge-skeleton-line short"></div>
            <div class="knowledge-skeleton-line"></div>
          </div>
          <div v-else-if="recentKnowledgeDocuments.length" class="knowledge-doc-list">
            <article v-for="doc in recentKnowledgeDocuments" :key="doc.document_id" class="knowledge-doc-card customer-doc-card">
              <div class="customer-doc-head">
                <strong>{{ doc.title }}</strong>
                <span :class="['knowledge-quality-badge', documentReadyClass(doc)]">{{ documentReadyLabel(doc) }}</span>
              </div>
              <small class="knowledge-doc-source-line">{{ documentMetaLine(doc) }}</small>
              <div class="knowledge-doc-tags">
                <span class="knowledge-category-tag">{{ doc.category || '未分类' }}</span>
                <span v-for="tag in visibleDocTags(doc)" :key="doc.document_id + tag" class="knowledge-tag">{{ tag }}</span>
                <span v-if="hiddenDocTagCount(doc)" class="knowledge-tag muted">+{{ hiddenDocTagCount(doc) }}</span>
              </div>
              <div class="knowledge-doc-actions">
                <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="openKnowledgeDetail(doc)">查看</button>
                <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="openKnowledgeEdit(doc)">编辑</button>
                <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="reclassifyKnowledgeDoc(doc)">重分类</button>
                <button type="button" class="ghost-button tiny danger" :disabled="isKnowledgeBusy" @click="deleteKnowledgeDoc(doc)">删除</button>
              </div>
            </article>
          </div>
          <div v-else class="knowledge-empty-state">
            <span class="knowledge-empty-icon" aria-hidden="true">📁</span>
            <p>还没有资料</p>
            <small>上传企业资料后，这里会显示最近整理结果。</small>
          </div>
        </div>

        <section v-if="knowledgeDetail || knowledgeDetailLoading" class="knowledge-detail-panel" aria-label="资料详情">
          <div class="knowledge-detail-head">
            <span>资料详情</span>
            <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="closeKnowledgeDetail">关闭</button>
          </div>
          <div v-if="knowledgeDetailLoading" class="knowledge-search-loading" aria-label="加载中">
            <span class="knowledge-spinner" aria-hidden="true"></span>
            <span>正在加载详情...</span>
          </div>
          <div v-else-if="knowledgeDetail" class="knowledge-detail-body">
            <p v-if="knowledgeManageStatus" class="knowledge-manage-status success" role="status">{{ knowledgeManageStatus }}</p>
            <p v-if="knowledgeManageError" class="knowledge-manage-error" role="alert">
              <span class="knowledge-error-icon">⚠</span>{{ knowledgeManageError }}
            </p>
            <template v-if="!knowledgeEditing">
              <h4 class="knowledge-detail-title">{{ knowledgeDetail.title }}</h4>
              <div class="knowledge-detail-meta">
                <span class="knowledge-category-tag">{{ knowledgeDetail.category || '未分类' }}</span>
                <span v-for="tag in (knowledgeDetail.tags || [])" :key="tag" class="knowledge-tag">{{ tag }}</span>
                <span :class="['knowledge-quality-badge', documentReadyClass(knowledgeDetail)]">{{ documentReadyLabel(knowledgeDetail) }}</span>
              </div>
              <dl v-if="knowledgeDetail.source_type === 'audio' || knowledgeDetail.source_type === 'video'" class="knowledge-media-meta">
                <div><dt>资料类型</dt><dd>{{ knowledgeDetail.source_type === 'audio' ? '音频资料' : '视频资料' }}</dd></div>
                <div><dt>原文件</dt><dd>{{ knowledgeDetail.original_file_name || knowledgeDetail.source_filename || '已保存' }}</dd></div>
                <div><dt>转写状态</dt><dd>{{ transcriptionStatusLabel(knowledgeDetail.transcription_status) || '未记录' }}</dd></div>
                <div v-if="knowledgeDetail.transcription_error"><dt>说明</dt><dd>{{ knowledgeDetail.transcription_error }}</dd></div>
              </dl>
              <div class="knowledge-detail-content customer-detail-content">{{ knowledgeDetail.content }}</div>
              <div class="knowledge-detail-actions">
                <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="startKnowledgeEdit">编辑</button>
                <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="reclassifyKnowledgeDoc(knowledgeDetail)">重分类</button>
                <button type="button" class="ghost-button tiny danger" :disabled="isKnowledgeBusy" @click="deleteKnowledgeDoc(knowledgeDetail)">删除</button>
              </div>
            </template>
            <template v-else>
              <div class="knowledge-edit-form">
                <label>标题
                  <input v-model.trim="knowledgeEditForm.title" type="text" :disabled="knowledgeSaving" />
                </label>
                <label>分类
                  <input v-model.trim="knowledgeEditForm.category" type="text" placeholder="如：产品资料 / 销售话术" :disabled="knowledgeSaving" />
                </label>
                <label>标签（逗号或空格分隔）
                  <input v-model="knowledgeEditForm.tagsText" type="text" placeholder="数字人, 客服, 直播" :disabled="knowledgeSaving" />
                </label>
                <p class="knowledge-edit-hint">你可以随时修改分类和标签，帮助 AI 员工更好引用资料。</p>
                <div class="knowledge-edit-actions">
                  <button type="button" class="primary-button tiny" :disabled="knowledgeSaving" @click="saveKnowledgeEdit">
                    <span v-if="knowledgeSaving" class="knowledge-spinner tiny" aria-hidden="true"></span>
                    {{ knowledgeSaving ? '保存中...' : '保存' }}
                  </button>
                  <button type="button" class="ghost-button tiny" :disabled="knowledgeSaving" @click="cancelKnowledgeEdit">取消</button>
                </div>
              </div>
            </template>
          </div>
        </section>

        <div class="knowledge-search-box customer-search">
          <label>搜索资料</label>
          <div class="knowledge-search-row">
            <input
              v-model.trim="knowledgeQuery"
              type="search"
              placeholder="输入产品名、客户问题、销售话术关键词"
              :disabled="knowledgeSearching"
              aria-label="搜索关键词"
              @keyup.enter="searchKnowledge"
            />
            <button
              type="button"
              class="ghost-button small"
              :disabled="knowledgeSearching || !knowledgeQuery"
              @click="searchKnowledge"
            >
              <span v-if="knowledgeSearching" class="knowledge-spinner small" aria-hidden="true"></span>
              {{ knowledgeSearching ? '搜索中' : '搜索' }}
            </button>
          </div>
          <div v-if="knowledgeSearching" class="knowledge-search-loading" aria-label="搜索中">
            <span class="knowledge-spinner" aria-hidden="true"></span>
            <span>正在搜索资料...</span>
          </div>
          <div v-else-if="knowledgeRetrieveResult && knowledgeRetrieveResult.results.length" class="knowledge-hit-list">
            <article v-for="hit in knowledgeRetrieveResult.results" :key="hit.chunk_id" class="knowledge-hit-card customer-hit-card">
              <div class="knowledge-hit-head">
                <div class="knowledge-hit-title-group">
                  <span v-if="hit.document_category" class="knowledge-category-tag">{{ hit.document_category }}</span>
                  <strong>{{ hit.document_title }}</strong>
                </div>
              </div>
              <p class="knowledge-hit-text">{{ hit.chunk_text }}</p>
              <div class="knowledge-hit-meta">
                <span v-for="tag in (hit.document_tags || [])" :key="'dt-' + tag" class="knowledge-doc-tag">{{ tag }}</span>
              </div>
              <div class="knowledge-hit-actions">
                <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="openKnowledgeDetail(hit)">查看资料</button>
              </div>
            </article>
          </div>
          <div v-else-if="knowledgeHasSearched && knowledgeRetrieveResult && knowledgeRetrieveResult.total === 0" class="knowledge-empty-state">
            <span class="knowledge-empty-icon" aria-hidden="true">🔍</span>
            <p>没有搜到相关资料</p>
            <small>可以换个关键词，或先上传更多企业资料。</small>
          </div>
        </div>

        <div class="knowledge-gen-confirm customer-ai-note" aria-label="AI 可用说明">
          <div class="knowledge-gen-head">
            <span>AI 可用状态</span>
            <strong :class="knowledgeDocuments.length ? 'confirmed' : 'pending'">{{ knowledgeDocuments.length ? '已连接资料库' : '等待资料' }}</strong>
          </div>
          <p>上传后，资料会进入后续内容生成上下文；你也可以随时修改分类、删除资料或进入高级管理查看整理结果。</p>
          <p>知识图谱将在后续版本展示资料、标签、结构化知识和 Agent 的关系。</p>
          <small>本地资料库不会自动发布内容，也不会自动调用真实模型。</small>
        </div>
      </template>

      <template v-else>
      <div class="knowledge-system-hero" aria-label="五层知识系统概览">
        <div>
          <span>高级管理</span>
          <strong>{{ knowledgeActiveTabInfo.layer }} · {{ knowledgeActiveTabInfo.label }}</strong>
          <p>{{ knowledgeActiveTabInfo.note }}。这里用于管理员查看系统如何整理资料、调试检索和审核 Agent 优化建议。</p>
        </div>
        <button type="button" class="ghost-button small" @click="returnKnowledgeCustomerView">返回资料库</button>
      </div>

      <div class="knowledge-layer-tabs" role="tablist" aria-label="知识系统导航">
        <button
          v-for="tab in knowledgeTabs"
          :key="tab.id"
          type="button"
          :class="{ active: knowledgeActiveTab === tab.id }"
          @click="switchKnowledgeTab(tab.id)"
        >
          <span>{{ tab.layer }}</span>
          <strong>{{ tab.label }}</strong>
        </button>
      </div>

      <template v-if="knowledgeActiveTab === 'raw'">
      <div class="knowledge-import-box">
        <label>导入资料</label>
        <input
          v-model.trim="knowledgeNewTitle"
          type="text"
          placeholder="资料标题（必填）"
          :disabled="knowledgeImporting"
          aria-label="资料标题"
        />
        <textarea
          v-model="knowledgeNewContent"
          rows="4"
          placeholder="粘贴正文内容（纯文本，必填）"
          :disabled="knowledgeImporting"
          aria-label="资料正文"
        ></textarea>
        <button
          type="button"
          class="primary-button small"
          :disabled="knowledgeImporting || !knowledgeNewTitle || !knowledgeNewContent.trim()"
          @click="importKnowledgeDoc"
        >
          <span v-if="knowledgeImporting" class="knowledge-spinner" aria-hidden="true"></span>
          {{ knowledgeImporting ? '导入中...' : '导入资料' }}
        </button>
        <p v-if="knowledgeImportStatus" class="knowledge-import-status" :class="{ 'success': knowledgeImportSuccess }" role="status">
          {{ knowledgeImportStatus }}
        </p>
        <p v-else-if="!knowledgeNewTitle && knowledgeNewContent.trim()" class="knowledge-hint">请填写标题</p>
        <p v-else-if="knowledgeNewTitle && !knowledgeNewContent.trim()" class="knowledge-hint">请填写正文内容</p>

        <!-- 任务包 11：文件上传入口 -->
        <div class="knowledge-upload-box">
          <label>或上传文件（支持 txt / md / docx / pdf）</label>
          <input
            ref="knowledgeFileInput"
            type="file"
            accept=".txt,.md,.docx,.pdf"
            class="knowledge-file-input"
            :disabled="knowledgeUploading"
            @change="onKnowledgeFileSelected"
          />
          <button
            type="button"
            class="ghost-button small"
            :disabled="knowledgeUploading || knowledgeImporting"
            @click="triggerKnowledgeFilePick"
          >
            <span v-if="knowledgeUploading" class="knowledge-spinner" aria-hidden="true"></span>
            {{ knowledgeUploading ? '上传中...' : '选择文件上传' }}
          </button>
          <p v-if="knowledgeUploadSuccess && knowledgeUploadStatus" class="knowledge-import-status success" role="status">
            {{ knowledgeUploadStatus }}
          </p>
          <p v-else-if="knowledgeUploadError" class="knowledge-error" role="alert">
            <span class="knowledge-error-icon">⚠</span>{{ knowledgeUploadError }}
          </p>
        </div>
      </div>

      <div class="knowledge-list-box">
        <div class="knowledge-list-head">
          <span>文档列表</span>
          <button type="button" class="ghost-button small" :disabled="knowledgeLoadingDocs" @click="loadKnowledgeDocuments">
            <span v-if="knowledgeLoadingDocs" class="knowledge-spinner small" aria-hidden="true"></span>
            {{ knowledgeLoadingDocs ? '加载中' : '刷新' }}
          </button>
        </div>
        <div v-if="knowledgeLoadingDocs && !knowledgeDocuments.length" class="knowledge-skeleton" aria-label="加载中">
          <div class="knowledge-skeleton-line"></div>
          <div class="knowledge-skeleton-line short"></div>
          <div class="knowledge-skeleton-line"></div>
        </div>
        <div v-else-if="knowledgeDocuments.length" class="knowledge-doc-list">
          <article v-for="doc in knowledgeDocuments" :key="doc.document_id" class="knowledge-doc-card">
            <strong>{{ doc.title }}</strong>
            <small>
              {{ doc.chunk_count }} 片 · {{ doc.content_length || doc.char_count || 0 }} 字 · {{ documentSourceLabel(doc) }}
              <span v-if="doc.source_filename" class="knowledge-source-file">📎 {{ doc.source_filename }}</span>
              <span v-if="doc.transcription_status" class="knowledge-source-file">{{ transcriptionStatusLabel(doc.transcription_status) }}</span>
            </small>
            <div class="knowledge-doc-tags">
              <span class="knowledge-category-tag">{{ doc.category || '未分类' }}</span>
              <span v-for="tag in (doc.tags || [])" :key="tag" class="knowledge-tag">{{ tag }}</span>
              <span v-if="doc.quality_status === 'warning'" class="knowledge-quality-badge warning" :title="(doc.quality_warnings || []).join('；')">⚠️ 待完善</span>
              <span v-else-if="doc.quality_status === 'ok'" class="knowledge-quality-badge ok">✅</span>
            </div>
            <div class="knowledge-doc-actions">
              <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="openKnowledgeDetail(doc)">详情</button>
              <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="openKnowledgeDetail(doc); startKnowledgeEdit()">编辑</button>
              <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="reclassifyKnowledgeDoc(doc)">
                <span v-if="knowledgeReclassifying && knowledgeDetail && knowledgeDetail.document_id === doc.document_id" class="knowledge-spinner tiny" aria-hidden="true"></span>
                重分类
              </button>
              <button type="button" class="ghost-button tiny danger" :disabled="isKnowledgeBusy" @click="deleteKnowledgeDoc(doc)">删除</button>
            </div>
          </article>
        </div>
        <div v-else class="knowledge-empty-state">
          <span class="knowledge-empty-icon" aria-hidden="true">📁</span>
          <p>还没有导入任何资料</p>
          <small>在上方输入标题和正文后点击"导入资料"</small>
        </div>
      </div>

      <!-- 文档详情 / 编辑面板 -->
      <section v-if="knowledgeDetail || knowledgeDetailLoading" class="knowledge-detail-panel" aria-label="文档详情">
        <div class="knowledge-detail-head">
          <span>文档详情</span>
          <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="closeKnowledgeDetail">关闭</button>
        </div>

        <div v-if="knowledgeDetailLoading" class="knowledge-search-loading" aria-label="加载中">
          <span class="knowledge-spinner" aria-hidden="true"></span>
          <span>正在加载详情...</span>
        </div>

        <div v-else-if="knowledgeDetail" class="knowledge-detail-body">
          <p v-if="knowledgeManageStatus" class="knowledge-manage-status success" role="status">{{ knowledgeManageStatus }}</p>
          <p v-if="knowledgeManageError" class="knowledge-manage-error" role="alert">
            <span class="knowledge-error-icon">⚠</span>{{ knowledgeManageError }}
          </p>

          <!-- 只读视图 -->
          <template v-if="!knowledgeEditing">
            <h4 class="knowledge-detail-title">{{ knowledgeDetail.title }}</h4>
            <div class="knowledge-detail-meta">
              <span class="knowledge-category-tag">{{ knowledgeDetail.category || '未分类' }}</span>
              <span v-for="tag in (knowledgeDetail.tags || [])" :key="tag" class="knowledge-tag">{{ tag }}</span>
            </div>

            <!-- 资产概览分区 -->
            <section class="knowledge-asset-section" aria-label="资产概览">
              <span class="knowledge-detail-label">📊 资产概览</span>
              <dl class="knowledge-detail-facts">
                <div><dt>来源</dt><dd>{{ documentSourceLabel(knowledgeDetail) }}</dd></div>
                <div v-if="knowledgeDetail.source_filename"><dt>原文件</dt><dd>📎 {{ knowledgeDetail.source_filename }} <span class="knowledge-file-type-badge">{{ (knowledgeDetail.file_type || '').toUpperCase() }}</span></dd></div>
                <div v-if="knowledgeDetail.original_file_name"><dt>媒体文件</dt><dd>{{ knowledgeDetail.original_file_name }}</dd></div>
                <div v-if="knowledgeDetail.transcription_status"><dt>转写状态</dt><dd>{{ transcriptionStatusLabel(knowledgeDetail.transcription_status) }}</dd></div>
                <div v-if="knowledgeDetail.transcription_error"><dt>转写说明</dt><dd>{{ knowledgeDetail.transcription_error }}</dd></div>
                <div><dt>创建时间</dt><dd>{{ knowledgeDetail.created_at }}</dd></div>
                <div><dt>更新时间</dt><dd>{{ knowledgeDetail.updated_at }}</dd></div>
                <div><dt>字数</dt><dd>{{ knowledgeDetail.content_length || knowledgeDetail.char_count || 0 }} 字</dd></div>
                <div><dt>切片数</dt><dd>{{ knowledgeDetail.chunk_count }} 片</dd></div>
              </dl>
            </section>

            <!-- 质量状态分区 -->
            <section class="knowledge-asset-section" aria-label="质量状态">
              <span class="knowledge-detail-label">
                {{ knowledgeDetail.quality_status === 'ok' ? '✅ 质量状态' : '⚠️ 质量提醒' }}
              </span>
              <div v-if="knowledgeDetail.quality_status === 'ok'" class="knowledge-quality-ok">
                资料质量良好，可用于检索与生成。
              </div>
              <ul v-else class="knowledge-quality-warnings">
                <li v-for="w in (knowledgeDetail.quality_warnings || [])" :key="w">{{ w }}</li>
              </ul>
            </section>

            <!-- 分类与标签来源分区 -->
            <section class="knowledge-asset-section" aria-label="分类与标签">
              <span class="knowledge-detail-label">🏷️ 分类与标签</span>
              <dl class="knowledge-detail-facts">
                <div><dt>分类</dt><dd>{{ knowledgeDetail.category || '未分类' }} <span class="knowledge-source-badge">{{ knowledgeDetail.category_source === 'manual' ? '手动' : '自动' }}</span></dd></div>
                <div><dt>分类原因</dt><dd class="knowledge-reason-text">{{ knowledgeDetail.category_reason || '—' }}</dd></div>
                <div><dt>标签</dt><dd>
                  <span v-if="(knowledgeDetail.tags || []).length === 0">暂无</span>
                  <span v-else>{{ knowledgeDetail.tags.join('、') }}</span>
                  <span class="knowledge-source-badge">{{ knowledgeDetail.tags_source === 'manual' ? '手动' : '自动' }}</span>
                </dd></div>
                <div><dt>标签原因</dt><dd class="knowledge-reason-text">{{ knowledgeDetail.tag_reason || '—' }}</dd></div>
              </dl>
            </section>

            <!-- 原文预览分区 -->
            <section class="knowledge-asset-section" aria-label="原文预览">
              <span class="knowledge-detail-label">📄 原文预览</span>
              <div class="knowledge-detail-content">{{ knowledgeDetail.content }}</div>
            </section>

            <!-- 切片资产分区 -->
            <section class="knowledge-asset-section" aria-label="切片资产">
              <span class="knowledge-detail-label">🔪 切片资产（{{ knowledgeDetail.chunks.length }}）</span>
              <ol class="knowledge-chunk-list">
                <li v-for="chunk in knowledgeDetail.chunks" :key="chunk.chunk_id" class="knowledge-chunk-item">
                  <div class="knowledge-chunk-head">
                    <small>#{{ chunk.chunk_index }}</small>
                    <span class="knowledge-category-tag tiny">{{ chunk.document_category || '未分类' }}</span>
                    <span class="knowledge-chunk-length">{{ chunk.chunk_length || chunk.char_count || 0 }} 字</span>
                    <span v-if="chunk.usage_count > 0" class="knowledge-chunk-usage">引用 {{ chunk.usage_count }} 次</span>
                  </div>
                  <p class="knowledge-chunk-text">{{ chunk.chunk_text }}</p>
                  <div class="knowledge-chunk-tags">
                    <span v-for="t in (chunk.document_tags || [])" :key="t" class="knowledge-doc-tag">{{ t }}</span>
                  </div>
                </li>
              </ol>
            </section>

            <div class="knowledge-detail-actions">
              <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="startKnowledgeEdit">编辑元信息</button>
              <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="reclassifyKnowledgeDoc(knowledgeDetail)">
                <span v-if="knowledgeReclassifying" class="knowledge-spinner tiny" aria-hidden="true"></span>
                重新分类
              </button>
              <button type="button" class="ghost-button tiny danger" :disabled="isKnowledgeBusy" @click="deleteKnowledgeDoc(knowledgeDetail)">删除文档</button>
            </div>
          </template>

          <!-- 编辑视图 -->
          <template v-else>
            <div class="knowledge-edit-form">
              <label>标题
                <input v-model.trim="knowledgeEditForm.title" type="text" :disabled="knowledgeSaving" />
              </label>
              <label>分类
                <input v-model.trim="knowledgeEditForm.category" type="text" placeholder="如：产品资料 / 销售话术" :disabled="knowledgeSaving" />
              </label>
              <label>标签（逗号或空格分隔）
                <input v-model="knowledgeEditForm.tagsText" type="text" placeholder="数字人, 客服, 直播" :disabled="knowledgeSaving" />
              </label>
              <p class="knowledge-edit-hint">编辑元信息不会修改正文和切片内容，但会同步更新切片的分类与标签。</p>
              <div class="knowledge-edit-actions">
                <button type="button" class="primary-button tiny" :disabled="knowledgeSaving" @click="saveKnowledgeEdit">
                  <span v-if="knowledgeSaving" class="knowledge-spinner tiny" aria-hidden="true"></span>
                  {{ knowledgeSaving ? '保存中...' : '保存' }}
                </button>
                <button type="button" class="ghost-button tiny" :disabled="knowledgeSaving" @click="cancelKnowledgeEdit">取消</button>
              </div>
            </div>
          </template>
        </div>
      </section>
      </template>

      <template v-if="knowledgeActiveTab === 'retrieval'">
      <div class="knowledge-search-box">
        <label>AI 检索层</label>
        <p class="knowledge-layer-note">这一层是给 Agent 调用的知识索引，不是原始资料本身。检索结果会带上分数、命中词、原因、来源分类和标签。</p>
        <div class="knowledge-search-row">
          <input
            v-model.trim="knowledgeQuery"
            type="search"
            placeholder="输入关键词搜索知识库"
            :disabled="knowledgeSearching"
            aria-label="搜索关键词"
            @keyup.enter="searchKnowledge"
          />
          <button
            type="button"
            class="ghost-button small"
            :disabled="knowledgeSearching || !knowledgeQuery"
            @click="searchKnowledge"
          >
            <span v-if="knowledgeSearching" class="knowledge-spinner small" aria-hidden="true"></span>
            {{ knowledgeSearching ? '检索中' : '检索' }}
          </button>
        </div>
        <div v-if="knowledgeRetrieveResult" class="knowledge-retrieve-summary">
          <span>命中 {{ knowledgeRetrieveResult.total }} 条</span>
        </div>
        <div v-if="knowledgeSearching" class="knowledge-search-loading" aria-label="检索中">
          <span class="knowledge-spinner" aria-hidden="true"></span>
          <span>正在检索...</span>
        </div>
        <div v-else-if="knowledgeRetrieveResult && knowledgeRetrieveResult.results.length" class="knowledge-hit-list">
          <article v-for="hit in knowledgeRetrieveResult.results" :key="hit.chunk_id" class="knowledge-hit-card">
            <div class="knowledge-hit-head">
              <div class="knowledge-hit-title-group">
                <span v-if="hit.document_category" class="knowledge-category-tag">{{ hit.document_category }}</span>
                <strong>{{ hit.document_title }}</strong>
              </div>
              <span class="knowledge-hit-score">{{ hit.score.toFixed(2) }}</span>
            </div>
            <p class="knowledge-hit-text">{{ hit.chunk_text }}</p>
            <div class="knowledge-hit-meta">
              <span v-for="term in (hit.matched_terms || [])" :key="term" class="knowledge-tag">{{ term }}</span>
              <span v-for="tag in (hit.document_tags || [])" :key="'dt-' + tag" class="knowledge-doc-tag">{{ tag }}</span>
              <small>{{ hit.reason }}</small>
            </div>
            <div class="knowledge-hit-actions">
              <button type="button" class="ghost-button tiny" :disabled="isKnowledgeBusy" @click="openKnowledgeDetail(hit)">查看资料</button>
            </div>
          </article>
        </div>
        <div v-else-if="knowledgeHasSearched && knowledgeRetrieveResult && knowledgeRetrieveResult.total === 0" class="knowledge-empty-state">
          <span class="knowledge-empty-icon" aria-hidden="true">🔍</span>
          <p>没有命中资料</p>
          <small>可以尝试换关键词，或先导入更多资料</small>
        </div>
      </div>

      <div class="knowledge-gen-confirm" aria-label="用于内容生成确认">
        <div class="knowledge-gen-head">
          <span>用于内容生成</span>
          <strong :class="knowledgeGenConfirmClass">{{ knowledgeGenConfirmLabel }}</strong>
        </div>
        <p v-if="knowledgeRetrieveResult && knowledgeRetrieveResult.results.length">
          当前知识库命中 {{ knowledgeRetrieveResult.total }} 条，后续内容生成会自动读取这些命中资料作为 research_bundle 的一部分。
        </p>
        <p v-else>
          暂无命中资料。导入资料后在上方搜索，命中结果会进入后续内容生产上下文（research_bundle 的 knowledge_hits 字段）。
        </p>
        <small>仅本地检索，不调用真实模型，不会自动发布。</small>
      </div>
      </template>

      <template v-if="knowledgeActiveTab === 'structured'">
        <section class="knowledge-layer-section" aria-label="结构化知识层">
          <div class="knowledge-section-head">
            <div>
              <span>结构化知识对象</span>
              <strong>{{ visibleStructuredEntities.length ? `${visibleStructuredEntities.length} 条知识对象` : '等待整理' }}</strong>
              <p>把原始资料沉淀成商品信息、卖点、客服 FAQ、平台规则、品牌调性、爆款案例和设计规范。</p>
            </div>
            <button type="button" class="ghost-button small" :disabled="structuredEntitiesLoading" @click="loadStructuredKnowledge">
              {{ structuredEntitiesLoading ? '加载中' : '刷新' }}
            </button>
          </div>
          <div class="knowledge-filter-row">
            <select v-model="structuredEntityTypeFilter" aria-label="结构化知识类型筛选">
              <option v-for="option in structuredTypeOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
            </select>
          </div>
          <p v-if="structuredEntitiesError" class="knowledge-error" role="alert"><span class="knowledge-error-icon">⚠</span>{{ structuredEntitiesError }}</p>
          <div v-if="structuredEntitiesLoading" class="knowledge-search-loading">
            <span class="knowledge-spinner" aria-hidden="true"></span><span>正在加载结构化知识...</span>
          </div>
          <div v-else-if="visibleStructuredEntities.length" class="knowledge-object-list">
            <article v-for="entity in visibleStructuredEntities" :key="entity.entity_id" class="knowledge-object-card">
              <div class="knowledge-object-head">
                <span class="knowledge-category-tag">{{ knowledgeEntityType(entity) }}</span>
                <strong>{{ entity.name }}</strong>
              </div>
              <p>{{ knowledgeEntitySummary(entity) }}</p>
              <div class="knowledge-hit-meta">
                <span v-for="tag in knowledgeEntityTags(entity)" :key="entity.entity_id + tag" class="knowledge-doc-tag">{{ tag }}</span>
                <small>来源：{{ knowledgeEntitySource(entity) }} · workspace {{ knowledgeWorkspaceLabel }}</small>
              </div>
            </article>
          </div>
          <div v-else class="knowledge-empty-state">
            <span class="knowledge-empty-icon" aria-hidden="true">🧩</span>
            <p>上传资料并完成结构化整理后，这里会展示业务知识对象。</p>
            <small>当前不伪造结构化结果；如果后端为空，页面保持空状态。</small>
          </div>
        </section>
      </template>

      <template v-if="knowledgeActiveTab === 'usage'">
        <section class="knowledge-layer-section" aria-label="员工使用记录层">
          <div class="knowledge-section-head">
            <div>
              <span>员工使用记录</span>
              <strong>{{ usageStats ? `${usageStats.total_records || 0} 条记录` : '未加载' }}</strong>
              <p>员工使用 Agent 后，这里会沉淀使用习惯，用于后续优化建议。</p>
            </div>
            <button type="button" class="ghost-button small" :disabled="usageLoading" @click="loadUsageLayer">
              {{ usageLoading ? '加载中' : '刷新' }}
            </button>
          </div>
          <p v-if="usageError" class="knowledge-error" role="alert"><span class="knowledge-error-icon">⚠</span>{{ usageError }}</p>
          <div v-if="usageStats" class="knowledge-stat-grid">
            <div><span>总记录数</span><strong>{{ usageStats.total_records || 0 }}</strong></div>
            <div><span>已评分</span><strong>{{ usageStats.scored_count || 0 }}</strong></div>
            <div><span>平均评分</span><strong>{{ Number(usageStats.avg_quality_score || 0).toFixed(2) }}</strong></div>
          </div>
          <div v-if="usageLoading" class="knowledge-search-loading">
            <span class="knowledge-spinner" aria-hidden="true"></span><span>正在加载使用记录...</span>
          </div>
          <div v-else-if="usageRecords.length" class="knowledge-object-list">
            <article v-for="record in usageRecords" :key="record.record_id" class="knowledge-object-card">
              <div class="knowledge-object-head">
                <span class="knowledge-category-tag">{{ actionDisplayLabel(record.action) }}</span>
                <strong>{{ record.employee_name || record.employee_id || '未命名员工' }}</strong>
              </div>
              <p v-if="record.generated_content">{{ record.generated_content }}</p>
              <p v-else-if="record.feedback">{{ record.feedback }}</p>
              <p v-else>暂无内容摘要。</p>
              <div class="knowledge-detail-facts compact">
                <div><dt>Agent</dt><dd>{{ record.employee_name || 'AI 员工' }}</dd></div>
                <div><dt>任务类型</dt><dd>{{ actionDisplayLabel(record.action) }}</dd></div>
                <div><dt>用户动作</dt><dd>{{ record.feedback ? '反馈' : '记录' }}</dd></div>
                <div><dt>知识资料</dt><dd>{{ formatUsageKnowledgeCount(record) }} 条</dd></div>
              </div>
              <div class="knowledge-hit-meta">
                <small>{{ record.created_at || '未记录时间' }}</small>
              </div>
            </article>
          </div>
          <div v-else class="knowledge-empty-state">
            <span class="knowledge-empty-icon" aria-hidden="true">📝</span>
            <p>员工使用 Agent 后，这里会沉淀使用习惯，用于后续优化建议。</p>
            <small>当前没有使用记录时不报错，也不会生成假数据。</small>
          </div>
        </section>
      </template>

      <template v-if="knowledgeActiveTab === 'optimization'">
        <section class="knowledge-layer-section" aria-label="Agent 优化层">
          <div class="knowledge-section-head">
            <div>
              <span>Agent 优化建议</span>
              <strong>{{ optimizationSuggestions.length ? `${optimizationSuggestions.length} 条建议` : '等待生成' }}</strong>
              <p>系统只生成建议，不会自动修改 Agent。应用建议必须由管理员确认，且支持回滚。</p>
            </div>
            <div class="knowledge-section-actions">
              <button type="button" class="ghost-button small" :disabled="optimizationLoading" @click="generateKnowledgeOptimizationSuggestions">
                {{ optimizationLoading ? '处理中' : '生成建议' }}
              </button>
              <button type="button" class="ghost-button small" :disabled="optimizationLoading" @click="loadOptimizationLayer">刷新</button>
            </div>
          </div>
          <p v-if="optimizationStatus" class="knowledge-import-status success" role="status">{{ optimizationStatus }}</p>
          <p v-if="optimizationError" class="knowledge-error" role="alert"><span class="knowledge-error-icon">⚠</span>{{ optimizationError }}</p>
          <div v-if="optimizationStats" class="knowledge-stat-grid">
            <div><span>总建议</span><strong>{{ optimizationStats.total_suggestions || 0 }}</strong></div>
            <div><span>已应用变更</span><strong>{{ optimizationStats.total_applied_changes || 0 }}</strong></div>
            <div><span>生效 override</span><strong>{{ activeOverrides.length }}</strong></div>
          </div>
          <div v-if="optimizationLoading" class="knowledge-search-loading">
            <span class="knowledge-spinner" aria-hidden="true"></span><span>正在读取 Agent 优化层...</span>
          </div>
          <div v-else-if="optimizationSuggestions.length" class="knowledge-object-list">
            <article v-for="suggestion in optimizationSuggestions" :key="suggestion.suggestion_id" class="knowledge-object-card">
              <div class="knowledge-object-head">
                <span class="knowledge-category-tag">{{ suggestionDisplayType(suggestion.type) }}</span>
                <strong>{{ suggestion.title || suggestionDisplayType(suggestion.type) }}</strong>
              </div>
              <p>{{ suggestion.description }}</p>
              <div class="knowledge-hit-meta">
                <span class="knowledge-doc-tag">{{ suggestionStatusLabel(suggestion.status) }}</span>
                <span class="knowledge-doc-tag">{{ priorityDisplayLabel(suggestion.priority) }}</span>
                <small>证据：{{ evidenceSummary(suggestion.evidence) }}</small>
              </div>
              <div class="knowledge-doc-actions">
                <button v-if="suggestion.status === 'pending'" type="button" class="ghost-button tiny" :disabled="optimizationActingId === suggestion.suggestion_id" @click="reviewKnowledgeOptimization(suggestion, 'approved')">采纳</button>
                <button v-if="suggestion.status === 'pending'" type="button" class="ghost-button tiny" :disabled="optimizationActingId === suggestion.suggestion_id" @click="reviewKnowledgeOptimization(suggestion, 'rejected')">忽略</button>
                <button v-if="suggestion.status === 'approved'" type="button" class="ghost-button tiny" :disabled="optimizationActingId === suggestion.suggestion_id" @click="applyKnowledgeOptimization(suggestion)">应用</button>
                <button v-if="suggestion.status === 'applied'" type="button" class="ghost-button tiny danger" :disabled="optimizationActingId === suggestion.suggestion_id" @click="revertKnowledgeOptimization(suggestion)">回滚</button>
              </div>
            </article>
          </div>
          <div v-else class="knowledge-empty-state">
            <span class="knowledge-empty-icon" aria-hidden="true">🛠️</span>
            <p>暂无优化建议。</p>
            <small>有足够使用记录后，可由管理员点击“生成建议”。不会自动改 prompt。</small>
          </div>
          <div class="knowledge-gen-confirm">
            <div class="knowledge-gen-head">
              <span>active_overrides 摘要</span>
              <strong :class="activeOverrides.length ? 'confirmed' : 'pending'">{{ activeOverrides.length ? `${activeOverrides.length} 条生效` : '暂无生效' }}</strong>
            </div>
            <p v-if="activeOverrides.length">当前已有本地 override 生效；管理员可以在建议卡片中执行回滚。</p>
            <p v-else>当前没有生效中的 override。</p>
            <small>已应用变更日志：{{ appliedChanges.length }} 条。</small>
          </div>
        </section>
      </template>

      <template v-if="knowledgeActiveTab === 'settings'">
        <section class="knowledge-layer-section" aria-label="设置与导出">
          <div class="knowledge-section-head">
            <div>
              <span>设置 / 导出</span>
              <strong>Workspace：{{ knowledgeWorkspaceLabel }}</strong>
              <p>展示五层状态、导出入口和本地 Demo 安全边界。</p>
            </div>
            <button type="button" class="ghost-button small" :disabled="knowledgeExportLoading" @click="exportKnowledgeData">
              {{ knowledgeExportLoading ? '导出中' : '导出知识库' }}
            </button>
          </div>
          <p v-if="knowledgeExportStatus" class="knowledge-import-status success" role="status">{{ knowledgeExportStatus }}</p>
          <p v-if="knowledgeExportError" class="knowledge-error" role="alert"><span class="knowledge-error-icon">⚠</span>{{ knowledgeExportError }}</p>
          <p v-if="knowledgeLayersError" class="knowledge-error" role="alert"><span class="knowledge-error-icon">⚠</span>{{ knowledgeLayersError }}</p>
          <div class="knowledge-stat-grid">
            <div v-for="item in knowledgeStatusCards" :key="item.label">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
            </div>
          </div>
          <div class="knowledge-layer-status-list">
            <article v-for="layer in knowledgeLayerCards" :key="layer.order" class="knowledge-object-card">
              <div class="knowledge-object-head">
                <span class="knowledge-category-tag">L{{ layer.order }}</span>
                <strong>{{ layer.name }}</strong>
              </div>
              <p>{{ layer.description }}</p>
              <div class="knowledge-hit-meta">
                <span class="knowledge-doc-tag">{{ layer.status === 'implemented' ? '已实现' : layer.status }}</span>
              </div>
            </article>
          </div>
          <div class="knowledge-boundary-box">
            <strong>安全边界</strong>
            <ul>
              <li>不自动发布。</li>
              <li>不自动改 prompt，管理员确认后才应用 Agent 优化。</li>
              <li>不调用真实模型，除非用户明确确认真实生成。</li>
              <li>导出只读取本地知识库数据，不上传外部平台。</li>
            </ul>
          </div>
        </section>
      </template>
      </template>
    </section>

    <section v-else-if="leftPanelMode === 'library'" class="history-workspace history-browser-workspace" aria-label="历史记录工作区">
      <header class="workspace-page-header history-workspace-header history-browser-header">
        <div class="workspace-title-block">
          <span class="workspace-kicker">历史记录</span>
          <h2>查看生成结果档案</h2>
          <p>回到任意历史任务，复制主稿、平台版本、封面方案和发布包。</p>
          <small class="history-mini-summary">{{ historyMiniSummary }}</small>
        </div>
        <div class="workspace-header-actions history-header-actions">
          <button type="button" class="ghost-button small" :disabled="isBusy" @click="refreshList">
            {{ isLoading ? '刷新中' : '刷新记录' }}
          </button>
          <button type="button" class="primary-button small" @click="showProgressPanel">去创作台</button>
        </div>
      </header>

      <section v-if="taskLibraryCards.length || taskSearchQuery.trim()" class="history-browser-layout">
        <aside class="history-task-sidebar" aria-label="任务记录">
          <div class="history-sidebar-head">
            <div>
              <span>任务记录</span>
              <strong>{{ taskLibraryCards.length ? `${taskLibraryCards.length} 条` : '暂无匹配' }}</strong>
            </div>
            <small>{{ taskLibraryStatusLabel }}</small>
          </div>

          <label class="history-search-label browser-search">
            <span>搜索标题、摘要、平台、状态</span>
            <input
              v-model="taskSearchQuery"
              class="task-library-search"
              type="search"
              placeholder="搜索标题、摘要、平台或状态"
              aria-label="搜索历史记录"
            />
          </label>

          <div class="task-filter-tabs history-filter-tabs history-browser-filters" role="tablist" aria-label="历史记录筛选">
            <button
              v-for="filter in historyBrowserFilters"
              :key="filter.value"
              type="button"
              :class="{ active: taskStatusFilter === filter.value }"
              @click="taskStatusFilter = filter.value"
            >
              {{ filter.label }}
            </button>
          </div>

          <div v-if="taskLibraryCards.length" class="history-task-list history-browser-list">
            <article
              v-for="item in taskLibraryCards"
              :key="item.threadId"
              :class="['history-task-card', { active: item.threadId === currentThreadId, archived: item.isArchived }]"
            >
              <button
                type="button"
                class="history-task-main"
                :disabled="isBusy"
                @click="openThread(item.threadId)"
              >
                <div class="history-task-topline">
                  <strong>{{ item.title }}</strong>
                  <span>{{ item.badge }}</span>
                </div>
                <p>{{ item.summary }}</p>
                <div class="history-task-meta">
                  <small>{{ item.typeLabel }}</small>
                  <small>{{ item.updatedLabel }}</small>
                </div>
              </button>
              <div class="history-task-actions" aria-label="历史任务操作">
                <button type="button" :disabled="isBusy" @click="duplicateWorkflow(item)">复用任务</button>
                <button type="button" :disabled="isBusy" @click="renameWorkflow(item)">改名</button>
                <button type="button" :disabled="isBusy" @click="archiveWorkflow(item)">
                  {{ item.isArchived ? '取消归档' : '归档' }}
                </button>
                <button type="button" class="danger" :disabled="isBusy" @click="deleteWorkflow(item)">删除</button>
              </div>
            </article>
          </div>

          <div v-else class="history-empty-state">
            <strong>没有找到匹配记录</strong>
            <p>换个关键词或筛选条件试试。</p>
          </div>
        </aside>

        <main class="history-content-preview history-full-viewer" aria-label="完整生成内容查看器">
          <template v-if="selectedHistoryCard">
            <div class="history-preview-hero">
              <div>
                <span>完整生成内容</span>
                <h3>{{ selectedHistoryCard.title }}</h3>
                <p>{{ selectedHistoryCard.summary }}</p>
              </div>
              <div class="history-preview-actions">
                <button type="button" class="primary-button small" :disabled="!selectedHistoryCopyText" @click="copySelectedHistoryContent">
                  复制全部内容
                </button>
                <button type="button" class="ghost-button small" :disabled="isBusy" @click="duplicateWorkflow(selectedHistoryCard)">
                  复用任务
                </button>
                <button type="button" class="ghost-button small" :disabled="isBusy" @click="continueSelectedHistoryTask">
                  继续创作
                </button>
              </div>
            </div>

            <div class="history-preview-meta" aria-label="任务元信息">
              <span>{{ selectedHistoryCard.badge }}</span>
              <span>{{ selectedHistoryCard.updatedLabel }}</span>
              <span>{{ selectedHistoryCard.typeLabel }}</span>
              <span>本地保存 · 不会自动发布</span>
            </div>

            <p v-if="historyDetailLoading" class="history-copy-status" role="status">正在读取主稿、平台稿、封面方案和发布包...</p>
            <p v-if="historyDetailError" class="history-copy-status warning" role="status">{{ historyDetailError }}</p>
            <p v-if="historyCopyStatus" class="history-copy-status" role="status">{{ historyCopyStatus }}</p>

            <div class="history-content-tabs" role="tablist" aria-label="历史内容类型">
              <button
                v-for="tab in historyContentTabs"
                :key="tab.id"
                type="button"
                :class="{ active: historyActiveContentTab === tab.id }"
                @click="historyActiveContentTab = tab.id"
              >
                {{ tab.label }}
              </button>
            </div>

            <section v-if="visibleHistoryContentSections.length" class="history-content-viewer-body">
              <article
                v-for="section in visibleHistoryContentSections"
                :key="section.id"
                :class="['history-content-section', 'full-content-block', { main: section.id === 'article' }]"
              >
                <div class="history-content-section-head">
                  <span>{{ section.kicker }}</span>
                  <div class="history-content-copy-group">
                    <strong>{{ section.meta }}</strong>
                    <button type="button" class="ghost-button tiny" :disabled="!section.copyText" @click="copyHistoryContentBlock(section)">
                      复制
                    </button>
                  </div>
                </div>
                <div v-if="section.error" class="history-empty-state compact">
                  <strong>读取失败</strong>
                  <p>{{ section.error }}</p>
                </div>
                <div v-else-if="section.type === 'knowledge' && section.hits?.length" class="history-knowledge-hit-list">
                  <article v-for="(hit, index) in section.hits" :key="`history-hit-${index}`">
                    <strong>{{ hit.document_title || hit.source_title || hit.title || '知识库资料' }}</strong>
                    <small>{{ [hit.document_category, ...(hit.document_tags || [])].filter(Boolean).join(' · ') }}</small>
                    <p>{{ hit.chunk_text || hit.text || hit.reason || '暂无片段' }}</p>
                  </article>
                </div>
                <pre v-else-if="section.copyText" class="history-full-text">{{ section.copyText }}</pre>
                <div v-else class="history-empty-state compact">
                  <strong>{{ section.emptyTitle || '这部分没有保存完整内容' }}</strong>
                  <p>{{ section.emptyText || '旧任务可能只保存了摘要，没有保存对应 artifact。' }}</p>
                </div>
              </article>
            </section>

            <section v-else class="history-content-section main">
              <div class="history-empty-state compact">
                <strong>这条历史记录没有保存完整正文</strong>
                <p>{{ selectedHistoryOutputSummary }}</p>
              </div>
            </section>
          </template>

          <div v-else class="history-empty-state history-preview-empty">
            <strong>{{ taskLibraryCards.length ? '选择一条任务查看生成内容' : '换个关键词或筛选条件试试' }}</strong>
            <p>{{ taskLibraryCards.length ? '点击左侧任务后，右侧会展示生成正文、平台版本和知识库引用。' : '当前筛选没有匹配记录。' }}</p>
          </div>
        </main>
      </section>

      <div v-else class="history-empty-state history-full-empty">
        <strong>还没有历史记录</strong>
        <p>在创作台生成内容后，任务会出现在这里，方便后续复用。</p>
        <button type="button" class="primary-button small" @click="showProgressPanel">去创作台</button>
      </div>
    </section>

    <section v-else class="studio-grid" aria-label="AI 自媒体运营工作台">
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
            <p>产品台默认不展开原始 JSON；如需查看完整结构、history、diff 或 audit，请联系管理员查看技术详情。</p>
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
          <p>管理员可直接访问技术详情页面检查 provider 和 artifact。</p>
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
  updateGugaWorkflowMetadata,
  listKnowledgeDocuments,
  createKnowledgeDocument,
  retrieveKnowledge,
  getKnowledgeDocumentDetail,
  deleteKnowledgeDocument,
  updateKnowledgeDocument,
  reclassifyKnowledgeDocument,
  uploadKnowledgeFile,
  uploadKnowledgeMedia,
  fetchKnowledgeLayers,
  fetchEntities,
  fetchUsageRecords,
  fetchUsageStats,
  fetchOptimizationSuggestions,
  fetchOptimizationStats,
  generateOptimizationSuggestions,
  reviewOptimizationSuggestion,
  applyOptimizationSuggestion,
  revertOptimizationSuggestion,
  fetchAppliedChanges,
  fetchActiveOverrides,
  exportKnowledgeWorkspace,
  getAgentConfig,
  saveAgentConfig,
  resetAgentConfig,
  listAgentConfigPresets,
  applyAgentConfigPreset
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
const historyCopyStatus = ref('')
const qualitySummary = ref({})
const workflowPrePublishGate = ref({})
const workflowMetadata = ref({})
const providerStatus = ref({})
const providerConfigStatus = ref({})
const providerStatusError = ref('')
const showProviderDiagnostics = ref(false)
const leftPanelMode = ref('progress')
const knowledgeDocuments = ref([])
const knowledgeWorkspaceId = ref('default')  // 工作空间 ID，默认使用 default，避免资料分散到根知识库
const knowledgeError = ref('')
const knowledgeNewTitle = ref('')
const knowledgeNewContent = ref('')
const knowledgeQuery = ref('')
const knowledgeRetrieveResult = ref(null)
const knowledgeImportStatus = ref('')
const knowledgeImportSuccess = ref(false)
const isKnowledgeBusy = ref(false)
const knowledgeLoadingDocs = ref(false)
const knowledgeImporting = ref(false)
const knowledgeSearching = ref(false)
const knowledgeHasSearched = ref(false)
const knowledgeDetail = ref(null)
const knowledgeDetailLoading = ref(false)
const knowledgeEditing = ref(false)
const knowledgeEditForm = reactive({ title: '', category: '', tagsText: '' })
const knowledgeSaving = ref(false)
const knowledgeDeleting = ref(false)
const knowledgeReclassifying = ref(false)
const knowledgeManageError = ref('')
const knowledgeManageStatus = ref('')
const knowledgeUploading = ref(false)
const knowledgeUploadStatus = ref('')
const knowledgeUploadSuccess = ref(false)
const knowledgeUploadError = ref('')
const knowledgeFileInput = ref(null)
const knowledgeMediaInput = ref(null)
const knowledgeMediaUploading = ref(false)
const knowledgeMediaStatus = ref('')
const knowledgeMediaSuccess = ref(false)
const knowledgeMediaError = ref('')
let _knowledgeSuccessTimer = null
const knowledgeViewMode = ref('simple')
const knowledgeActiveTab = ref('raw')
const knowledgeTabs = [
  { id: 'raw', label: '原始资料', layer: 'L1', note: '上传、分类、切片和资料管理' },
  { id: 'structured', label: '结构化知识', layer: 'L2', note: '业务对象、卖点、FAQ 和规则' },
  { id: 'retrieval', label: 'AI 检索', layer: 'L3', note: '给 Agent 调用的知识索引' },
  { id: 'usage', label: '使用记录', layer: 'L4', note: '沉淀员工使用和反馈' },
  { id: 'optimization', label: 'Agent 优化', layer: 'L5', note: '建议、审核、应用和回滚' },
  { id: 'settings', label: '设置/导出', layer: '配置', note: 'workspace、边界和备份' },
]
const knowledgeLayers = ref([])
const knowledgeLayersLoading = ref(false)
const knowledgeLayersError = ref('')
const structuredEntities = ref([])
const structuredEntitiesLoading = ref(false)
const structuredEntitiesError = ref('')
const structuredEntityTypeFilter = ref('')
const usageRecords = ref([])
const usageStats = ref(null)
const usageLoading = ref(false)
const usageError = ref('')
const optimizationSuggestions = ref([])
const optimizationStats = ref(null)
const activeOverrides = ref([])
const appliedChanges = ref([])
const optimizationLoading = ref(false)
const optimizationError = ref('')
const optimizationStatus = ref('')
const optimizationActingId = ref('')
const knowledgeExportLoading = ref(false)
const knowledgeExportError = ref('')
const knowledgeExportStatus = ref('')
const agentSettingsAgentId = ref('content_writer')
const agentSettingsLoading = ref(false)
const agentSettingsSaving = ref(false)
const agentSettingsResetting = ref(false)
const agentSettingsError = ref('')
const agentSettingsStatus = ref('')
const agentSettingsConfig = ref(null)
const agentPresetList = ref([])
const agentPresetLoading = ref(false)
const agentPresetApplying = ref('')
let agentSettingsStatusTimer = null
const agentStyleQuickTags = ['专业', '口语化', '小红书种草', '高端感', '轻奢感', '克制', '活泼']
const agentSettingsForm = reactive({
  preset_id: '',
  preset_name: '',
  name: '',
  agent_type: 'content_ops',
  industry: '自定义',
  role_prompt: '',
  text_prompt: '',
  cover_prompt: '',
  style_tagsText: '',
  output_rulesText: '',
  forbidden_wordsText: '',
  output_format: '标题 + 正文 + 标签',
  preferred_categoriesText: '',
  visual_style_tagsText: '',
  visual_elementsText: '',
  cover_text_rulesText: '',
  visual_negative_rulesText: '',
  visual_prompt_extra: '',
  knowledge_policy: {
    mode: 'manual_select',
    min_hits: 1,
  },
})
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
const historyDetailLoading = ref(false)
const historyDetailError = ref('')
const historyDetailArtifacts = reactive({})
const historyActiveContentTab = ref('all')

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
const agentSettingsBusy = computed(() => agentSettingsLoading.value || agentSettingsSaving.value || agentSettingsResetting.value || Boolean(agentPresetApplying.value))
const agentSettingsWorkspaceLabel = computed(() => knowledgeWorkspaceId.value || 'default')
const topbarTitle = computed(() => {
  if (leftPanelMode.value === 'agentSettings') return 'AI 员工配置台'
  if (leftPanelMode.value === 'knowledge') return '私有资料库'
  if (leftPanelMode.value === 'library') return '历史记录'
  return 'AI 自媒体运营工作台'
})
const topbarSubtitle = computed(() => (
  leftPanelMode.value === 'agentSettings'
    ? '设置行业、语气、规则和知识库引用方式'
    : leftPanelMode.value === 'knowledge'
      ? '上传企业资料，AI 员工会自动整理并在后续任务中引用'
      : leftPanelMode.value === 'library'
        ? '查看过往内容任务、生成结果和可复用素材'
        : '输入素材，生成多平台内容包和本地发布包'
))
const agentPolicyLabels = {
  auto: '自动引用',
  manual_select: '生成前选择',
  required: '必须引用',
  off: '不使用知识库',
}
const agentKnowledgePolicyLabel = computed(() => agentPolicyLabels[agentSettingsForm.knowledge_policy.mode] || '生成前选择')
const agentPreferredCategoryLabel = computed(() => normalizeTextList(agentSettingsForm.preferred_categoriesText).join('、') || '暂无指定')
const agentForbiddenWordCount = computed(() => normalizeTextList(agentSettingsForm.forbidden_wordsText).length)
const agentStyleTagCount = computed(() => normalizeTextList(agentSettingsForm.style_tagsText).length)
const agentVisualStyleLabel = computed(() => normalizeTextList(agentSettingsForm.visual_style_tagsText).join('\u3001') || '\u672a\u8bbe\u7f6e')
const agentVisualElementCount = computed(() => normalizeTextList(agentSettingsForm.visual_elementsText).length)
const agentVisualNegativeCount = computed(() => normalizeTextList(agentSettingsForm.visual_negative_rulesText).length)
const agentPresetLabel = computed(() => agentSettingsForm.preset_name || agentSettingsForm.preset_id || '通用内容运营')
const agentTextPromptCharCount = computed(() => String(agentSettingsForm.text_prompt || '').trim().length)
const agentCoverPromptCharCount = computed(() => String(agentSettingsForm.cover_prompt || '').trim().length)
const agentIndustryOptions = ['\u81ea\u5b9a\u4e49', '\u670d\u88c5', '\u7f8e\u5986', '\u672c\u5730\u751f\u6d3b', '\u6559\u80b2', '\u6570\u5b57\u4eba', 'AI \u81ea\u5a92\u4f53']
const agentSettingsCustomIndustryOption = computed(() => {
  const industry = String(agentSettingsForm.industry || '').trim()
  return industry && !agentIndustryOptions.includes(industry) ? industry : ''
})

const agentPresetShortLabels = {
  guga_ai_content_ops: 'AI 工具 / 内容运营',
  business_operator: '商业观点 / 课程口播',
  ecommerce_content_ops: '小红书 / 抖音种草',
  custom_content_ops: '自定义',
}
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
        updatedLabel: formatWorkflowTime(item.updated_at || item.created_at) || '暂无时间',
        typeLabel: outputs.join(' · ') || workflowStatusLabel(item.status),
      }
    })
})

const historyBrowserFilters = computed(() => (
  taskStatusFilters.filter(item => ['all', 'real', 'demo', 'package-ready', 'archived'].includes(item.value))
))

const historyOverviewCards = computed(() => {
  const rows = (workflowList.value || []).filter(item => !item.is_deleted && item.project_status !== 'deleted')
  const activeRows = rows.filter(item => !item.is_archived && item.project_status !== 'archived')
  const completedRows = rows.filter(item => item.has_publish_package || String(item.status || '').toLowerCase().includes('publish'))
  const reusableRows = rows.filter(item => item.has_publish_package || Object.keys(item.content_counts || {}).length)
  const latest = rows
    .map(item => item.updated_at || item.created_at)
    .filter(Boolean)
    .sort((a, b) => String(b).localeCompare(String(a)))[0]
  return [
    { label: '全部记录', value: String(rows.length), note: '本地保存的内容任务' },
    { label: '可见记录', value: String(activeRows.length), note: '不含归档和删除项' },
    { label: '已完成', value: String(completedRows.length), note: '已生成发布包或完成内容' },
    { label: '最近更新', value: formatWorkflowTime(latest) || '暂无', note: reusableRows.length ? `${reusableRows.length} 条可复用` : '生成后可复用' },
  ]
})

const historyMiniSummary = computed(() => {
  const cards = historyOverviewCards.value
  const total = cards.find(item => item.label === '全部记录')?.value || '0'
  const done = cards.find(item => item.label === '已完成')?.value || '0'
  const latest = cards.find(item => item.label === '最近更新')?.value || '暂无'
  return `${total} 条记录 · ${done} 条已完成 · 最近更新 ${latest}`
})

const historyListTitle = computed(() => {
  if (taskSearchQuery.value.trim()) return '搜索结果'
  const current = taskStatusFilters.find(item => item.value === taskStatusFilter.value)
  return current?.label ? `${current.label}记录` : '历史任务'
})

const selectedHistoryCard = computed(() => {
  if (!taskLibraryCards.value.length) return null
  return taskLibraryCards.value.find(item => item.threadId === currentThreadId.value) || taskLibraryCards.value[0]
})

const selectedHistoryRefs = computed(() => historyRefsFromRaw(selectedHistoryCard.value?.raw || {}))

const historyContentTabs = computed(() => ([
  { id: 'all', label: '全部' },
  { id: 'article', label: '主稿' },
  { id: 'xiaohongshu', label: '小红书' },
  { id: 'wechat', label: '公众号' },
  { id: 'douyin', label: '抖音图文' },
  { id: 'x_twitter', label: 'X/Twitter' },
  { id: 'cover', label: '封面' },
  { id: 'package', label: '发布包' },
  { id: 'knowledge', label: '知识库引用' },
]))

const historyContentSections = computed(() => buildHistoryContentSections())

const visibleHistoryContentSections = computed(() => {
  if (historyActiveContentTab.value === 'all') return historyContentSections.value
  const platformAliases = {
    xiaohongshu: ['platform:xiaohongshu', 'platform:xhs'],
    wechat: ['platform:wechat', 'platform:公众号'],
    douyin: ['platform:douyin', 'platform:douyin_image'],
    x_twitter: ['platform:x_twitter', 'platform:twitter', 'platform:x-twitter'],
  }
  const aliases = platformAliases[historyActiveContentTab.value] || [historyActiveContentTab.value]
  return historyContentSections.value.filter(section => aliases.includes(section.id) || aliases.includes(section.group))
})

const selectedHistoryOutputLabel = computed(() => {
  const raw = selectedHistoryCard.value?.raw || {}
  const counts = raw.content_counts || {}
  const parts = [
    refs.article_ref && selectedHistoryCard.value?.threadId === currentThreadId.value ? '主稿' : '',
    Number(counts.platforms || 0) ? `${counts.platforms} 个平台版本` : '',
    Number(counts.assets || 0) ? `${counts.assets} 张封面` : '',
    raw.has_publish_package ? '本地发布包' : '',
  ].filter(Boolean)
  return parts.join(' · ') || '暂无完整生成结果'
})

const selectedHistoryOutputSummary = computed(() => {
  const raw = selectedHistoryCard.value?.raw || {}
  if (selectedHistoryCard.value?.threadId === currentThreadId.value && activeOutputText.value) {
    return truncateText(activeOutputText.value, 120)
  }
  return truncateText(raw.summary || workflowStatusDescription(raw), 120)
})

const selectedHistoryContentText = computed(() => {
  if (!selectedHistoryCard.value) return ''
  if (selectedHistoryCard.value.threadId === currentThreadId.value && activeOutputText.value) {
    return activeOutputText.value
  }
  const raw = selectedHistoryCard.value.raw || {}
  return raw.preview_text || raw.output_preview || raw.summary || workflowStatusDescription(raw)
})

const selectedHistoryContentBlocks = computed(() => {
  const text = String(selectedHistoryContentText.value || '')
    .replace(/\r/g, '')
    .split(/\n{2,}|\n/)
    .map(line => line.replace(/^#{1,4}\s+/, '').replace(/^[-*]\s+/, '').trim())
    .filter(Boolean)
  return text.slice(0, 10)
})

const selectedHistoryOutputChips = computed(() => {
  const raw = selectedHistoryCard.value?.raw || {}
  const counts = raw.content_counts || {}
  const chips = []
  if (selectedHistoryCard.value?.threadId === currentThreadId.value) {
    outputTabs.value.forEach(tab => chips.push(tab.label))
  }
  const platformCount = Number(counts.platforms || 0)
  const assetCount = Number(counts.assets || 0)
  if (platformCount) chips.push(`${platformCount} 个平台版本`)
  if (assetCount) chips.push(`${assetCount} 张封面`)
  if (raw.has_publish_package) chips.push('本地发布包')
  if (workflowIsDemo(raw)) chips.push('演示案例')
  return [...new Set(chips)].slice(0, 8)
})

const selectedHistoryAssetLabel = computed(() => {
  const count = selectedHistoryOutputChips.value.length
  return count ? `${count} 项可查看内容` : '暂无平台版本'
})

const selectedHistoryCopyText = computed(() => {
  const sections = historyContentSections.value.filter(section => section.copyText)
  if (sections.length) {
    return sections.map(section => `【${section.kicker}】\n${section.copyText}`).join('\n\n---\n\n')
  }
  const blocks = selectedHistoryContentBlocks.value
  if (blocks.length) return blocks.join('\n\n')
  return selectedHistoryOutputSummary.value || ''
})

const selectedHistoryKnowledgeHits = computed(() => {
  const raw = selectedHistoryCard.value?.raw || {}
  const candidates = [
    raw.knowledge_hits,
    raw.metadata?.knowledge_hits,
    raw.metadata?.research_bundle?.knowledge_hits,
  ].find(value => Array.isArray(value))
  return Array.isArray(candidates) ? candidates : []
})

const selectedHistoryKnowledgeLabel = computed(() => {
  const count = selectedHistoryKnowledgeHits.value.length
  return count ? `使用了 ${count} 条资料` : '暂无知识库命中记录'
})

const selectedHistoryKnowledgeSummary = computed(() => {
  const hits = selectedHistoryKnowledgeHits.value
  if (!hits.length) return '这条历史记录里没有保存知识库命中；后续生成任务命中资料后会在这里展示。'
  return hits
    .slice(0, 3)
    .map(hit => hit.document_title || hit.source_title || hit.title || hit.chunk_text || hit.text)
    .filter(Boolean)
    .map(text => truncateText(text, 34))
    .join('、')
})

function historyRefsFromRaw(raw) {
  const metadata = raw?.metadata || {}
  const state = raw?.state || {}
  const refsValue = metadata.refs || raw?.refs || {}
  const platformDraftRefs = {
    ...(raw?.platform_draft_refs || {}),
    ...(state.platform_draft_refs || {}),
    ...(metadata.platform_draft_refs || {}),
    ...(refsValue.platform_draft_refs || {}),
  }
  return {
    research_bundle_ref: raw?.research_bundle_ref || state.research_bundle_ref || metadata.research_bundle_ref || refsValue.research_bundle_ref || '',
    article_ref: raw?.article_ref || state.article_ref || metadata.article_ref || refsValue.article_ref || '',
    platform_draft_refs: platformDraftRefs,
    visual_plan_ref: raw?.visual_plan_ref || state.visual_plan_ref || metadata.visual_plan_ref || refsValue.visual_plan_ref || '',
    generated_assets_ref: raw?.generated_assets_ref || state.generated_assets_ref || metadata.generated_assets_ref || refsValue.generated_assets_ref || '',
    publish_package_ref: raw?.publish_package_ref || state.publish_package_ref || metadata.publish_package_ref || refsValue.publish_package_ref || '',
  }
}

function artifactEntry(ref) {
  return ref ? historyDetailArtifacts[ref] : null
}

function artifactRawText(ref) {
  const entry = artifactEntry(ref)
  if (!entry || entry.error) return ''
  const artifact = entry.data || {}
  if (typeof artifact.raw_text === 'string') return artifact.raw_text
  if (typeof artifact.text === 'string') return artifact.text
  if (artifact.parsed_json) return JSON.stringify(artifact.parsed_json, null, 2)
  return ''
}

function artifactParsedJson(ref) {
  const entry = artifactEntry(ref)
  if (!entry || entry.error) return null
  const artifact = entry.data || {}
  if (artifact.parsed_json && typeof artifact.parsed_json === 'object') return artifact.parsed_json
  const raw = artifact.raw_text || artifact.text || ''
  if (!raw || typeof raw !== 'string') return null
  try {
    return JSON.parse(raw)
  } catch (error) {
    return null
  }
}

function artifactError(ref) {
  const entry = artifactEntry(ref)
  return entry?.error || ''
}

function platformDraftText(ref) {
  const parsed = artifactParsedJson(ref)
  if (parsed) {
    const candidates = [
      parsed.content,
      parsed.text,
      parsed.body,
      parsed.draft,
      parsed.markdown,
      parsed.raw_text,
      parsed.platform_text,
    ].filter(value => typeof value === 'string' && value.trim())
    if (candidates.length) return candidates[0]
  }
  return artifactRawText(ref)
}

function visualPlanText(ref) {
  const parsed = artifactParsedJson(ref)
  if (!parsed) return artifactRawText(ref)
  const plans = Array.isArray(parsed) ? parsed : Array.isArray(parsed.plans) ? parsed.plans : Array.isArray(parsed.cover_plans) ? parsed.cover_plans : [parsed]
  return plans.map((plan, index) => {
    const textPack = plan.text_pack || {}
    const rows = [
      `封面方案 ${index + 1}`,
      `平台：${platformName(plan.platform || plan.target_platform || '')}`,
      `标题：${plan.title_text || textPack.title || textPack.headline || '未保存'}`,
      `尺寸：${plan.aspect_ratio || plan.ratio || '未保存'}`,
      `风格：${plan.cover_style || plan.style || '未保存'}`,
      `封面文字：${JSON.stringify(textPack, null, 2)}`,
      `提示词：\n${plan.prompt || plan.image_prompt || plan.cover_prompt || '未保存封面提示词'}`,
    ]
    return rows.filter(Boolean).join('\n')
  }).join('\n\n---\n\n')
}

function publishPackageText(ref) {
  const parsed = artifactParsedJson(ref)
  if (!parsed) return artifactRawText(ref)
  const text = parsed.text || parsed.content || {}
  const platformDrafts = text.platform_drafts || parsed.platform_drafts || {}
  const rows = [
    `发布包：${parsed.title || parsed.topic || text.title || '本地发布包'}`,
    `状态：${parsed.status || parsed.project_status || '本地保存，不会自动发布'}`,
    `主稿：${text.article ? truncateText(text.article, 1000) : '未保存'}`,
    ...Object.entries(platformDrafts).map(([platform, value]) => `${platformName(platform)}：\n${typeof value === 'string' ? value : JSON.stringify(value, null, 2)}`),
  ]
  return rows.filter(Boolean).join('\n\n')
}

function researchBundleKnowledgeHits() {
  const parsed = artifactParsedJson(selectedHistoryRefs.value.research_bundle_ref)
  const candidates = [
    parsed?.knowledge_hits,
    parsed?.research_bundle?.knowledge_hits,
    parsed?.knowledge?.hits,
  ].find(value => Array.isArray(value))
  return Array.isArray(candidates) ? candidates : []
}

function formatKnowledgeHitsText(hits) {
  return hits.map((hit, index) => [
    `${index + 1}. ${hit.document_title || hit.source_title || hit.title || '知识库资料'}`,
    hit.document_category ? `分类：${hit.document_category}` : '',
    Array.isArray(hit.document_tags) && hit.document_tags.length ? `标签：${hit.document_tags.join('、')}` : '',
    hit.reason ? `原因：${hit.reason}` : '',
    hit.chunk_text || hit.text || '',
  ].filter(Boolean).join('\n')).join('\n\n')
}

function buildHistoryContentSections() {
  const raw = selectedHistoryCard.value?.raw || {}
  const selectedRefs = selectedHistoryRefs.value
  const sections = []
  const articleText = selectedRefs.article_ref ? artifactRawText(selectedRefs.article_ref) : ''
  sections.push({
    id: 'article',
    group: 'article',
    type: 'text',
    kicker: '主稿全文',
    meta: selectedRefs.article_ref ? 'artifact 主稿' : '未保存主稿 ref',
    copyText: articleText,
    error: artifactError(selectedRefs.article_ref),
    emptyTitle: '这条记录没有保存主稿全文',
    emptyText: selectedHistoryOutputSummary.value,
  })
  const standardPlatforms = ['xiaohongshu', 'wechat', 'douyin', 'x_twitter']
  const platformRefEntries = Object.entries(selectedRefs.platform_draft_refs || {})
  const platformRefMap = platformRefEntries.reduce((acc, [platform, ref]) => {
    acc[normalizePlatformKey(platform)] = ref
    return acc
  }, {})
  const platformKeys = [
    ...standardPlatforms,
    ...platformRefEntries
      .map(([platform]) => normalizePlatformKey(platform))
      .filter(platform => platform && !standardPlatforms.includes(platform)),
  ]
  platformKeys.forEach((platform) => {
    const ref = platformRefMap[platform] || ''
    sections.push({
      id: `platform:${platform}`,
      group: `platform:${platform}`,
      type: 'text',
      kicker: `${platformName(platform)}版本全文`,
      meta: ref ? 'artifact 平台稿' : '未保存平台稿 ref',
      copyText: ref ? platformDraftText(ref) : '',
      error: artifactError(ref),
      emptyTitle: `这条任务没有保存${platformName(platform)}版本`,
      emptyText: '旧任务可能只保存了平台标签，没有保存完整正文。',
    })
  })
  sections.push({
    id: 'cover',
    group: 'cover',
    type: 'text',
    kicker: '封面方案 / 封面提示词',
    meta: selectedRefs.visual_plan_ref ? 'visual plan artifact' : '未保存封面方案 ref',
    copyText: selectedRefs.visual_plan_ref ? visualPlanText(selectedRefs.visual_plan_ref) : '',
    error: artifactError(selectedRefs.visual_plan_ref),
    emptyTitle: '这条任务没有保存封面方案',
    emptyText: '生成封面方案后，会在这里展示标题、尺寸、风格和 prompt。',
  })
  sections.push({
    id: 'package',
    group: 'package',
    type: 'text',
    kicker: '本地发布包摘要',
    meta: selectedRefs.publish_package_ref ? 'publish package artifact' : '未保存发布包 ref',
    copyText: selectedRefs.publish_package_ref ? publishPackageText(selectedRefs.publish_package_ref) : '',
    error: artifactError(selectedRefs.publish_package_ref),
    emptyTitle: '这条任务没有保存本地发布包',
    emptyText: '发布包只代表本地可复制内容，不会自动发布到平台。',
  })
  const hits = selectedHistoryKnowledgeHits.value.length ? selectedHistoryKnowledgeHits.value : researchBundleKnowledgeHits()
  sections.push({
    id: 'knowledge',
    group: 'knowledge',
    type: 'knowledge',
    kicker: '知识库引用',
    meta: hits.length ? `${hits.length} 条资料引用` : '暂无知识库引用',
    hits,
    copyText: hits.length ? formatKnowledgeHitsText(hits) : '',
    error: artifactError(selectedRefs.research_bundle_ref),
    emptyTitle: '这条记录没有保存知识库引用',
    emptyText: raw.research_bundle_ref ? 'research bundle 已读取，但没有发现知识库命中。' : '旧任务可能没有启用资料库或没有命中资料。',
  })
  return sections
}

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
  if (providerStatusError.value) return '不影响主要创作流程，如需排查请联系管理员查看技术详情。'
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
  if (activeOutputKind.value === 'json') return '技术结构已隐藏 · 管理员可查看详情'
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

watch(
  () => `${selectedHistoryCard.value?.threadId || ''}:${JSON.stringify(selectedHistoryRefs.value)}`,
  () => {
    historyActiveContentTab.value = 'all'
    historyCopyStatus.value = ''
    loadSelectedHistoryArtifacts()
  },
  { immediate: true }
)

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

function showKnowledgePanel() {
  leftPanelMode.value = 'knowledge'
  knowledgeViewMode.value = 'simple'
  if (!knowledgeDocuments.value.length) {
    loadKnowledgeDocuments()
  }
  loadKnowledgeSummary()
}


async function showAgentSettingsPanel() {
  leftPanelMode.value = 'agentSettings'
  if (!agentPresetList.value.length) {
    loadAgentPresets()
  }
  if (!agentSettingsConfig.value) {
    await loadAgentSettings()
  }
}

function normalizeTextList(value) {
  if (Array.isArray(value)) return value.map(item => String(item || '').trim()).filter(Boolean)
  return String(value || '')
    .split(/[\n,，;；]+/)
    .map(item => item.trim())
    .filter(Boolean)
}

function agentPresetShortLabel(preset) {
  const presetId = preset?.preset_id || ''
  if (agentPresetShortLabels[presetId]) return agentPresetShortLabels[presetId]
  const industry = String(preset?.industry || '').trim()
  return industry.split('/').slice(0, 2).map(item => item.trim()).filter(Boolean).join(' / ') || '自定义'
}

function fillAgentSettingsForm(config) {
  const policy = config?.knowledge_policy || {}
  const visualRules = config?.visual_rules || {}
  agentSettingsForm.preset_id = config?.preset_id || ''
  agentSettingsForm.preset_name = config?.preset_name || ''
  agentSettingsForm.name = config?.name || '内容运营 Agent'
  agentSettingsForm.agent_type = config?.agent_type || 'content_ops'
  agentSettingsForm.industry = config?.industry || '自定义'
  agentSettingsForm.role_prompt = config?.role_prompt || '你是一个专业内容运营助手，会基于企业资料生成符合业务场景的内容。'
  agentSettingsForm.text_prompt = String(config?.text_prompt || '')
  agentSettingsForm.cover_prompt = String(config?.cover_prompt || '')
  agentSettingsForm.style_tagsText = normalizeTextList(config?.style_tags).join(', ')
  agentSettingsForm.output_rulesText = normalizeTextList(config?.output_rules).join('\n')
  agentSettingsForm.forbidden_wordsText = normalizeTextList(config?.forbidden_words).join('\n')
  agentSettingsForm.output_format = config?.output_format || '标题 + 正文 + 标签'
  agentSettingsForm.knowledge_policy.mode = policy.mode || 'manual_select'
  agentSettingsForm.knowledge_policy.min_hits = Number(policy.min_hits ?? 1)
  agentSettingsForm.preferred_categoriesText = normalizeTextList(policy.preferred_categories).join(', ')
  agentSettingsForm.visual_style_tagsText = normalizeTextList(visualRules.style_tags).join(', ')
  agentSettingsForm.visual_elementsText = normalizeTextList(visualRules.elements).join(', ')
  agentSettingsForm.cover_text_rulesText = normalizeTextList(visualRules.cover_text_rules).join('\n')
  agentSettingsForm.visual_negative_rulesText = normalizeTextList(visualRules.negative_rules).join('\n')
  agentSettingsForm.visual_prompt_extra = String(visualRules.prompt_extra || '')
}

function buildAgentSettingsPayload() {
  return {
    preset_id: agentSettingsForm.preset_id,
    preset_name: agentSettingsForm.preset_name,
    name: agentSettingsForm.name,
    agent_type: agentSettingsForm.agent_type,
    industry: agentSettingsForm.industry,
    role_prompt: agentSettingsForm.role_prompt,
    text_prompt: String(agentSettingsForm.text_prompt || '').trim(),
    cover_prompt: String(agentSettingsForm.cover_prompt || '').trim(),
    style_tags: normalizeTextList(agentSettingsForm.style_tagsText),
    output_rules: normalizeTextList(agentSettingsForm.output_rulesText),
    forbidden_words: normalizeTextList(agentSettingsForm.forbidden_wordsText),
    output_format: agentSettingsForm.output_format,
    knowledge_policy: {
      mode: agentSettingsForm.knowledge_policy.mode,
      min_hits: Number(agentSettingsForm.knowledge_policy.min_hits || 0),
      preferred_categories: normalizeTextList(agentSettingsForm.preferred_categoriesText),
    },
    visual_rules: {
      style_tags: normalizeTextList(agentSettingsForm.visual_style_tagsText),
      elements: normalizeTextList(agentSettingsForm.visual_elementsText),
      cover_text_rules: normalizeTextList(agentSettingsForm.cover_text_rulesText),
      negative_rules: normalizeTextList(agentSettingsForm.visual_negative_rulesText),
      prompt_extra: String(agentSettingsForm.visual_prompt_extra || '').trim(),
    },
  }
}

async function loadAgentPresets() {
  agentPresetLoading.value = true
  agentSettingsError.value = ''
  try {
    agentPresetList.value = await listAgentConfigPresets()
  } catch (err) {
    agentSettingsError.value = '读取角色方案失败：' + (err?.response?.data?.detail || err.message)
    agentPresetList.value = []
  } finally {
    agentPresetLoading.value = false
  }
}

function setAgentSettingsStatus(message) {
  agentSettingsStatus.value = message
  if (agentSettingsStatusTimer) clearTimeout(agentSettingsStatusTimer)
  agentSettingsStatusTimer = setTimeout(() => {
    agentSettingsStatus.value = ''
    agentSettingsStatusTimer = null
  }, 4000)
}

async function loadAgentSettings() {
  agentSettingsLoading.value = true
  agentSettingsError.value = ''
  try {
    const config = await getAgentConfig(agentSettingsAgentId.value, knowledgeWorkspaceId.value || undefined)
    agentSettingsConfig.value = config
    fillAgentSettingsForm(config)
  } catch (err) {
    agentSettingsError.value = '读取 Agent 设置失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    agentSettingsLoading.value = false
  }
}

async function applyAgentPreset(preset) {
  if (!preset?.preset_id || agentPresetApplying.value) return
  const confirmed = window.confirm('切换角色方案会替换当前表单内容，但不会删除资料库和历史记录。是否继续？')
  if (!confirmed) return
  agentPresetApplying.value = preset.preset_id
  agentSettingsError.value = ''
  agentSettingsStatus.value = ''
  try {
    const config = await applyAgentConfigPreset(agentSettingsAgentId.value, preset.preset_id, knowledgeWorkspaceId.value || undefined)
    agentSettingsConfig.value = config
    fillAgentSettingsForm(config)
    setAgentSettingsStatus(`✓ 已切换为：${config.preset_name || preset.preset_name || preset.name}`)
  } catch (err) {
    agentSettingsError.value = '切换角色方案失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    agentPresetApplying.value = ''
  }
}

async function saveAgentSettings() {
  if (agentSettingsSaving.value) return
  agentSettingsSaving.value = true
  agentSettingsError.value = ''
  agentSettingsStatus.value = ''
  try {
    const config = await saveAgentConfig(agentSettingsAgentId.value, buildAgentSettingsPayload(), knowledgeWorkspaceId.value || undefined)
    agentSettingsConfig.value = config
    fillAgentSettingsForm(config)
    setAgentSettingsStatus(`✓ 已保存 Agent 设置（版本 ${config.version || 1}）`)
  } catch (err) {
    agentSettingsError.value = '保存 Agent 设置失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    agentSettingsSaving.value = false
  }
}

async function resetAgentSettings() {
  if (agentSettingsResetting.value) return
  const confirmed = window.confirm('恢复默认只会重置当前 workspace 的 Agent 设置，不会删除资料库或历史任务。是否继续？')
  if (!confirmed) return
  agentSettingsResetting.value = true
  agentSettingsError.value = ''
  agentSettingsStatus.value = ''
  try {
    const config = await resetAgentConfig(agentSettingsAgentId.value, knowledgeWorkspaceId.value || undefined)
    agentSettingsConfig.value = config
    fillAgentSettingsForm(config)
    setAgentSettingsStatus('✓ 已恢复默认 Agent 设置')
  } catch (err) {
    agentSettingsError.value = '恢复默认失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    agentSettingsResetting.value = false
  }
}

function appendAgentStyleTag(tag) {
  const current = normalizeTextList(agentSettingsForm.style_tagsText)
  if (!current.includes(tag)) current.push(tag)
  agentSettingsForm.style_tagsText = current.join(', ')
}

async function loadKnowledgeDocuments() {
  knowledgeLoadingDocs.value = true
  knowledgeError.value = ''
  try {
    knowledgeDocuments.value = await listKnowledgeDocuments(knowledgeWorkspaceId.value || undefined)
  } catch (err) {
    knowledgeError.value = '加载文档列表失败：' + (err?.response?.data?.detail || err.message)
    knowledgeDocuments.value = []
  } finally {
    knowledgeLoadingDocs.value = false
  }
}

async function importKnowledgeDoc() {
  if (!knowledgeNewTitle.value || !knowledgeNewContent.value.trim()) return
  if (knowledgeImporting.value) return
  knowledgeImporting.value = true
  isKnowledgeBusy.value = true
  knowledgeImportStatus.value = ''
  knowledgeImportSuccess.value = false
  knowledgeError.value = ''
  try {
    await createKnowledgeDocument({
      title: knowledgeNewTitle.value,
      content: knowledgeNewContent.value,
      source_type: 'manual'
    }, knowledgeWorkspaceId.value || undefined)
    const successTitle = knowledgeNewTitle.value
    knowledgeImportStatus.value = '✓ 导入成功：' + successTitle
    knowledgeImportSuccess.value = true
    knowledgeNewTitle.value = ''
    knowledgeNewContent.value = ''
    await loadKnowledgeDocuments()
    loadKnowledgeSummary()
    if (_knowledgeSuccessTimer) clearTimeout(_knowledgeSuccessTimer)
    _knowledgeSuccessTimer = setTimeout(() => {
      knowledgeImportStatus.value = ''
      knowledgeImportSuccess.value = false
    }, 5000)
  } catch (err) {
    knowledgeError.value = '导入失败：' + (err?.response?.data?.detail || err.message)
    knowledgeImportStatus.value = ''
    knowledgeImportSuccess.value = false
  } finally {
    knowledgeImporting.value = false
    isKnowledgeBusy.value = false
  }
}

// 任务包 11：文件上传导入知识库
function triggerKnowledgeFilePick() {
  if (knowledgeUploading.value) return
  knowledgeFileInput.value?.click()
}

async function onKnowledgeFileSelected(event) {
  const file = event.target.files?.[0]
  // 重置 input value 以便重复选择同一文件
  event.target.value = ''
  if (!file) return
  await uploadKnowledgeDoc(file)
}

async function uploadKnowledgeDoc(file) {
  if (knowledgeUploading.value) return
  knowledgeUploading.value = true
  isKnowledgeBusy.value = true
  knowledgeUploadStatus.value = ''
  knowledgeUploadSuccess.value = false
  knowledgeUploadError.value = ''
  knowledgeError.value = ''
  try {
    const result = await uploadKnowledgeFile(file, { workspaceId: knowledgeWorkspaceId.value || undefined })
    const warnText = result.warnings && result.warnings.length ? '（' + result.warnings.join('；') + '）' : ''
    knowledgeUploadStatus.value = '✓ 上传成功：' + result.title + warnText
    knowledgeUploadSuccess.value = true
    await loadKnowledgeDocuments()
    loadKnowledgeSummary()
    if (_knowledgeSuccessTimer) clearTimeout(_knowledgeSuccessTimer)
    _knowledgeSuccessTimer = setTimeout(() => {
      knowledgeUploadStatus.value = ''
      knowledgeUploadSuccess.value = false
    }, 5000)
  } catch (err) {
    const detail = err?.response?.data?.detail || err.message
    knowledgeUploadError.value = '上传失败：' + detail
    knowledgeUploadStatus.value = ''
    knowledgeUploadSuccess.value = false
  } finally {
    knowledgeUploading.value = false
    isKnowledgeBusy.value = false
  }
}

function triggerKnowledgeMediaPick() {
  if (knowledgeMediaUploading.value) return
  knowledgeMediaInput.value?.click()
}

async function onKnowledgeMediaSelected(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  await uploadKnowledgeMediaDoc(file)
}

async function uploadKnowledgeMediaDoc(file) {
  if (knowledgeMediaUploading.value) return
  knowledgeMediaUploading.value = true
  isKnowledgeBusy.value = true
  knowledgeMediaStatus.value = ''
  knowledgeMediaSuccess.value = false
  knowledgeMediaError.value = ''
  knowledgeError.value = ''
  try {
    const result = await uploadKnowledgeMedia(file, { workspaceId: knowledgeWorkspaceId.value || undefined })
    const statusLabel = transcriptionStatusLabel(result.transcription_status)
    knowledgeMediaStatus.value = `✓ ${result.title}：${statusLabel}。${result.message || ''}`.trim()
    knowledgeMediaSuccess.value = result.transcription_status === 'completed'
    await loadKnowledgeDocuments()
    loadKnowledgeSummary()
    if (_knowledgeSuccessTimer) clearTimeout(_knowledgeSuccessTimer)
    _knowledgeSuccessTimer = setTimeout(() => {
      knowledgeMediaStatus.value = ''
      knowledgeMediaSuccess.value = false
    }, 8000)
  } catch (err) {
    const detail = err?.response?.data?.detail || err.message
    knowledgeMediaError.value = '音视频上传失败：' + detail
    knowledgeMediaStatus.value = ''
    knowledgeMediaSuccess.value = false
  } finally {
    knowledgeMediaUploading.value = false
    isKnowledgeBusy.value = false
  }
}

async function searchKnowledge() {
  if (!knowledgeQuery.value) return
  if (knowledgeSearching.value) return
  knowledgeSearching.value = true
  isKnowledgeBusy.value = true
  knowledgeError.value = ''
  try {
    knowledgeRetrieveResult.value = await retrieveKnowledge(knowledgeQuery.value, 20, knowledgeWorkspaceId.value || undefined)
    knowledgeHasSearched.value = true
  } catch (err) {
    knowledgeError.value = '检索失败：' + (err?.response?.data?.detail || err.message)
    knowledgeRetrieveResult.value = null
    knowledgeHasSearched.value = true
  } finally {
    knowledgeSearching.value = false
    isKnowledgeBusy.value = false
  }
}

// ========== 知识库管理：详情 / 编辑 / 删除 / 重分类 ==========

function _parseTagsText(text) {
  // 支持中英文逗号、空格、分号分隔
  return String(text || '')
    .split(/[\s,，;；]+/)
    .map(t => t.trim())
    .filter(Boolean)
}

async function openKnowledgeDetail(doc) {
  knowledgeDetailLoading.value = true
  knowledgeEditing.value = false
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
  try {
    knowledgeDetail.value = await getKnowledgeDocumentDetail(doc.document_id, knowledgeWorkspaceId.value || undefined)
  } catch (err) {
    knowledgeManageError.value = '加载详情失败：' + (err?.response?.data?.detail || err.message)
    knowledgeDetail.value = null
  } finally {
    knowledgeDetailLoading.value = false
  }
}

async function openKnowledgeEdit(doc) {
  await openKnowledgeDetail(doc)
  startKnowledgeEdit()
}

function closeKnowledgeDetail() {
  knowledgeDetail.value = null
  knowledgeEditing.value = false
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
}

function startKnowledgeEdit() {
  if (!knowledgeDetail.value) return
  knowledgeEditForm.title = knowledgeDetail.value.title || ''
  knowledgeEditForm.category = knowledgeDetail.value.category || ''
  knowledgeEditForm.tagsText = (knowledgeDetail.value.tags || []).join(', ')
  knowledgeEditing.value = true
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
}

function cancelKnowledgeEdit() {
  knowledgeEditing.value = false
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
}

async function saveKnowledgeEdit() {
  if (!knowledgeDetail.value) return
  if (knowledgeSaving.value) return
  const title = knowledgeEditForm.title.trim()
  if (!title) {
    knowledgeManageError.value = '标题不能为空'
    return
  }
  knowledgeSaving.value = true
  isKnowledgeBusy.value = true
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
  try {
    const payload = {
      title,
      category: knowledgeEditForm.category.trim(),
      tags: _parseTagsText(knowledgeEditForm.tagsText)
    }
    await updateKnowledgeDocument(knowledgeDetail.value.document_id, payload, knowledgeWorkspaceId.value || undefined)
    knowledgeManageStatus.value = '✓ 保存成功'
    knowledgeEditing.value = false
    // 刷新详情 + 列表
    knowledgeDetail.value = await getKnowledgeDocumentDetail(knowledgeDetail.value.document_id, knowledgeWorkspaceId.value || undefined)
    await loadKnowledgeDocuments()
    loadKnowledgeSummary()
    if (_knowledgeSuccessTimer) clearTimeout(_knowledgeSuccessTimer)
    _knowledgeSuccessTimer = setTimeout(() => { knowledgeManageStatus.value = '' }, 4000)
  } catch (err) {
    knowledgeManageError.value = '保存失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    knowledgeSaving.value = false
    isKnowledgeBusy.value = false
  }
}

async function deleteKnowledgeDoc(doc) {
  if (knowledgeDeleting.value) return
  const ok = window.confirm(`确认删除文档「${doc.title}」？\n删除后无法恢复，该文档的切片也会一并删除。`)
  if (!ok) return
  knowledgeDeleting.value = true
  isKnowledgeBusy.value = true
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
  try {
    await deleteKnowledgeDocument(doc.document_id, knowledgeWorkspaceId.value || undefined)
    knowledgeManageStatus.value = '✓ 已删除：' + doc.title
    // 若当前详情是被删除文档，关闭详情
    if (knowledgeDetail.value && knowledgeDetail.value.document_id === doc.document_id) {
      knowledgeDetail.value = null
      knowledgeEditing.value = false
    }
    await loadKnowledgeDocuments()
    loadKnowledgeSummary()
    if (_knowledgeSuccessTimer) clearTimeout(_knowledgeSuccessTimer)
    _knowledgeSuccessTimer = setTimeout(() => { knowledgeManageStatus.value = '' }, 4000)
  } catch (err) {
    knowledgeManageError.value = '删除失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    knowledgeDeleting.value = false
    isKnowledgeBusy.value = false
  }
}

async function reclassifyKnowledgeDoc(doc) {
  if (knowledgeReclassifying.value) return
  const ok = window.confirm(`确认对文档「${doc.title}」重新自动分类？\n这会覆盖当前的手动分类和标签。`)
  if (!ok) return
  knowledgeReclassifying.value = true
  isKnowledgeBusy.value = true
  knowledgeManageError.value = ''
  knowledgeManageStatus.value = ''
  try {
    const res = await reclassifyKnowledgeDocument(doc.document_id, knowledgeWorkspaceId.value || undefined)
    knowledgeManageStatus.value = `✓ 重新分类完成：${res.category} / ${(res.tags || []).join('、') || '无标签'}`
    // 刷新详情 + 列表
    if (knowledgeDetail.value && knowledgeDetail.value.document_id === doc.document_id) {
      knowledgeDetail.value = await getKnowledgeDocumentDetail(doc.document_id, knowledgeWorkspaceId.value || undefined)
    }
    await loadKnowledgeDocuments()
    loadKnowledgeSummary()
    if (_knowledgeSuccessTimer) clearTimeout(_knowledgeSuccessTimer)
    _knowledgeSuccessTimer = setTimeout(() => { knowledgeManageStatus.value = '' }, 5000)
  } catch (err) {
    knowledgeManageError.value = '重新分类失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    knowledgeReclassifying.value = false
    isKnowledgeBusy.value = false
  }
}

const knowledgeGenConfirmLabel = computed(() => {
  if (knowledgeRetrieveResult.value && knowledgeRetrieveResult.value.results.length) {
    return '已命中 ' + knowledgeRetrieveResult.value.total + ' 条'
  }
  return '暂无命中'
})

const knowledgeGenConfirmClass = computed(() => {
  if (knowledgeRetrieveResult.value && knowledgeRetrieveResult.value.results.length) {
    return 'confirmed'
  }
  return 'pending'
})

const knowledgeActiveTabInfo = computed(() => knowledgeTabs.find(tab => tab.id === knowledgeActiveTab.value) || knowledgeTabs[0])
const knowledgeLayerCards = computed(() => {
  const fallback = [
    { order: 1, name: '原始资料层', current_status: 'implemented', description: '保存用户上传或粘贴的业务资料，自动分类、打标签并生成切片。' },
    { order: 2, name: '结构化知识层', current_status: 'implemented', description: '把资料整理成商品信息、卖点、客服 FAQ、平台规则等业务对象。' },
    { order: 3, name: 'AI 检索层', current_status: 'implemented', description: '用本地检索和打分把知识命中结果提供给 Agent。' },
    { order: 4, name: '员工使用记录层', current_status: 'implemented', description: '记录员工如何检索、引用、反馈知识资料。' },
    { order: 5, name: 'Agent 优化层', current_status: 'implemented', description: '基于使用记录生成优化建议，由管理员确认后应用并支持回滚。' },
  ]
  return (knowledgeLayers.value && knowledgeLayers.value.length ? knowledgeLayers.value : fallback).map((layer, index) => ({
    order: layer.order || index + 1,
    name: layer.name || layer.title || `第 ${index + 1} 层`,
    description: layer.description || layer.user_visible_summary || layer.summary || '',
    status: layer.current_status || layer.status || 'implemented',
  }))
})
const structuredTypeOptions = [
  { value: '', label: '全部类型' },
  { value: '商品信息', label: '商品信息' },
  { value: '卖点', label: '卖点' },
  { value: '客服 FAQ', label: '客服 FAQ' },
  { value: '平台规则', label: '平台规则' },
  { value: '品牌调性', label: '品牌调性' },
  { value: '爆款案例', label: '爆款案例' },
  { value: '设计规范', label: '设计规范' },
  { value: '产品', label: '产品' },
  { value: '客户', label: '客户' },
  { value: '竞品', label: '竞品' },
  { value: '行业', label: '行业' },
  { value: '其他', label: '其他' },
]
const visibleStructuredEntities = computed(() => {
  const filter = structuredEntityTypeFilter.value
  if (!filter) return structuredEntities.value
  return structuredEntities.value.filter(item => knowledgeEntityType(item) === filter)
})
const knowledgeWorkspaceLabel = computed(() => knowledgeWorkspaceId.value || 'default')
const recentKnowledgeDocuments = computed(() => {
  return [...knowledgeDocuments.value]
    .sort((a, b) => String(b.updated_at || b.created_at || '').localeCompare(String(a.updated_at || a.created_at || '')))
    .slice(0, 6)
})
const knowledgeStatusCards = computed(() => [
  { label: '原始资料', value: `${knowledgeDocuments.value.length} 篇`, ready: true },
  { label: '结构化知识', value: `${structuredEntities.value.length} 条`, ready: true },
  { label: 'AI 检索', value: knowledgeRetrieveResult.value ? `${knowledgeRetrieveResult.value.total} 命中` : '可检索', ready: true },
  { label: '使用记录', value: usageStats.value ? `${usageStats.value.total_records || 0} 条` : `${usageRecords.value.length} 条`, ready: true },
  { label: 'Agent 优化', value: `${optimizationSuggestions.value.length} 条建议`, ready: true },
])
const customerKnowledgeStatusCards = computed(() => [
  {
    label: '资料总数',
    value: `${knowledgeDocuments.value.length}`,
    note: '已入库资料',
  },
  {
    label: '已整理',
    value: `${knowledgeDocuments.value.filter(doc => documentReadyClass(doc) === 'ok').length}`,
    note: 'AI 可直接引用',
  },
  {
    label: '待完善',
    value: `${knowledgeDocuments.value.filter(doc => documentReadyClass(doc) === 'warning').length}`,
    note: '建议补充信息',
  },
  {
    label: 'AI 可用',
    value: knowledgeDocuments.value.length ? '已建立' : '等待资料',
    note: `${structuredEntities.value.length || 0} 条业务知识`,
  },
])

function switchKnowledgeTab(tabId) {
  knowledgeActiveTab.value = tabId
  if (tabId === 'raw') {
    if (!knowledgeDocuments.value.length) loadKnowledgeDocuments()
  } else if (tabId === 'structured') {
    loadStructuredKnowledge()
  } else if (tabId === 'usage') {
    loadUsageLayer()
  } else if (tabId === 'optimization') {
    loadOptimizationLayer()
  } else if (tabId === 'settings') {
    loadKnowledgeLayersInfo()
  }
}

async function openKnowledgeAdvanced() {
  knowledgeViewMode.value = 'advanced'
  if (!knowledgeActiveTab.value) knowledgeActiveTab.value = 'raw'
  await switchKnowledgeTab(knowledgeActiveTab.value || 'raw')
}

function returnKnowledgeCustomerView() {
  knowledgeViewMode.value = 'simple'
}

function focusKnowledgeUpload() {
  knowledgeViewMode.value = 'simple'
  requestAnimationFrame(() => {
    const uploadCard = document.getElementById('knowledge-upload-card')
    uploadCard?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  })
}

async function loadKnowledgeSummary() {
  await Promise.allSettled([
    loadStructuredKnowledge(),
    loadUsageLayer(),
    loadOptimizationLayer(),
  ])
}

async function loadKnowledgeLayersInfo() {
  knowledgeLayersLoading.value = true
  knowledgeLayersError.value = ''
  try {
    const data = await fetchKnowledgeLayers()
    knowledgeLayers.value = data.layers || []
  } catch (err) {
    knowledgeLayersError.value = '加载五层状态失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    knowledgeLayersLoading.value = false
  }
}

async function loadStructuredKnowledge() {
  structuredEntitiesLoading.value = true
  structuredEntitiesError.value = ''
  try {
    structuredEntities.value = await fetchEntities(knowledgeWorkspaceId.value || undefined, undefined)
  } catch (err) {
    structuredEntitiesError.value = '加载结构化知识失败：' + (err?.response?.data?.detail || err.message)
    structuredEntities.value = []
  } finally {
    structuredEntitiesLoading.value = false
  }
}

async function loadUsageLayer() {
  usageLoading.value = true
  usageError.value = ''
  try {
    const [records, stats] = await Promise.all([
      fetchUsageRecords(knowledgeWorkspaceId.value || undefined, { limit: 20 }),
      fetchUsageStats(knowledgeWorkspaceId.value || undefined),
    ])
    usageRecords.value = records || []
    usageStats.value = stats || null
  } catch (err) {
    usageError.value = '加载使用记录失败：' + (err?.response?.data?.detail || err.message)
    usageRecords.value = []
    usageStats.value = null
  } finally {
    usageLoading.value = false
  }
}

async function loadOptimizationLayer() {
  optimizationLoading.value = true
  optimizationError.value = ''
  try {
    const [suggestions, stats, overrides, changes] = await Promise.all([
      fetchOptimizationSuggestions(knowledgeWorkspaceId.value || undefined, { limit: 20 }),
      fetchOptimizationStats(knowledgeWorkspaceId.value || undefined),
      fetchActiveOverrides(knowledgeWorkspaceId.value || undefined),
      fetchAppliedChanges(knowledgeWorkspaceId.value || undefined, 10),
    ])
    optimizationSuggestions.value = suggestions || []
    optimizationStats.value = stats || null
    activeOverrides.value = overrides || []
    appliedChanges.value = changes || []
  } catch (err) {
    optimizationError.value = '加载 Agent 优化层失败：' + (err?.response?.data?.detail || err.message)
    optimizationSuggestions.value = []
    optimizationStats.value = null
    activeOverrides.value = []
    appliedChanges.value = []
  } finally {
    optimizationLoading.value = false
  }
}

async function generateKnowledgeOptimizationSuggestions() {
  if (optimizationLoading.value) return
  optimizationLoading.value = true
  optimizationError.value = ''
  optimizationStatus.value = ''
  try {
    const result = await generateOptimizationSuggestions(knowledgeWorkspaceId.value || undefined)
    optimizationStatus.value = `已生成 ${result.count || 0} 条建议`
    await loadOptimizationLayer()
  } catch (err) {
    optimizationError.value = '生成优化建议失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    optimizationLoading.value = false
  }
}

async function reviewKnowledgeOptimization(suggestion, decision) {
  if (!suggestion?.suggestion_id || optimizationActingId.value) return
  optimizationActingId.value = suggestion.suggestion_id
  optimizationError.value = ''
  optimizationStatus.value = ''
  try {
    await reviewOptimizationSuggestion(
      suggestion.suggestion_id,
      { decision, admin_note: decision === 'approved' ? '前端训练台确认采纳' : '前端训练台确认忽略' },
      knowledgeWorkspaceId.value || undefined
    )
    optimizationStatus.value = decision === 'approved' ? '建议已采纳，等待应用' : '建议已忽略'
    await loadOptimizationLayer()
  } catch (err) {
    optimizationError.value = '审核建议失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    optimizationActingId.value = ''
  }
}

async function applyKnowledgeOptimization(suggestion) {
  if (!suggestion?.suggestion_id || optimizationActingId.value) return
  const ok = window.confirm('应用建议会写入本地 active_overrides，但不会调用真实模型，也不会自动发布。是否继续？')
  if (!ok) return
  optimizationActingId.value = suggestion.suggestion_id
  optimizationError.value = ''
  optimizationStatus.value = ''
  try {
    await applyOptimizationSuggestion(
      suggestion.suggestion_id,
      { source: 'guga-os-preview', title: suggestion.title || '', applied_by: 'local_admin' },
      knowledgeWorkspaceId.value || undefined
    )
    optimizationStatus.value = '建议已应用到本地 active_overrides'
    await loadOptimizationLayer()
  } catch (err) {
    optimizationError.value = '应用建议失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    optimizationActingId.value = ''
  }
}

async function revertKnowledgeOptimization(suggestion) {
  if (!suggestion?.suggestion_id || optimizationActingId.value) return
  const ok = window.confirm('回滚会停用对应 override，并保留本地变更日志。是否继续？')
  if (!ok) return
  optimizationActingId.value = suggestion.suggestion_id
  optimizationError.value = ''
  optimizationStatus.value = ''
  try {
    await revertOptimizationSuggestion(
      suggestion.suggestion_id,
      '管理员在前端训练台回滚',
      knowledgeWorkspaceId.value || undefined
    )
    optimizationStatus.value = '已回滚对应 active_override'
    await loadOptimizationLayer()
  } catch (err) {
    optimizationError.value = '回滚建议失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    optimizationActingId.value = ''
  }
}

async function exportKnowledgeData() {
  if (knowledgeExportLoading.value) return
  knowledgeExportLoading.value = true
  knowledgeExportError.value = ''
  knowledgeExportStatus.value = ''
  try {
    const data = await exportKnowledgeWorkspace(knowledgeWorkspaceId.value || undefined)
    const docCount = (data.documents || []).length
    const chunkCount = (data.chunks || []).length
    knowledgeExportStatus.value = `已读取导出数据：${docCount} 篇文档 / ${chunkCount} 个切片`
  } catch (err) {
    knowledgeExportError.value = '导出失败：' + (err?.response?.data?.detail || err.message)
  } finally {
    knowledgeExportLoading.value = false
  }
}

function knowledgeEntityType(entity) {
  return entity?.type || entity?.entity_type || '其他'
}

function knowledgeEntitySummary(entity) {
  const attrs = entity?.attributes || {}
  return attrs.summary || attrs.description || attrs.content || attrs.text || attrs.value || '暂无摘要。'
}

function knowledgeEntityTags(entity) {
  const attrs = entity?.attributes || {}
  if (Array.isArray(attrs.tags)) return attrs.tags
  if (typeof attrs.tags === 'string') return _parseTagsText(attrs.tags)
  return []
}

function knowledgeEntitySource(entity) {
  const ids = entity?.source_document_ids || []
  if (!ids.length) return '未关联来源文档'
  return ids.slice(0, 2).join('、') + (ids.length > 2 ? ` 等 ${ids.length} 个` : '')
}

function documentReadyLabel(doc) {
  if (doc?.is_hidden || doc?.status === 'hidden') return '已隐藏'
  if (doc?.quality_status === 'warning') return '待完善'
  return '已整理'
}

function documentReadyClass(doc) {
  if (doc?.is_hidden || doc?.status === 'hidden') return 'hidden'
  if (doc?.quality_status === 'warning') return 'warning'
  return 'ok'
}

function visibleDocTags(doc) {
  return Array.isArray(doc?.tags) ? doc.tags.slice(0, 5) : []
}

function hiddenDocTagCount(doc) {
  return Math.max((Array.isArray(doc?.tags) ? doc.tags.length : 0) - 5, 0)
}

function documentMetaLine(doc) {
  const parts = [documentSourceLabel(doc)]
  if (doc?.transcription_status) parts.push(transcriptionStatusLabel(doc.transcription_status))
  if (Number.isFinite(Number(doc?.char_count)) && Number(doc.char_count) > 0) parts.push(`${doc.char_count} 字`)
  if (Number.isFinite(Number(doc?.chunk_count)) && Number(doc.chunk_count) > 0) parts.push(`${doc.chunk_count} 个切片`)
  return parts.filter(Boolean).join(' · ')
}

function documentSourceLabel(doc) {
  if (doc?.source_type === 'audio') return doc.original_file_name ? `音频资料：${doc.original_file_name}` : '音频资料'
  if (doc?.source_type === 'video') return doc.original_file_name ? `视频资料：${doc.original_file_name}` : '视频资料'
  if (doc?.source_filename) return doc.source_filename
  if (doc?.source_type === 'file_upload') return '文件上传'
  if (doc?.source_type === 'manual') return '手动导入'
  return doc?.source_type || '资料'
}

function transcriptionStatusLabel(status) {
  const map = {
    pending: '等待转写',
    completed: '转写完成',
    failed: '转写失败',
    not_configured: '未配置本地转写工具'
  }
  return map[status] || status || ''
}

function formatUsageKnowledgeCount(record) {
  if (Array.isArray(record?.knowledge_hits)) return record.knowledge_hits.length
  if (Array.isArray(record?.knowledge_chunks)) return record.knowledge_chunks.length
  return record?.knowledge_chunk ? 1 : 0
}

function actionDisplayLabel(action) {
  const value = String(action || '')
  const map = {
    generate_content: '生成内容',
    retrieve_knowledge: '检索资料',
    cite_knowledge: '引用知识点',
    feedback: '反馈评分',
    other: '其他',
  }
  return map[value] || value || '未记录'
}

function suggestionDisplayType(type) {
  const map = {
    prompt_adjust: 'Prompt 调整',
    retrieval_tweak: '检索策略调整',
    content_gap: '知识缺口补充',
    employee_coaching: '员工使用辅导',
  }
  return map[type] || type || '优化建议'
}

function suggestionStatusLabel(status) {
  const map = {
    pending: '待审核',
    approved: '已采纳',
    rejected: '已忽略',
    applied: '已应用',
  }
  return map[status] || status || '未知'
}

function priorityDisplayLabel(priority) {
  const map = { high: '高优先级', medium: '中优先级', low: '低优先级' }
  return map[priority] || priority || '规则生成'
}

function evidenceSummary(evidence) {
  if (!evidence) return '暂无证据摘要'
  if (typeof evidence === 'string') return evidence
  if (evidence.summary) return evidence.summary
  if (evidence.reason) return evidence.reason
  if (evidence.evidence_summary) return evidence.evidence_summary
  const keys = Object.keys(evidence)
  return keys.length ? keys.slice(0, 4).map(key => `${key}: ${JSON.stringify(evidence[key])}`).join('；') : '暂无证据摘要'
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

async function copySelectedHistoryContent() {
  const text = selectedHistoryCopyText.value
  if (!text) {
    historyCopyStatus.value = '这条记录没有可复制内容。'
    return
  }
  try {
    await copyText(text)
    historyCopyStatus.value = '已复制全部内容。'
  } catch (error) {
    historyCopyStatus.value = '复制失败，请手动选中右侧内容复制。'
  }
}

async function copyHistoryContentBlock(section) {
  if (!section?.copyText) {
    historyCopyStatus.value = '这部分没有可复制内容。'
    return
  }
  try {
    await copyText(section.copyText)
    historyCopyStatus.value = `已复制${section.kicker}。`
  } catch (error) {
    historyCopyStatus.value = '复制失败，请手动选中内容复制。'
  }
}

async function loadSelectedHistoryArtifacts() {
  const selectedRefs = selectedHistoryRefs.value
  const refsToLoad = [
    selectedRefs.research_bundle_ref,
    selectedRefs.article_ref,
    selectedRefs.visual_plan_ref,
    selectedRefs.generated_assets_ref,
    selectedRefs.publish_package_ref,
    ...Object.values(selectedRefs.platform_draft_refs || {}),
  ].filter(Boolean)
  if (!refsToLoad.length) {
    historyDetailError.value = ''
    return
  }
  historyDetailLoading.value = true
  historyDetailError.value = ''
  const failures = []
  await Promise.all(refsToLoad.map(async (ref) => {
    if (historyDetailArtifacts[ref]) return
    try {
      historyDetailArtifacts[ref] = { data: await getGugaArtifact(ref), error: '' }
    } catch (error) {
      historyDetailArtifacts[ref] = { data: null, error: '读取失败，但其他内容仍可查看。' }
      failures.push(ref)
    }
  }))
  historyDetailLoading.value = false
  historyDetailError.value = failures.length ? `${failures.length} 个历史文件读取失败，但其他内容仍可查看。` : ''
}

async function continueSelectedHistoryTask() {
  if (!selectedHistoryCard.value?.threadId) {
    showProgressPanel()
    return
  }
  await openThread(selectedHistoryCard.value.threadId)
  showProgressPanel()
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
    const data = await startRealGugaArticle(input, true, { workspaceId: knowledgeWorkspaceId.value || undefined })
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
      workspaceId: knowledgeWorkspaceId.value || undefined,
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
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(value)
      return
    } catch (error) {
      // 继续使用 textarea fallback；本地 http/headless 浏览器可能拒绝 Clipboard API。
    }
  }
  const textarea = document.createElement('textarea')
  textarea.value = value
  textarea.setAttribute('readonly', 'readonly')
  textarea.style.position = 'fixed'
  textarea.style.left = '-9999px'
  document.body.appendChild(textarea)
  textarea.select()
  const ok = document.execCommand('copy')
  document.body.removeChild(textarea)
  if (!ok) throw new Error('copy failed')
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

function formatWriterUpstreamUnavailableMessage(rawText) {
  const text = String(rawText || '').trim()
  if (!text) return ''
  const normalized = text.toLowerCase()
  const isWriterUpstreamIssue = (
    normalized.includes('claude writer upstream')
    || normalized.includes('writer upstream')
    || normalized.includes('provider_mode=error')
    || normalized.includes('http 503')
    || normalized.includes(' 503')
  )
  if (!isWriterUpstreamIssue) return ''
  return [
    '写稿模型上游暂时不可用，本次没有覆盖已有内容，也没有继续生成平台稿和封面。',
    '可以稍后重试，或先查看历史记录中的完整内容包。',
    text ? `技术细节：${text}` : '',
  ].filter(Boolean).join(' ')
}

function formatApiError(error) {
  const detail = error?.response?.data?.detail
  if (detail) {
    if (typeof detail === 'string') {
      return formatWriterUpstreamUnavailableMessage(detail) || detail
    }
    const providerError = detail.writer_metadata?.provider_error
    const upstreamMessage = [
      detail.user_message,
      detail.message,
      detail.error,
      providerError,
      detail.provider_error?.message,
      detail.provider_error?.response_text_preview,
    ].filter(Boolean).join(' ')
    const friendlyUpstreamMessage = formatWriterUpstreamUnavailableMessage(upstreamMessage)
    if (friendlyUpstreamMessage) return friendlyUpstreamMessage
    if (detail.user_message) return detail.user_message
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
        '写稿模型上游暂时不可用，本次没有覆盖已有内容。',
        detail.stopped_before_platforms ? '系统已停止后续平台稿和封面调用，避免继续消耗额度。' : '',
        '可以稍后重试，或先查看历史记录中的完整内容包。',
        providerError ? `技术细节：${providerError}` : '',
      ].filter(Boolean).join(' ')
    }
    if (detail.message) return String(detail.message)
    if (detail.platform_errors?.length) return '部分平台稿没有成功生成真实内容，请稍后重试。'
    return '请求失败，但后端返回了无法直接展示的结构化错误。'
  }
  if (error?.message === 'Network Error' || error?.code === 'ERR_NETWORK') {
    return '无法连接后端。请先启动 FastAPI，推荐端口 8201。'
  }
  return formatWriterUpstreamUnavailableMessage(error?.message) || error?.message || '未知 API 错误'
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

.agent-settings-workspace {
  min-height: calc(100vh - 100px);
  display: grid;
  grid-template-rows: auto auto 1fr;
  gap: 14px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: linear-gradient(135deg, #fbfaf5 0%, #f1eee5 100%);
  box-shadow: var(--shadow);
  padding: 18px;
  overflow: hidden;
}

.workspace-page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fffdf7;
  color: var(--strong);
  padding: 16px 18px;
}

.workspace-kicker,
.agent-settings-form-head span,
.agent-settings-list-head span,
.agent-settings-summary-card span,
.agent-settings-summary-grid span,
.agent-settings-card-head span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
  letter-spacing: 0.06em;
}

.workspace-page-header h2 {
  margin: 4px 0 0;
  color: var(--strong);
  font-size: clamp(20px, 2vw, 24px);
  line-height: 1.22;
}

.workspace-page-header p {
  max-width: 720px;
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.55;
}

.workspace-header-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.agent-settings-status-strip {
  min-width: 0;
}

.agent-settings-status-strip span {
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  color: #f3ead7;
  padding: 7px 10px;
  font-size: 12px;
  font-weight: 800;
}

.agent-settings-alert {
  margin: 0;
}

.agent-settings-layout {
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(190px, 230px) minmax(520px, 1fr) minmax(260px, 320px);
  gap: 14px;
  align-items: stretch;
}

.agent-settings-agent-list,
.agent-settings-form-shell,
.agent-settings-summary-panel {
  min-width: 0;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fffdf6;
  padding: 14px;
  overflow: auto;
}

.agent-settings-agent-list,
.agent-settings-summary-panel {
  display: grid;
  align-content: start;
  gap: 10px;
}

.agent-settings-list-head strong,
.agent-settings-form-head strong,
.agent-settings-summary-card strong,
.agent-settings-summary-grid strong {
  display: block;
  margin-top: 3px;
  color: var(--strong);
  font-size: 16px;
  line-height: 1.35;
}

.agent-settings-agent-item {
  width: 100%;
  display: grid;
  gap: 3px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #fbfaf5;
  color: var(--strong);
  padding: 11px;
  text-align: left;
}

.agent-settings-agent-item.active {
  border-color: rgba(178, 132, 55, 0.5);
  background: #fff8e6;
}

.agent-settings-agent-item:disabled {
  cursor: not-allowed;
  opacity: 0.72;
}

.agent-settings-agent-item strong {
  font-size: 13px;
}

.agent-settings-agent-item small,
.agent-settings-list-note p,
.agent-settings-form-head p,
.agent-settings-summary-card p,
.agent-settings-card-head small {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.agent-settings-list-note {
  border: 1px dashed rgba(42, 40, 34, 0.16);
  border-radius: 10px;
  background: #f8f4ea;
  padding: 11px;
}

.agent-settings-list-note strong {
  color: var(--strong);
  font-size: 13px;
}

.agent-settings-preset-box {
  display: grid;
  gap: 7px;
}

.agent-settings-list-head.compact {
  display: grid;
  gap: 2px;
}

.agent-settings-preset-note,
.agent-settings-reset-note {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.agent-settings-preset-item {
  width: 100%;
  display: grid;
  gap: 5px;
  border: 1px solid rgba(42, 40, 34, 0.14);
  border-radius: 11px;
  background: #fbfaf5;
  padding: 10px 11px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, transform 0.16s ease;
}

.agent-settings-preset-item:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: rgba(178, 132, 55, 0.38);
  background: #fff9ea;
}

.agent-settings-preset-item.active {
  border-color: rgba(178, 132, 55, 0.62);
  background: #fff4d8;
  box-shadow: inset 3px 0 0 rgba(178, 132, 55, 0.72);
}

.agent-settings-preset-item:disabled {
  cursor: wait;
  opacity: 0.76;
}

.agent-settings-preset-item span {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--strong);
}

.agent-settings-preset-item span strong {
  margin: 0;
  color: var(--strong);
  font-size: 13px;
  line-height: 1.25;
}

.agent-settings-preset-item > strong {
  color: #6c5a36;
  font-size: 11px;
  line-height: 1.4;
}

.agent-settings-preset-item small {
  color: #6c5a36;
  font-size: 11px;
  line-height: 1.35;
}

.agent-settings-preset-item em {
  flex: 0 0 auto;
  border-radius: 999px;
  background: rgba(178, 132, 55, 0.14);
  color: #7a5a1f;
  padding: 2px 7px;
  font-size: 10px;
  font-style: normal;
  font-weight: 900;
}

.agent-settings-form-shell {
  display: grid;
  grid-template-rows: auto 1fr;
  gap: 14px;
}

.agent-settings-form-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 12px;
}

.agent-settings-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.agent-settings-card {
  display: grid;
  align-content: start;
  gap: 10px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fbfaf5;
  padding: 13px;
}

.agent-settings-card.wide {
  grid-column: 1 / -1;
}

.agent-settings-grid > .agent-settings-card:not(.prompt-total-card):not(.knowledge-policy-card) {
  display: none;
}

.prompt-total-card {
  border-color: rgba(178, 132, 55, 0.26);
  background: linear-gradient(180deg, #fffdf8 0%, #fbfaf5 100%);
}

.prompt-total-card textarea {
  min-height: 300px;
  font-size: 13px;
  line-height: 1.72;
}

.knowledge-policy-card {
  grid-column: 1 / -1;
}

.agent-visual-rules-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.visual-rules-card textarea {
  min-height: 88px;
}

.agent-settings-card label {
  display: grid;
  gap: 6px;
  color: var(--strong);
  font-size: 12px;
  font-weight: 850;
}

.agent-settings-card input,
.agent-settings-card select,
.agent-settings-card textarea {
  width: 100%;
  border: 1px solid rgba(42, 40, 34, 0.16);
  border-radius: 9px;
  background: #fffef9;
  color: var(--strong);
  font: inherit;
  font-size: 13px;
  padding: 10px 11px;
  outline: none;
}

.agent-settings-card textarea {
  min-height: 118px;
  resize: vertical;
}

.agent-settings-card input:focus,
.agent-settings-card select:focus,
.agent-settings-card textarea:focus {
  border-color: rgba(178, 132, 55, 0.65);
  box-shadow: 0 0 0 3px rgba(178, 132, 55, 0.12);
}

.agent-settings-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.agent-settings-summary-card,
.agent-settings-summary-grid > div {
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fbfaf5;
  padding: 12px;
}

.agent-settings-summary-card.primary {
  border-color: rgba(178, 132, 55, 0.45);
  background: #fff8e6;
}

.agent-settings-summary-card p {
  margin-top: 6px;
  overflow-wrap: anywhere;
}

.agent-settings-summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.agent-settings-summary-actions {
  display: grid;
  gap: 8px;
}

.agent-settings-summary-actions .primary-button,
.agent-settings-summary-actions .ghost-button {
  width: 100%;
  justify-content: center;
}

.agent-settings-boundary {
  margin-top: 0;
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

.history-workspace {
  min-height: calc(100vh - 100px);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 12px;
  margin-top: 10px;
  border: 1px solid var(--strong);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.96);
  padding: 14px;
}

.history-workspace-header {
  margin-bottom: 2px;
}

.history-section-head span,
.history-filter-card span,
.history-detail-card span,
.history-search-label {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.history-mini-summary {
  display: block;
  margin-top: 7px;
  color: #787c72;
  font-size: 12px;
  font-weight: 800;
  line-height: 1.4;
}

.history-header-actions {
  flex-shrink: 0;
}

.history-overview-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.history-overview-card {
  min-height: 82px;
  display: grid;
  align-content: space-between;
  gap: 4px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 12px;
}

.history-overview-card span,
.history-overview-card small {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  line-height: 1.4;
}

.history-overview-card strong {
  color: var(--strong);
  font-size: 24px;
  line-height: 1.15;
  overflow-wrap: anywhere;
}

.history-main-grid {
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(260px, 0.72fr) minmax(430px, 1.35fr) minmax(310px, 0.9fr);
  gap: 12px;
}

.history-browser-layout {
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(320px, 0.36fr) minmax(560px, 1fr);
  gap: 12px;
}

.history-task-sidebar,
.history-content-preview {
  min-width: 0;
  min-height: 0;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffdf8;
}

.history-task-sidebar {
  display: grid;
  grid-template-rows: auto auto auto minmax(0, 1fr);
  gap: 10px;
  padding: 12px;
  overflow: hidden;
}

.history-content-preview {
  display: grid;
  align-content: start;
  gap: 12px;
  padding: 14px;
  overflow: auto;
}

.history-sidebar-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 10px;
}

.history-sidebar-head span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.history-sidebar-head strong {
  display: block;
  margin-top: 2px;
  color: var(--strong);
  font-size: 16px;
}

.history-sidebar-head small {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
}

.history-browser-filters {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.history-browser-list {
  max-height: none;
  min-height: 0;
  overflow: auto;
  padding-right: 2px;
}

.history-sidebar,
.history-list-panel,
.history-detail-panel {
  min-width: 0;
  min-height: 0;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffdf8;
  padding: 12px;
}

.history-sidebar,
.history-list-panel {
  overflow: auto;
}

.history-detail-panel {
  position: sticky;
  top: 12px;
  align-self: start;
  max-height: calc(100vh - 260px);
  overflow: auto;
}

.history-search-label {
  color: var(--muted);
}

.history-search-label span {
  display: block;
  margin-bottom: 6px;
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.history-search-label input {
  margin-top: 6px;
}

.history-filter-card {
  display: grid;
  gap: 8px;
  margin-top: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
}

.history-filter-tabs {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.history-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 10px;
}

.history-section-head strong {
  display: block;
  margin-top: 3px;
  color: var(--strong);
  font-size: 16px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.history-section-head small {
  max-width: 260px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
  text-align: right;
}

.history-task-list {
  display: grid;
  gap: 10px;
  margin-top: 12px;
}

.history-task-card {
  display: grid;
  gap: 8px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
}

.history-task-card:hover,
.history-task-card.active {
  border-color: rgba(36, 86, 198, 0.46);
  background: #f3f7ff;
  box-shadow: inset 3px 0 0 rgba(36, 86, 198, 0.58);
}

.history-task-card.archived {
  background: #f4f1e9;
}

.history-task-main {
  display: grid;
  gap: 7px;
  border: 0;
  background: transparent;
  padding: 0;
  color: inherit;
  text-align: left;
  box-shadow: none;
}

.history-task-main:hover {
  transform: none;
  box-shadow: none;
}

.history-task-topline {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.history-task-topline strong {
  min-width: 0;
  color: var(--strong);
  font-size: 15px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.history-task-topline span {
  flex: 0 0 auto;
  border-radius: 999px;
  background: rgba(36, 86, 198, 0.08);
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
  padding: 4px 8px;
}

.history-task-main p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.history-task-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.history-task-meta small {
  color: #787c72;
  font-size: 11px;
  line-height: 1.35;
}

.history-task-actions,
.history-detail-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.history-task-actions button {
  min-height: 28px;
  border-color: var(--line);
  background: #fffdf8;
  color: var(--muted);
  padding: 0 9px;
  font-size: 11px;
}

.history-task-actions button.danger {
  color: #a53b31;
}

.history-detail-card {
  display: grid;
  gap: 6px;
  margin-top: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 11px;
}

.history-detail-card strong {
  color: var(--strong);
  font-size: 15px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.history-detail-card p,
.history-detail-card small {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.history-detail-actions {
  margin-top: 10px;
}

.history-preview-hero {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 12px;
}

.history-preview-hero span,
.history-content-section-head span {
  display: block;
  color: var(--gold);
  font-size: 11px;
  font-weight: 900;
}

.history-preview-hero h3 {
  margin-top: 4px;
  color: var(--strong);
  font-size: 22px;
  line-height: 1.28;
  overflow-wrap: anywhere;
}

.history-preview-hero p {
  max-width: 760px;
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.62;
}

.history-preview-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.history-preview-meta {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.history-preview-meta span,
.history-output-chips span {
  border: 1px solid rgba(21, 23, 19, 0.1);
  border-radius: 999px;
  background: #fbfaf5;
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  padding: 5px 8px;
}

.history-copy-status {
  border: 1px solid rgba(46, 118, 80, 0.22);
  border-radius: 8px;
  background: #f2f8f0;
  color: var(--green);
  font-size: 12px;
  font-weight: 800;
  line-height: 1.5;
  padding: 9px 10px;
}

.history-copy-status.warning {
  border-color: rgba(176, 115, 31, 0.24);
  background: #fff7e8;
  color: #8f5d12;
}

.history-content-tabs {
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
  border-bottom: 1px solid var(--line);
  padding-bottom: 10px;
}

.history-content-tabs button {
  min-height: 32px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #fbfaf5;
  color: var(--muted);
  font-size: 12px;
  font-weight: 900;
  padding: 0 11px;
}

.history-content-tabs button.active,
.history-content-tabs button:hover {
  border-color: rgba(36, 86, 198, 0.45);
  background: #eef4ff;
  color: var(--blue);
}

.history-content-viewer-body {
  display: grid;
  gap: 12px;
}

.history-content-section {
  display: grid;
  gap: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 12px;
}

.history-content-section.main {
  background: #fff;
}

.history-content-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.history-content-copy-group {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.history-content-section-head strong {
  color: var(--strong);
  font-size: 14px;
  line-height: 1.35;
  text-align: right;
}

.history-content-body {
  display: grid;
  gap: 10px;
  max-height: 420px;
  overflow: auto;
  border-top: 1px solid var(--line);
  padding-top: 10px;
}

.history-full-text {
  max-height: 680px;
  overflow: auto;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  border-top: 1px solid var(--line);
  margin: 0;
  padding-top: 10px;
  color: var(--ink);
  font-family: inherit;
  font-size: 13px;
  line-height: 1.78;
}

.full-content-block.main .history-full-text {
  max-height: 780px;
}

.history-content-body p,
.history-content-section > p,
.history-knowledge-hit-list p {
  color: var(--ink);
  font-size: 13px;
  line-height: 1.76;
  overflow-wrap: anywhere;
}

.history-output-chips {
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
}

.history-knowledge-hit-list {
  display: grid;
  gap: 8px;
}

.history-knowledge-hit-list article {
  border: 1px solid rgba(21, 23, 19, 0.1);
  border-radius: 8px;
  background: #fffdf8;
  padding: 10px;
}

.history-knowledge-hit-list strong {
  display: block;
  color: var(--strong);
  font-size: 13px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.history-preview-empty,
.history-full-empty {
  min-height: 320px;
  align-content: center;
}

.history-empty-state {
  display: grid;
  place-items: start;
  gap: 8px;
  margin-top: 12px;
  border: 1px dashed rgba(21, 23, 19, 0.18);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 18px;
}

.history-empty-state.compact {
  padding: 14px;
}

.history-empty-state strong {
  color: var(--strong);
  font-size: 15px;
}

.history-empty-state p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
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
  .agent-settings-workspace {
    min-height: auto;
    overflow: visible;
  }

  .knowledge-workspace.simple {
    grid-template-columns: 1fr;
    grid-template-areas:
      "head"
      "hero"
      "status"
      "import"
      "search"
      "list"
      "detail"
      "note";
  }

  .knowledge-customer-status {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .knowledge-workspace .knowledge-detail-panel,
  .knowledge-workspace .customer-ai-note {
    position: static;
  }

  .history-workspace {
    min-height: auto;
  }

  .history-browser-layout {
    grid-template-columns: 1fr;
  }

  .history-task-sidebar {
    max-height: none;
    overflow: visible;
  }

  .history-browser-list {
    max-height: 520px;
  }

  .history-overview-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .history-main-grid {
    grid-template-columns: 1fr;
  }

  .history-detail-panel {
    position: static;
    max-height: none;
  }

  .agent-settings-layout {
    grid-template-columns: 1fr;
  }

  .agent-settings-agent-list,
  .agent-settings-form-shell,
  .agent-settings-summary-panel {
    overflow: visible;
  }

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

  .agent-settings-workspace {
    padding: 12px;
  }

  .knowledge-workspace {
    min-height: auto;
    padding: 12px;
  }

  .workspace-page-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .workspace-header-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .agent-settings-form-head,
  .history-section-head,
  .history-preview-hero,
  .history-content-section-head {
    flex-direction: column;
  }

  .history-overview-grid {
    grid-template-columns: 1fr;
  }

  .history-header-actions,
  .history-preview-actions,
  .history-task-topline,
  .history-task-meta {
    align-items: stretch;
    flex-direction: column;
  }

  .history-browser-filters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .history-section-head small {
    max-width: none;
    text-align: left;
  }

  .history-content-section-head strong {
    text-align: left;
  }

  .agent-settings-status-strip {
    min-width: 0;
    width: 100%;
  }

  .agent-settings-grid,
  .agent-settings-summary-grid,
  .agent-visual-rules-grid {
    grid-template-columns: 1fr;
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

/* ============== 私有知识库面板 ============== */
.knowledge-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 12px 14px;
}

.knowledge-workspace {
  min-height: calc(100vh - 100px);
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #f6f4ed;
  box-shadow: var(--shadow);
  padding: 16px;
  overflow: auto;
}

.knowledge-workspace > .knowledge-head {
  flex-shrink: 0;
}

.knowledge-head-actions {
  flex-shrink: 0;
}

.knowledge-workspace > .knowledge-error {
  align-self: stretch;
}

.knowledge-workspace > template {
  display: contents;
}

.knowledge-workspace .knowledge-customer-hero {
  grid-area: hero;
}

.knowledge-workspace .knowledge-customer-status {
  grid-area: status;
}

.knowledge-workspace .customer-import {
  grid-area: import;
}

.knowledge-workspace .knowledge-list-box {
  grid-area: list;
}

.knowledge-workspace .customer-search {
  grid-area: search;
}

.knowledge-workspace .knowledge-detail-panel {
  grid-area: detail;
}

.knowledge-workspace .customer-ai-note {
  grid-area: note;
}

.knowledge-workspace > template[v-if],
.knowledge-workspace > .knowledge-customer-hero,
.knowledge-workspace > .knowledge-customer-status,
.knowledge-workspace > .customer-import,
.knowledge-workspace > .knowledge-list-box,
.knowledge-workspace > .knowledge-detail-panel,
.knowledge-workspace > .customer-search,
.knowledge-workspace > .customer-ai-note {
  min-width: 0;
}

.knowledge-workspace.simple {
  display: grid;
  grid-template-columns: minmax(320px, 390px) minmax(0, 1fr);
  grid-template-areas:
    "head head"
    "status status"
    "import list"
    "search list"
    "note list"
    "detail detail";
  align-items: start;
  gap: 12px;
}

.knowledge-workspace.simple .knowledge-customer-hero {
  display: none;
}

.knowledge-workspace > .knowledge-head {
  grid-area: head;
}

.knowledge-workspace.advanced {
  display: flex;
}

.knowledge-workspace .knowledge-system-hero {
  width: 100%;
}

.knowledge-workspace .knowledge-layer-tabs {
  width: 100%;
}

.knowledge-workspace .knowledge-layer-section,
.knowledge-workspace > .knowledge-import-box,
.knowledge-workspace > .knowledge-list-box,
.knowledge-workspace > .knowledge-search-box,
.knowledge-workspace > .knowledge-gen-confirm {
  width: 100%;
}

.knowledge-workspace .knowledge-customer-hero,
.knowledge-workspace .knowledge-status-card,
.knowledge-workspace .knowledge-import-box,
.knowledge-workspace .knowledge-list-box,
.knowledge-workspace .knowledge-search-box,
.knowledge-workspace .knowledge-gen-confirm,
.knowledge-workspace .knowledge-detail-panel,
.knowledge-workspace .knowledge-layer-section {
  border-color: var(--line);
  border-radius: 8px;
  background: #fffdf6;
}

.knowledge-workspace .knowledge-doc-list,
.knowledge-workspace .knowledge-hit-list {
  max-height: none;
}

.knowledge-workspace .knowledge-detail-panel,
.knowledge-workspace .customer-ai-note {
  position: static;
}

.knowledge-workspace .knowledge-empty-state {
  min-height: 120px;
}

.knowledge-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.knowledge-head span {
  font-size: 13px;
  color: var(--text-secondary, #666);
}
.knowledge-head strong {
  font-size: 14px;
}
.knowledge-system-hero {
  border: 1px solid rgba(37, 117, 252, 0.22);
  border-radius: 10px;
  padding: 12px;
  background: linear-gradient(135deg, rgba(37, 117, 252, 0.08), rgba(15, 23, 42, 0.03));
  display: flex;
  justify-content: space-between;
  gap: 10px;
}
.knowledge-customer-hero {
  border: 1px solid var(--line);
  padding: 12px 14px;
  background: #fffdf7;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}
.knowledge-system-hero span,
.knowledge-customer-hero span,
.knowledge-section-head span {
  font-size: 12px;
  color: var(--text-secondary, #666);
}
.knowledge-system-hero strong,
.knowledge-customer-hero strong,
.knowledge-section-head strong {
  display: block;
  font-size: 15px;
  margin-top: 2px;
}
.knowledge-system-hero p,
.knowledge-customer-hero p,
.knowledge-section-head p,
.knowledge-layer-note {
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-secondary, #666);
  margin: 4px 0 0;
}
.knowledge-customer-status {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}
.knowledge-status-card {
  border: 1px solid var(--border-color, #e8e8e8);
  border-radius: 8px;
  min-height: 76px;
  padding: 10px 12px;
  background: var(--surface, #fff);
}
.knowledge-status-card span {
  display: block;
  font-size: 11px;
  color: var(--text-secondary, #888);
}
.knowledge-status-card strong {
  display: block;
  font-size: 22px;
  line-height: 1.15;
  margin-top: 2px;
}
.knowledge-status-card small {
  display: block;
  font-size: 11px;
  color: var(--text-secondary, #888);
  margin-top: 2px;
}
.knowledge-system-hero small {
  align-self: flex-start;
  white-space: nowrap;
  font-size: 11px;
  color: var(--accent, #2575fc);
  background: rgba(37, 117, 252, 0.08);
  border-radius: 999px;
  padding: 3px 8px;
}
.knowledge-layer-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}
.knowledge-layer-tabs button {
  border: 1px solid var(--border-color, #e0e0e0);
  border-radius: 8px;
  padding: 8px 9px;
  background: var(--surface, #fff);
  color: var(--text-primary, #222);
  cursor: pointer;
  text-align: left;
}
.knowledge-layer-tabs button span {
  display: block;
  font-size: 10px;
  color: var(--text-secondary, #888);
  margin-bottom: 2px;
}
.knowledge-layer-tabs button strong {
  font-size: 12px;
}
.knowledge-layer-tabs button.active {
  border-color: var(--accent, #2575fc);
  background: rgba(37, 117, 252, 0.08);
  box-shadow: inset 0 0 0 1px rgba(37, 117, 252, 0.12);
}
.knowledge-error {
  color: #d33;
  font-size: 12px;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}
.knowledge-error-icon {
  font-size: 14px;
  flex-shrink: 0;
}
.knowledge-retry-link {
  background: none;
  border: none;
  color: #2575fc;
  font-size: 12px;
  cursor: pointer;
  text-decoration: underline;
  padding: 0 0 0 4px;
}
.knowledge-retry-link:hover {
  color: #1a5fcc;
}
.knowledge-import-box,
.knowledge-list-box,
.knowledge-search-box,
.knowledge-gen-confirm,
.knowledge-layer-section {
  border: 1px solid var(--border-color, #e0e0e0);
  border-radius: 8px;
  padding: 12px;
  background: var(--surface-alt, #fafafa);
}

.knowledge-card-title-row,
.knowledge-upload-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: flex-start;
}

.knowledge-card-title-row label,
.knowledge-upload-head label,
.knowledge-import-box > label,
.knowledge-search-box > label {
  color: var(--strong);
  font-size: 14px;
  font-weight: 900;
}

.knowledge-mode-pill {
  flex: 0 0 auto;
  border: 1px solid rgba(178, 132, 55, 0.28);
  border-radius: 999px;
  background: #fff7df;
  color: #8a5d10;
  padding: 3px 8px;
  font-size: 11px;
  font-weight: 900;
}

.knowledge-upload-head small {
  max-width: 230px;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
  text-align: right;
}
.knowledge-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}
.knowledge-section-actions,
.knowledge-filter-row {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.knowledge-filter-row {
  margin-bottom: 8px;
}
.knowledge-filter-row select {
  width: 100%;
  border: 1px solid var(--border-color, #ddd);
  border-radius: 6px;
  padding: 6px 8px;
  font-size: 12px;
  background: var(--surface, #fff);
}
.knowledge-object-list,
.knowledge-layer-status-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.knowledge-object-card {
  border: 1px solid var(--border-color, #eee);
  border-radius: 8px;
  padding: 9px 10px;
  background: var(--surface, #fff);
}
.knowledge-object-head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 5px;
}
.knowledge-object-head strong {
  font-size: 13px;
}
.knowledge-object-card p {
  margin: 0 0 6px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-primary, #333);
}
.knowledge-stat-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
  margin: 8px 0;
}
.knowledge-stat-grid div {
  border: 1px solid var(--border-color, #eee);
  border-radius: 8px;
  padding: 8px;
  background: var(--surface, #fff);
}
.knowledge-stat-grid span {
  display: block;
  font-size: 11px;
  color: var(--text-secondary, #888);
}
.knowledge-stat-grid strong {
  display: block;
  font-size: 15px;
  margin-top: 2px;
}
.knowledge-detail-facts.compact {
  gap: 8px;
  margin: 6px 0;
  padding: 6px 0;
}
.knowledge-boundary-box {
  border: 1px solid #bbf7d0;
  border-radius: 8px;
  padding: 10px 12px;
  background: #f0fdf4;
  margin-top: 8px;
}
.knowledge-boundary-box strong {
  display: block;
  font-size: 13px;
  color: #166534;
  margin-bottom: 6px;
}
.knowledge-boundary-box ul {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.6;
  color: #166534;
}
.knowledge-import-box label,
.knowledge-search-box label {
  font-size: 12px;
  color: var(--text-secondary, #666);
  display: block;
  margin-bottom: 4px;
}
.knowledge-import-box input,
.knowledge-import-box textarea,
.knowledge-search-box input {
  width: 100%;
  border: 1px solid var(--border-color, #ddd);
  border-radius: 6px;
  padding: 6px 8px;
  font-size: 13px;
  margin-bottom: 8px;
  box-sizing: border-box;
}
.knowledge-import-box textarea {
  resize: vertical;
  font-family: inherit;
}
.knowledge-import-status {
  font-size: 12px;
  color: #2a7;
  margin: 4px 0 0;
  transition: opacity 0.3s;
}
.knowledge-import-status.success {
  font-weight: 600;
}
.knowledge-hint {
  font-size: 11px;
  color: var(--text-secondary, #999);
  margin: 4px 0 0;
}
/* 任务包 11：文件上传区域样式 */
.knowledge-upload-box {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-color, #e0e0e0);
}
.media-upload-box {
  background: rgba(245, 158, 11, 0.04);
  border-radius: 12px;
  padding: 12px;
}
.knowledge-upload-box label {
  font-size: 12px;
  color: var(--text-secondary, #666);
  display: block;
  margin-bottom: 6px;
}
.knowledge-file-input {
  display: none;
}
.knowledge-source-file {
  margin-left: 6px;
  color: var(--text-secondary, #888);
  font-size: 11px;
}
.knowledge-file-type-badge {
  display: inline-block;
  margin-left: 4px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--surface-alt, #eef3fb);
  color: #1a5fcc;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.5px;
}
.knowledge-error {
  font-size: 12px;
  color: #d33;
  margin: 4px 0 0;
}
.knowledge-error-icon {
  margin-right: 4px;
}
.knowledge-spinner {
  display: inline-block;
  width: 12px;
  height: 12px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: knowledge-spin 0.6s linear infinite;
  margin-right: 4px;
  vertical-align: middle;
}
.knowledge-spinner.small {
  width: 10px;
  height: 10px;
  border-width: 1.5px;
}
@keyframes knowledge-spin {
  to { transform: rotate(360deg); }
}
.knowledge-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px 0;
}
.knowledge-skeleton-line {
  height: 14px;
  background: linear-gradient(90deg, #eee 25%, #f5f5f5 50%, #eee 75%);
  background-size: 200% 100%;
  animation: knowledge-shimmer 1.4s ease-in-out infinite;
  border-radius: 4px;
}
.knowledge-skeleton-line.short {
  width: 60%;
}
@keyframes knowledge-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
.knowledge-empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 16px 8px;
  text-align: center;
}
.knowledge-empty-state p {
  font-size: 13px;
  color: var(--text-secondary, #666);
  margin: 0;
}
.knowledge-empty-state small {
  font-size: 11px;
  color: var(--text-secondary, #999);
}
.knowledge-empty-icon {
  font-size: 24px;
  opacity: 0.5;
}
.knowledge-search-loading {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-secondary, #666);
  padding: 8px 0;
}
.knowledge-list-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}
.knowledge-list-head span {
  display: block;
  color: var(--strong);
  font-size: 15px;
  font-weight: 900;
}
.knowledge-list-head small {
  display: block;
  margin-top: 2px;
  color: var(--muted);
  font-size: 12px;
}
.knowledge-doc-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.knowledge-doc-card {
  border: 1px solid var(--border-color, #eee);
  border-radius: 8px;
  padding: 12px;
  background: var(--surface, #fff);
}
.knowledge-doc-card strong {
  color: var(--strong);
  font-size: 14px;
  line-height: 1.35;
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.knowledge-doc-card small {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-secondary, #999);
}
.knowledge-doc-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
}
.knowledge-tag {
  font-size: 11px;
  background: var(--tag-bg, #eef);
  color: var(--tag-text, #448);
  border-radius: 4px;
  padding: 1px 6px;
}
.knowledge-tag.muted {
  background: #f0eee7;
  color: var(--muted);
}
.knowledge-category-tag {
  font-size: 11px;
  font-weight: 600;
  background: var(--accent, #2575fc);
  color: #fff;
  border-radius: 4px;
  padding: 1px 6px;
}
.knowledge-quality-badge {
  font-size: 10px;
  font-weight: 600;
  border-radius: 4px;
  padding: 1px 6px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
}
.knowledge-quality-badge.warning {
  background: #fffbeb;
  color: #b45309;
  border: 1px solid #fde68a;
}
.knowledge-quality-badge.ok {
  background: #f0fdf4;
  color: #16a34a;
  border: 1px solid #bbf7d0;
}
.knowledge-quality-badge.hidden {
  background: #f1f5f9;
  color: #64748b;
  border: 1px solid #cbd5e1;
}
.customer-doc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.customer-doc-head strong {
  flex: 1;
  min-width: 0;
}
.customer-detail-content {
  max-height: 220px;
}
.customer-ai-note,
.customer-search,
.customer-import {
  border-left: 3px solid #2563eb;
}
.customer-import {
  border-left-color: #22c55e;
}
.customer-search {
  border-left-color: #b28437;
}
.customer-ai-note {
  border-left-color: #2563eb;
}
.customer-hit-card .knowledge-hit-score,
.customer-hit-card .knowledge-tag {
  display: none;
}
.knowledge-doc-tag {
  font-size: 11px;
  background: var(--tag-bg, #eef);
  color: var(--tag-text, #448);
  border-radius: 4px;
  padding: 1px 6px;
}

/* ===== 知识库管理：操作按钮 / 详情面板 / 编辑表单 ===== */
.knowledge-doc-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid rgba(42, 40, 34, 0.08);
}
.ghost-button.tiny,
.primary-button.tiny {
  font-size: 11px;
  padding: 4px 9px;
  border-radius: 6px;
  line-height: 1.4;
}
.ghost-button.tiny.danger {
  color: #c33;
  border-color: #e5b5b5;
}
.ghost-button.tiny.danger:hover:not(:disabled) {
  background: #fdeaea;
  border-color: #c33;
}
.knowledge-spinner.tiny {
  width: 10px;
  height: 10px;
  border-width: 2px;
  margin-right: 3px;
  vertical-align: -1px;
}

.knowledge-detail-panel {
  border: 1px solid var(--border-color, #e0e0e0);
  border-radius: 8px;
  background: var(--surface, #fff);
  padding: 10px 12px;
  margin-top: 8px;
}
.knowledge-detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--border-color, #eee);
}
.knowledge-detail-head span {
  font-size: 13px;
  font-weight: 600;
}
.knowledge-detail-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.knowledge-detail-title {
  font-size: 14px;
  font-weight: 600;
  margin: 0;
  word-break: break-word;
}
.knowledge-detail-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.knowledge-media-meta {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 8px;
  margin: 0;
  padding: 10px;
  border: 1px solid var(--border-color, #eee);
  border-radius: 12px;
  background: var(--surface-muted, #fafafa);
}
.knowledge-media-meta dt {
  font-size: 11px;
  color: var(--text-secondary, #888);
}
.knowledge-media-meta dd {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--text-primary, #222);
  word-break: break-word;
}
.knowledge-detail-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin: 0;
  padding: 6px 0;
  border-top: 1px dashed var(--border-color, #eee);
  border-bottom: 1px dashed var(--border-color, #eee);
}
.knowledge-detail-facts div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.knowledge-detail-facts dt {
  font-size: 10px;
  color: var(--text-secondary, #999);
}
.knowledge-detail-facts dd {
  font-size: 12px;
  margin: 0;
  color: var(--text-primary, #333);
}
.knowledge-detail-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.knowledge-detail-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-secondary, #666);
}
.knowledge-detail-content {
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 160px;
  overflow-y: auto;
  background: var(--bg-muted, #f7f7f9);
  border-radius: 6px;
  padding: 8px 10px;
  border: 1px solid var(--border-color, #eee);
}
.knowledge-chunk-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 240px;
  overflow-y: auto;
}
.knowledge-chunk-item {
  border: 1px solid var(--border-color, #eee);
  border-radius: 6px;
  padding: 6px 8px;
  background: var(--surface, #fff);
}
.knowledge-chunk-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}
.knowledge-chunk-head small {
  font-size: 10px;
  color: var(--text-secondary, #999);
}
.knowledge-category-tag.tiny {
  font-size: 10px;
  padding: 0 4px;
}
.knowledge-chunk-text {
  font-size: 12px;
  line-height: 1.5;
  margin: 0 0 4px;
  white-space: pre-wrap;
  word-break: break-word;
}
.knowledge-chunk-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
}
.knowledge-asset-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px 0;
  border-top: 1px solid var(--border-color, #eee);
}
.knowledge-asset-section:first-of-type {
  border-top: none;
  padding-top: 6px;
}
.knowledge-quality-ok {
  font-size: 12px;
  color: #16a34a;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-radius: 6px;
  padding: 6px 10px;
}
.knowledge-quality-warnings {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  color: #b45309;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 6px;
  padding: 6px 10px 6px 28px;
}
.knowledge-quality-warnings li {
  line-height: 1.6;
}
.knowledge-source-badge {
  display: inline-block;
  font-size: 10px;
  font-weight: 600;
  padding: 0 5px;
  border-radius: 4px;
  margin-left: 4px;
  vertical-align: middle;
}
.knowledge-source-badge:not(:empty) {
  background: var(--bg-muted, #f0f0f0);
  color: var(--text-secondary, #666);
}
.knowledge-reason-text {
  font-size: 11px;
  color: var(--text-secondary, #888);
  line-height: 1.5;
}
.knowledge-chunk-length {
  font-size: 10px;
  color: var(--text-secondary, #999);
  margin-left: auto;
}
.knowledge-chunk-usage {
  font-size: 10px;
  color: #2563eb;
  background: #eff6ff;
  border-radius: 4px;
  padding: 0 4px;
}
.knowledge-detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding-top: 8px;
  border-top: 1px solid var(--border-color, #eee);
}

.knowledge-edit-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.knowledge-edit-form label {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary, #555);
}
.knowledge-edit-form input {
  font-size: 13px;
  padding: 6px 8px;
  border: 1px solid var(--border-color, #ddd);
  border-radius: 6px;
  background: var(--surface, #fff);
  color: var(--text-primary, #333);
}
.knowledge-edit-form input:focus {
  outline: none;
  border-color: var(--accent, #2575fc);
}
.knowledge-edit-hint {
  font-size: 11px;
  color: var(--text-secondary, #999);
  margin: 0;
}
.knowledge-edit-actions {
  display: flex;
  gap: 6px;
}

.knowledge-manage-status {
  font-size: 12px;
  margin: 0;
  padding: 6px 10px;
  border-radius: 6px;
}
.knowledge-manage-status.success {
  background: #e8f7ec;
  color: #2a8c42;
  border: 1px solid #bfe6cc;
}
.knowledge-manage-error {
  font-size: 12px;
  margin: 0;
  padding: 6px 10px;
  border-radius: 6px;
  background: #fdeaea;
  color: #c33;
  border: 1px solid #f3c5c5;
  display: flex;
  align-items: center;
  gap: 4px;
}
.knowledge-hit-title-group {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.knowledge-empty {
  font-size: 12px;
  color: var(--text-secondary, #999);
  margin: 0;
  padding: 8px 0;
}
.knowledge-search-row {
  display: flex;
  gap: 6px;
}
.knowledge-search-row input {
  flex: 1;
  margin-bottom: 0;
}
.knowledge-retrieve-summary {
  font-size: 12px;
  color: var(--text-secondary, #666);
  margin-top: 6px;
}
.knowledge-hit-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}
.knowledge-hit-card {
  border: 1px solid var(--border-color, #eee);
  border-radius: 6px;
  padding: 8px 10px;
  background: var(--surface, #fff);
}
.knowledge-hit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.knowledge-hit-head strong {
  font-size: 13px;
}
.knowledge-hit-score {
  font-size: 12px;
  font-weight: 600;
  color: var(--accent, #2575fc);
}
.knowledge-hit-text {
  font-size: 12px;
  line-height: 1.5;
  margin: 4px 0;
  color: var(--text-primary, #333);
}
.knowledge-hit-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}
.knowledge-hit-meta small {
  font-size: 11px;
  color: var(--text-secondary, #999);
  flex-basis: 100%;
  margin-top: 2px;
}
.knowledge-hit-actions {
  display: flex;
  gap: 6px;
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px dashed var(--border-color, #eee);
}
.knowledge-gen-confirm {
  border-left: 3px solid var(--accent, #2575fc);
}
.knowledge-gen-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}
.knowledge-gen-head span {
  font-size: 13px;
  font-weight: 600;
}
.knowledge-gen-head .confirmed {
  color: #2a7;
}
.knowledge-gen-head .pending {
  color: var(--text-secondary, #999);
}
.knowledge-gen-confirm p {
  font-size: 12px;
  line-height: 1.5;
  margin: 4px 0;
}
.knowledge-gen-confirm small {
  font-size: 11px;
  color: var(--text-secondary, #999);
}

/* ── 知识库区域窄屏适配 ── */
@media (max-width: 480px) {
  .knowledge-panel {
    padding: 10px 8px;
    gap: 10px;
  }
  .knowledge-import-box,
  .knowledge-list-box,
  .knowledge-search-box,
  .knowledge-gen-confirm,
  .knowledge-layer-section {
    padding: 8px;
  }
  .knowledge-system-hero,
  .knowledge-customer-hero,
  .knowledge-section-head,
  .knowledge-card-title-row,
  .knowledge-upload-head {
    flex-direction: column;
  }
  .knowledge-upload-head small {
    max-width: none;
    text-align: left;
  }
  .knowledge-system-hero small {
    align-self: flex-start;
  }
  .knowledge-layer-tabs,
  .knowledge-customer-status,
  .knowledge-stat-grid {
    grid-template-columns: 1fr;
  }
  .customer-doc-head {
    flex-direction: column;
    gap: 4px;
  }
  .knowledge-import-box input,
  .knowledge-import-box textarea,
  .knowledge-search-box input {
    font-size: 14px; /* iOS 防缩放 */
  }
  .knowledge-search-row {
    flex-direction: column;
    gap: 6px;
  }
  .knowledge-search-row button {
    width: 100%;
  }
  .knowledge-doc-tags,
  .knowledge-hit-meta {
    gap: 3px;
  }
  .knowledge-category-tag,
  .knowledge-tag,
  .knowledge-doc-tag {
    font-size: 10px;
    padding: 1px 4px;
  }
  .knowledge-hit-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
  .knowledge-hit-score {
    align-self: flex-end;
  }
}
</style>
