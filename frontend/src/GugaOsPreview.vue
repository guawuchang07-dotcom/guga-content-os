<template>
  <main class="guga-preview-shell">
    <section class="preview-header">
      <div class="header-copy">
        <p class="eyebrow">本地演示 / real workflow state</p>
        <h1>咕嘎 AI 实验室 Content OS</h1>
        <p class="header-desc">
          LangGraph 后端状态、人工 interrupt、artifact refs、质量闸门和发布包在这里连成一条真实可操作链路。
        </p>
      </div>

      <div class="status-strip" aria-label="系统状态">
        <div class="status-tile">
          <span class="status-label">API</span>
          <strong>{{ apiStatusLabel }}</strong>
          <small>{{ apiStatusNote }}</small>
        </div>
        <div class="status-tile">
          <span class="status-label">Thread</span>
          <strong>{{ shortThreadId }}</strong>
          <small>{{ currentTaskId || '等待启动任务' }}</small>
        </div>
        <div :class="['status-tile', providerWarning ? 'warning' : '']">
          <span class="status-label">Provider</span>
          <strong>{{ providerTileValue }}</strong>
          <small>{{ providerTileNote }}</small>
        </div>
      </div>
    </section>

    <section v-if="apiError" class="error-banner" role="status">
      <strong>本地 API 暂不可用</strong>
      <p>{{ apiError }}</p>
    </section>

    <section class="control-band" aria-label="任务控制">
      <div class="start-box">
        <label for="topic-direction">Topic direction</label>
        <div class="start-row">
          <input
            id="topic-direction"
            v-model.trim="topicDirection"
            :disabled="isBusy"
            type="text"
            placeholder="输入咕嘎内容方向"
          />
          <button type="button" class="primary-button" :disabled="isBusy || !topicDirection" @click="startTask">
            {{ isStarting ? '启动中...' : '开始任务' }}
          </button>
        </div>

        <!-- Task package 10: 推荐资料 / 勾选 -->
        <div class="knowledge-recommend-box">
          <div class="knowledge-recommend-head">
            <label class="knowledge-use-toggle">
              <input type="checkbox" v-model="useKnowledge" :disabled="isBusy" />
              <span>使用私有知识库资料</span>
            </label>
            <button
              type="button"
              class="ghost-button compact-button"
              :disabled="isBusy || !topicDirection || knowledgeRecommendLoading"
              @click="loadKnowledgeRecommendations"
            >
              {{ knowledgeRecommendLoading ? '推荐中...' : '推荐资料' }}
            </button>
          </div>
          <p v-if="knowledgeRecommendError" class="smoke-error">{{ knowledgeRecommendError }}</p>
          <div v-if="knowledgeRecommendations.length" class="knowledge-recommend-list">
            <p class="knowledge-recommend-hint">
              勾选要引用的资料（不勾选则按自动检索处理），共 {{ knowledgeRecommendations.length }} 条候选。
            </p>
            <label
              v-for="hit in knowledgeRecommendations"
              :key="hit.chunk_id"
              class="knowledge-recommend-item"
            >
              <input
                type="checkbox"
                :checked="selectedKnowledgeHitIds.has(hit.chunk_id)"
                :disabled="isBusy"
                @change="toggleKnowledgeHit(hit.chunk_id)"
              />
              <span class="knowledge-recommend-text">
                <strong>{{ hit.document_title }}</strong>
                <em>{{ hit.reason }}</em>
                <code>{{ hit.chunk_text.slice(0, 120) }}{{ hit.chunk_text.length > 120 ? '…' : '' }}</code>
              </span>
            </label>
          </div>
        </div>

        <!-- Task package 14: 五层知识系统概览 -->
        <div class="knowledge-layers-box">
          <div class="knowledge-layers-head">
            <button
              type="button"
              class="ghost-button compact-button"
              :disabled="knowledgeLayersLoading"
              @click="loadKnowledgeLayers"
            >
              {{ knowledgeLayersLoading ? '加载中...' : '五层知识系统' }}
            </button>
            <button
              v-if="knowledgeLayers.length"
              type="button"
              class="ghost-button compact-button"
              @click="toggleKnowledgeLayersExpanded"
            >
              {{ knowledgeLayersExpanded ? '收起' : '展开' }}
            </button>
          </div>
          <p v-if="knowledgeLayersError" class="smoke-error">{{ knowledgeLayersError }}</p>
          <div v-if="knowledgeLayers.length" class="knowledge-layers-list">
            <div
              v-for="layer in knowledgeLayers"
              :key="layer.layer_id"
              class="knowledge-layer-item"
            >
              <div class="knowledge-layer-head">
                <span class="knowledge-layer-index">L{{ layer.order }}</span>
                <strong class="knowledge-layer-name">{{ layer.name }}</strong>
                <span class="knowledge-layer-status" :class="`status-${layer.current_status}`">
                  {{ layerStatusLabel(layer.current_status) }}
                </span>
              </div>
              <p class="knowledge-layer-desc">{{ layer.description }}</p>
              <div v-if="knowledgeLayersExpanded" class="knowledge-layer-extra">
                <p><strong>用户可见摘要：</strong>{{ layer.user_facing_summary }}</p>
                <p><strong>归属字段：</strong>{{ (layer.fields_belonging || []).join('、') }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- Task package 15: 结构化知识（实体/关系） -->
        <div class="structured-knowledge-box">
          <div class="structured-knowledge-head">
            <span class="structured-knowledge-title">结构化知识</span>
            <div class="structured-knowledge-tabs">
              <button
                type="button"
                class="ghost-button compact-button"
                :class="{ 'tab-active': structuredActiveTab === 'entities' }"
                @click="switchStructuredTab('entities')"
              >
                实体 ({{ structuredEntities.length }})
              </button>
              <button
                type="button"
                class="ghost-button compact-button"
                :class="{ 'tab-active': structuredActiveTab === 'relationships' }"
                @click="switchStructuredTab('relationships')"
              >
                关系 ({{ structuredRelationships.length }})
              </button>
            </div>
          </div>

          <!-- 实体 Tab -->
          <div v-if="structuredActiveTab === 'entities'" class="structured-tab-panel">
            <p v-if="structuredEntitiesError" class="smoke-error">{{ structuredEntitiesError }}</p>
            <p v-if="structuredEntitiesLoading" class="muted-text">加载实体中...</p>
            <p v-else-if="structuredEntities.length === 0" class="muted-text">暂无实体，请在下方新增。</p>
            <div v-if="structuredEntities.length" class="entity-list">
              <div v-for="entity in structuredEntities" :key="entity.id" class="entity-item">
                <div class="entity-item-head">
                  <strong>{{ entity.name }}</strong>
                  <span class="entity-type-badge">{{ entityTypeLabel(entity.entity_type) }}</span>
                </div>
                <p v-if="entity.description" class="entity-desc">{{ entity.description }}</p>
                <p v-if="entity.aliases && entity.aliases.length" class="entity-aliases">
                  <small>别名：{{ entity.aliases.join('、') }}</small>
                </p>
                <div class="entity-item-actions">
                  <button type="button" class="ghost-button compact-button" @click="startEditEntity(entity)">编辑</button>
                  <button type="button" class="ghost-button compact-button" @click="removeEntity(entity.id)">删除</button>
                </div>
              </div>
            </div>

            <div class="entity-form">
              <h4>{{ entityEditingId ? '编辑实体' : '新增实体' }}</h4>
              <p v-if="entityFormError" class="smoke-error">{{ entityFormError }}</p>
              <div class="form-row">
                <label>名称<em>*</em></label>
                <input v-model="entityFormDraft.name" type="text" placeholder="实体名称" />
              </div>
              <div class="form-row">
                <label>类型</label>
                <select v-model="entityFormDraft.entity_type">
                  <option value="">未分类</option>
                  <option v-for="t in entityTypes" :key="t.value" :value="t.value">{{ t.label }}</option>
                </select>
              </div>
              <div class="form-row">
                <label>描述</label>
                <textarea v-model="entityFormDraft.description" rows="2" placeholder="实体描述（可选）"></textarea>
              </div>
              <div class="form-row">
                <label>别名</label>
                <input v-model="entityFormDraft.aliases" type="text" placeholder="逗号分隔的别名" />
              </div>
              <div class="form-actions">
                <button type="button" class="primary-button compact-button" :disabled="entitySaving" @click="saveEntity">
                  {{ entitySaving ? '保存中...' : '保存' }}
                </button>
                <button v-if="entityEditingId" type="button" class="ghost-button compact-button" @click="resetEntityForm">取消编辑</button>
              </div>
            </div>
          </div>

          <!-- 关系 Tab -->
          <div v-if="structuredActiveTab === 'relationships'" class="structured-tab-panel">
            <p v-if="structuredRelationshipsError" class="smoke-error">{{ structuredRelationshipsError }}</p>
            <p v-if="structuredRelationshipsLoading" class="muted-text">加载关系中...</p>
            <p v-else-if="structuredRelationships.length === 0" class="muted-text">暂无关系，请在下方新增。</p>
            <p v-else-if="structuredEntities.length === 0" class="muted-text">请先在「实体」页签创建至少两个实体。</p>
            <div v-if="structuredRelationships.length" class="relationship-list">
              <div v-for="rel in structuredRelationships" :key="rel.id" class="relationship-item">
                <div class="relationship-item-head">
                  <span>{{ entityNameById(rel.source_entity_id) }}</span>
                  <span class="rel-arrow">—[{{ relationTypeLabel(rel.relation_type) }}]→</span>
                  <span>{{ entityNameById(rel.target_entity_id) }}</span>
                </div>
                <p v-if="rel.description" class="relationship-desc">{{ rel.description }}</p>
                <div class="relationship-item-actions">
                  <button type="button" class="ghost-button compact-button" @click="removeRelationship(rel.id)">删除</button>
                </div>
              </div>
            </div>

            <div v-if="structuredEntities.length >= 2" class="relationship-form">
              <h4>新增关系</h4>
              <p v-if="relationshipFormError" class="smoke-error">{{ relationshipFormError }}</p>
              <div class="form-row">
                <label>源实体<em>*</em></label>
                <select v-model="relationshipFormDraft.source_entity_id">
                  <option value="">请选择</option>
                  <option v-for="e in structuredEntities" :key="e.id" :value="e.id">{{ e.name }}</option>
                </select>
              </div>
              <div class="form-row">
                <label>关系类型</label>
                <select v-model="relationshipFormDraft.relation_type">
                  <option value="">相关</option>
                  <option v-for="t in relationTypes" :key="t.value" :value="t.value">{{ t.label }}</option>
                </select>
              </div>
              <div class="form-row">
                <label>目标实体<em>*</em></label>
                <select v-model="relationshipFormDraft.target_entity_id">
                  <option value="">请选择</option>
                  <option v-for="e in structuredEntities" :key="e.id" :value="e.id">{{ e.name }}</option>
                </select>
              </div>
              <div class="form-row">
                <label>描述</label>
                <textarea v-model="relationshipFormDraft.description" rows="2" placeholder="关系描述（可选）"></textarea>
              </div>
              <div class="form-actions">
                <button type="button" class="primary-button compact-button" :disabled="relationshipSaving" @click="saveRelationship">
                  {{ relationshipSaving ? '保存中...' : '保存' }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- Task package 16: 员工使用记录层 -->
        <div class="structured-knowledge-box">
          <div class="structured-knowledge-head">
            <span class="structured-knowledge-title">员工使用记录</span>
            <div class="structured-knowledge-tabs">
              <button
                type="button"
                class="ghost-button compact-button"
                :class="{ 'tab-active': usageActiveTab === 'records' }"
                @click="usageActiveTab = 'records'"
              >
                记录 ({{ usageRecords.length }})
              </button>
              <button
                type="button"
                class="ghost-button compact-button"
                :class="{ 'tab-active': usageActiveTab === 'stats' }"
                @click="switchUsageTab('stats')"
              >
                统计
              </button>
            </div>
          </div>

          <!-- 记录列表 Tab -->
          <div v-if="usageActiveTab === 'records'" class="structured-tab-panel">
            <div class="form-row" style="margin-bottom: 8px;">
              <label>动作筛选</label>
              <select v-model="usageFilterAction" @change="loadUsageRecords">
                <option value="">全部</option>
                <option v-for="a in actionTypes" :key="a.value" :value="a.value">{{ a.label }}</option>
              </select>
              <label>员工 ID</label>
              <input v-model="usageFilterEmployeeId" type="text" placeholder="按员工过滤" @keyup.enter="loadUsageRecords" />
              <button type="button" class="ghost-button compact-button" @click="loadUsageRecords">查询</button>
            </div>
            <p v-if="usageRecordsError" class="smoke-error">{{ usageRecordsError }}</p>
            <p v-if="usageRecordsLoading" class="muted-text">加载使用记录中...</p>
            <p v-else-if="usageRecords.length === 0" class="muted-text">暂无使用记录，请在下方新增。</p>
            <div v-if="usageRecords.length" class="entity-list">
              <div v-for="rec in usageRecords" :key="rec.record_id" class="entity-item">
                <div class="entity-item-head">
                  <strong>{{ rec.employee_name }}</strong>
                  <span class="entity-type-badge">{{ actionTypeLabel(rec.action) }}</span>
                </div>
                <p v-if="rec.knowledge_chunk" class="entity-desc"><small>引用知识：{{ rec.knowledge_chunk }}</small></p>
                <p v-if="rec.generated_content" class="entity-desc"><small>生成内容：{{ rec.generated_content }}</small></p>
                <p v-if="rec.feedback" class="entity-desc"><small>反馈：{{ rec.feedback }}</small></p>
                <p v-if="rec.quality_score != null" class="entity-desc"><small>评分：{{ rec.quality_score }}/5</small></p>
                <div class="entity-item-actions">
                  <button type="button" class="ghost-button compact-button" @click="startEditUsageRecord(rec)">补充反馈</button>
                  <button type="button" class="ghost-button compact-button" @click="removeUsageRecord(rec.record_id)">删除</button>
                </div>
              </div>
            </div>

            <div class="entity-form">
              <h4>{{ usageEditingId ? '补充反馈/评分' : '新增使用记录' }}</h4>
              <p v-if="usageFormError" class="smoke-error">{{ usageFormError }}</p>
              <div v-if="!usageEditingId" class="form-row">
                <label>员工名称<em>*</em></label>
                <input v-model="usageFormDraft.employee_name" type="text" placeholder="员工姓名" />
              </div>
              <div v-if="!usageEditingId" class="form-row">
                <label>员工 ID<em>*</em></label>
                <input v-model="usageFormDraft.employee_id" type="text" placeholder="员工标识" />
              </div>
              <div v-if="!usageEditingId" class="form-row">
                <label>动作<em>*</em></label>
                <select v-model="usageFormDraft.action">
                  <option v-for="a in actionTypes" :key="a.value" :value="a.value">{{ a.label }}</option>
                </select>
              </div>
              <div v-if="!usageEditingId" class="form-row">
                <label>关联文档 ID</label>
                <input v-model="usageFormDraft.document_id" type="text" placeholder="可选" />
              </div>
              <div v-if="!usageEditingId" class="form-row">
                <label>引用知识</label>
                <textarea v-model="usageFormDraft.knowledge_chunk" rows="2" placeholder="引用的知识点（可选）"></textarea>
              </div>
              <div v-if="!usageEditingId" class="form-row">
                <label>生成内容</label>
                <textarea v-model="usageFormDraft.generated_content" rows="2" placeholder="生成内容摘要（可选）"></textarea>
              </div>
              <div class="form-row">
                <label>反馈</label>
                <textarea v-model="usageFormDraft.feedback" rows="2" placeholder="员工反馈（可选）"></textarea>
              </div>
              <div class="form-row">
                <label>评分 (1-5)</label>
                <input v-model.number="usageFormDraft.quality_score" type="number" min="1" max="5" placeholder="可选" />
              </div>
              <div class="form-actions">
                <button type="button" class="primary-button compact-button" :disabled="usageSaving" @click="saveUsageRecord">
                  {{ usageSaving ? '保存中...' : '保存' }}
                </button>
                <button v-if="usageEditingId" type="button" class="ghost-button compact-button" @click="resetUsageForm">取消</button>
              </div>
            </div>
          </div>

          <!-- 统计 Tab -->
          <div v-if="usageActiveTab === 'stats'" class="structured-tab-panel">
            <p v-if="usageStatsLoading" class="muted-text">加载统计中...</p>
            <p v-if="usageStatsError" class="smoke-error">{{ usageStatsError }}</p>
            <div v-if="!usageStatsLoading && !usageStatsError" class="entity-list">
              <div class="entity-item">
                <div class="entity-item-head">
                  <strong>总记录数</strong>
                  <span class="entity-type-badge">{{ usageStats.total_records }}</span>
                </div>
                <p class="entity-desc"><small>已评分：{{ usageStats.scored_count }} 条，平均分：{{ usageStats.avg_quality_score.toFixed(2) }}</small></p>
              </div>
              <div v-if="Object.keys(usageStats.by_action || {}).length" class="entity-item">
                <div class="entity-item-head"><strong>按动作分布</strong></div>
                <p v-for="(count, action) in usageStats.by_action" :key="action" class="entity-desc">
                  <small>{{ actionTypeLabel(action) }}：{{ count }} 条</small>
                </p>
              </div>
              <div v-if="(usageStats.by_employee || []).length" class="entity-item">
                <div class="entity-item-head"><strong>按员工分布</strong></div>
                <p v-for="emp in usageStats.by_employee" :key="emp.employee_id" class="entity-desc">
                  <small>{{ emp.employee_name }} ({{ emp.employee_id }})：{{ emp.count }} 条</small>
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Task package 17: Agent 优化层 -->
      <div class="knowledge-layer-card">
        <div class="layer-card-head">
          <h4>第五层 · Agent 优化层</h4>
          <span class="layer-status-badge layer-status-implemented">已实现</span>
        </div>
        <p class="layer-card-desc">
          基于员工使用记录自动生成 Agent 优化建议，管理员审核后可应用为配置变更，持续提升 Agent 表现。
        </p>

        <div class="structured-tabs">
          <button type="button" class="tab-button"
            :class="{ 'tab-active': optActiveTab === 'suggestions' }"
            @click="optActiveTab = 'suggestions'">优化建议</button>
          <button type="button" class="tab-button"
            :class="{ 'tab-active': optActiveTab === 'stats' }"
            @click="optActiveTab = 'stats'">统计</button>
          <button type="button" class="tab-button"
            :class="{ 'tab-active': optActiveTab === 'applied' }"
            @click="optActiveTab = 'applied'">已应用变更</button>
          <button type="button" class="tab-button"
            :class="{ 'tab-active': optActiveTab === 'active' }"
            @click="switchOptTab('active')">生效中</button>
        </div>

        <!-- 优化建议 Tab -->
        <div v-if="optActiveTab === 'suggestions'" class="structured-tab-panel">
          <div class="layer-toolbar">
            <button type="button" class="ghost-button" :disabled="optGenerating"
              @click="generateOptSuggestions">
              {{ optGenerating ? '生成中...' : '自动生成建议' }}
            </button>
            <button type="button" class="ghost-button" :disabled="optSuggestionsLoading"
              @click="loadOptSuggestions">刷新列表</button>
            <select v-model="optFilterStatus" @change="loadOptSuggestions" class="filter-select">
              <option value="">全部状态</option>
              <option v-for="s in suggestionStatuses" :key="s.value" :value="s.value">{{ s.label }}</option>
            </select>
            <select v-model="optFilterType" @change="loadOptSuggestions" class="filter-select">
              <option value="">全部类型</option>
              <option v-for="t in suggestionTypes" :key="t.value" :value="t.value">{{ t.label }}</option>
            </select>
            <select v-model="optFilterPriority" @change="loadOptSuggestions" class="filter-select">
              <option value="">全部优先级</option>
              <option v-for="p in priorityLevels" :key="p.value" :value="p.value">{{ p.label }}</option>
            </select>
          </div>

          <p v-if="optGenerateResult" class="muted-text">
            已生成 {{ optGenerateResult.count }} 条新建议。
          </p>
          <p v-if="optGenerateError" class="smoke-error">{{ optGenerateError }}</p>
          <p v-if="optSuggestionsLoading" class="muted-text">加载中...</p>
          <p v-if="optSuggestionsError" class="smoke-error">{{ optSuggestionsError }}</p>

          <div v-if="!optSuggestionsLoading && !optSuggestionsError" class="entity-list">
            <p v-if="optSuggestions.length === 0" class="muted-text">暂无优化建议，点击"自动生成建议"分析使用记录。</p>
            <div v-for="s in optSuggestions" :key="s.id" class="entity-item">
              <div class="entity-item-head">
                <strong>{{ suggestionTypeLabel(s.type) }}</strong>
                <span class="entity-type-badge" :class="suggestionStatusClass(s.status)">{{ suggestionStatusLabel(s.status) }}</span>
                <span class="entity-type-badge" :class="priorityClass(s.priority)">{{ priorityLabel(s.priority) }}</span>
              </div>
              <p class="entity-desc">{{ s.description }}</p>
              <p v-if="s.target_employee" class="entity-desc"><small>目标员工：{{ s.target_employee }}</small></p>
              <p v-if="s.evidence_summary" class="entity-desc"><small>证据：{{ s.evidence_summary }}</small></p>
              <div class="entity-actions">
                <button type="button" class="ghost-button" @click="viewOptDetail(s.id)">详情</button>
                <button v-if="s.status === 'pending'" type="button" class="ghost-button"
                  @click="openOptReview(s)">审核</button>
                <button v-if="s.status === 'approved'" type="button" class="ghost-button"
                  :disabled="optApplyingId === s.id"
                  @click="openOptApply(s)">{{ optApplyingId === s.id ? '应用中...' : '应用' }}</button>
                <button v-if="s.status === 'applied'" type="button" class="ghost-button danger"
                  :disabled="optRevertingId === s.id"
                  @click="openOptRevert(s)">{{ optRevertingId === s.id ? '回滚中...' : '回滚' }}</button>
                <button v-if="s.status === 'pending' || s.status === 'rejected'" type="button"
                  class="ghost-button danger" @click="removeOptSuggestion(s.id)">删除</button>
              </div>
            </div>
          </div>

          <!-- 详情弹层 -->
          <div v-if="optDetailItem" class="opt-detail-panel">
            <div class="opt-detail-head">
              <strong>建议详情</strong>
              <button type="button" class="ghost-button" @click="optDetailItem = null">关闭</button>
            </div>
            <p class="entity-desc"><strong>类型：</strong>{{ suggestionTypeLabel(optDetailItem.type) }}</p>
            <p class="entity-desc"><strong>状态：</strong>{{ suggestionStatusLabel(optDetailItem.status) }}</p>
            <p class="entity-desc"><strong>优先级：</strong>{{ priorityLabel(optDetailItem.priority) }}</p>
            <p class="entity-desc"><strong>描述：</strong>{{ optDetailItem.description }}</p>
            <p v-if="optDetailItem.evidence_summary" class="entity-desc"><strong>证据摘要：</strong>{{ optDetailItem.evidence_summary }}</p>
            <p v-if="optDetailItem.target_employee" class="entity-desc"><strong>目标员工：</strong>{{ optDetailItem.target_employee }}</p>
            <pre v-if="optDetailItem.suggested_config" class="opt-config-block">{{ formatEvidence(optDetailItem.suggested_config) }}</pre>
            <p v-if="optDetailItem.admin_note" class="entity-desc"><strong>管理员备注：</strong>{{ optDetailItem.admin_note }}</p>
            <p v-if="optDetailItem.applied_at" class="entity-desc"><strong>应用时间：</strong>{{ optDetailItem.applied_at }}</p>
          </div>

          <!-- 审核弹层 -->
          <div v-if="optReviewTargetId" class="opt-detail-panel">
            <div class="opt-detail-head">
              <strong>审核建议</strong>
              <button type="button" class="ghost-button" @click="closeOptReview">取消</button>
            </div>
            <div class="opt-form-row">
              <label><input type="radio" v-model="optReviewDraft.decision" value="approved" /> 批准</label>
              <label><input type="radio" v-model="optReviewDraft.decision" value="rejected" /> 拒绝</label>
            </div>
            <textarea v-model="optReviewDraft.admin_note" placeholder="管理员备注（可选）"
              class="opt-textarea" rows="3"></textarea>
            <button type="button" class="ghost-button" :disabled="optReviewingId === optReviewTargetId"
              @click="submitOptReview">{{ optReviewingId === optReviewTargetId ? '提交中...' : '提交审核' }}</button>
          </div>

          <!-- 应用弹层 -->
          <div v-if="optApplyTargetId" class="opt-detail-panel">
            <div class="opt-detail-head">
              <strong>应用优化建议</strong>
              <button type="button" class="ghost-button" @click="closeOptApply">取消</button>
            </div>
            <p class="muted-text">可编辑应用时保存的配置快照（JSON）：</p>
            <textarea v-model="optApplyConfigDraft" class="opt-textarea" rows="8"></textarea>
            <button type="button" class="ghost-button" :disabled="optApplyingId === optApplyTargetId"
              @click="submitOptApply">{{ optApplyingId === optApplyTargetId ? '应用中...' : '确认应用' }}</button>
          </div>

          <!-- 回滚弹层 -->
          <div v-if="optRevertTargetId" class="opt-detail-panel">
            <div class="opt-detail-head">
              <strong>回滚已应用建议</strong>
              <button type="button" class="ghost-button" @click="closeOptRevert">取消</button>
            </div>
            <p class="muted-text">回滚将停用对应的 override，写作流程不再使用该优化配置。</p>
            <textarea v-model="optRevertReasonDraft" placeholder="回滚原因（可选）"
              class="opt-textarea" rows="3"></textarea>
            <button type="button" class="ghost-button danger"
              :disabled="optRevertingId === optRevertTargetId"
              @click="submitOptRevert">{{ optRevertingId === optRevertTargetId ? '回滚中...' : '确认回滚' }}</button>
          </div>
        </div>

        <!-- 统计 Tab -->
        <div v-if="optActiveTab === 'stats'" class="structured-tab-panel">
          <p v-if="optStatsLoading" class="muted-text">加载统计中...</p>
          <p v-if="optStatsError" class="smoke-error">{{ optStatsError }}</p>
          <div v-if="!optStatsLoading && !optStatsError" class="entity-list">
            <div class="entity-item">
              <div class="entity-item-head">
                <strong>总建议数</strong>
                <span class="entity-type-badge">{{ optStats.total_suggestions }}</span>
              </div>
              <p class="entity-desc"><small>已应用变更：{{ optStats.total_applied_changes }} 条</small></p>
            </div>
            <div v-if="Object.keys(optStats.by_status || {}).length" class="entity-item">
              <div class="entity-item-head"><strong>按状态分布</strong></div>
              <p v-for="(count, status) in optStats.by_status" :key="status" class="entity-desc">
                <small>{{ suggestionStatusLabel(status) }}：{{ count }} 条</small>
              </p>
            </div>
            <div v-if="Object.keys(optStats.by_type || {}).length" class="entity-item">
              <div class="entity-item-head"><strong>按类型分布</strong></div>
              <p v-for="(count, type) in optStats.by_type" :key="type" class="entity-desc">
                <small>{{ suggestionTypeLabel(type) }}：{{ count }} 条</small>
              </p>
            </div>
            <div v-if="Object.keys(optStats.by_priority || {}).length" class="entity-item">
              <div class="entity-item-head"><strong>按优先级分布</strong></div>
              <p v-for="(count, priority) in optStats.by_priority" :key="priority" class="entity-desc">
                <small>{{ priorityLabel(priority) }}：{{ count }} 条</small>
              </p>
            </div>
          </div>
        </div>

        <!-- 已应用变更 Tab -->
        <div v-if="optActiveTab === 'applied'" class="structured-tab-panel">
          <button type="button" class="ghost-button" :disabled="optAppliedChangesLoading"
            @click="loadOptAppliedChanges">刷新变更日志</button>
          <p v-if="optAppliedChangesLoading" class="muted-text">加载中...</p>
          <p v-if="optAppliedChangesError" class="smoke-error">{{ optAppliedChangesError }}</p>
          <div v-if="!optAppliedChangesLoading && !optAppliedChangesError" class="entity-list">
            <p v-if="optAppliedChanges.length === 0" class="muted-text">暂无已应用的变更。</p>
            <div v-for="c in optAppliedChanges" :key="c.id" class="entity-item">
              <div class="entity-item-head">
                <strong>{{ suggestionTypeLabel(c.type) }}</strong>
                <span class="entity-type-badge status-applied">已应用</span>
              </div>
              <p class="entity-desc">{{ c.description }}</p>
              <p class="entity-desc"><small>应用时间：{{ c.applied_at }}</small></p>
              <p v-if="c.applied_by" class="entity-desc"><small>操作人：{{ c.applied_by }}</small></p>
            </div>
          </div>
        </div>

        <!-- 生效中 override Tab -->
        <div v-if="optActiveTab === 'active'" class="structured-tab-panel">
          <div class="layer-toolbar">
            <button type="button" class="ghost-button" :disabled="optActiveOverridesLoading"
              @click="loadOptActiveOverrides">刷新生效中列表</button>
            <label class="muted-text">
              <input type="checkbox" v-model="optActiveOverridesAutoMerge" />
              写作时自动合并生效中 override
            </label>
          </div>
          <p v-if="optActiveOverridesLoading" class="muted-text">加载中...</p>
          <p v-if="optActiveOverridesError" class="smoke-error">{{ optActiveOverridesError }}</p>
          <div v-if="!optActiveOverridesLoading && !optActiveOverridesError" class="entity-list">
            <p v-if="optActiveOverrides.length === 0" class="muted-text">暂无生效中的 override。</p>
            <div v-for="ov in optActiveOverrides" :key="ov.override_id" class="entity-item">
              <div class="entity-item-head">
                <strong>{{ suggestionTypeLabel(ov.type) }}</strong>
                <span class="entity-type-badge status-applied">生效中</span>
              </div>
              <p class="entity-desc"><small>Override ID：{{ ov.override_id }}</small></p>
              <p class="entity-desc"><small>建议 ID：{{ ov.suggestion_id }}</small></p>
              <p v-if="ov.target_employee" class="entity-desc"><small>目标员工：{{ ov.target_employee }}</small></p>
              <p class="entity-desc"><small>应用时间：{{ ov.applied_at }}</small></p>
              <details class="entity-desc">
                <summary><small>配置详情</small></summary>
                <pre class="opt-config-pre">{{ JSON.stringify(ov.config, null, 2) }}</pre>
              </details>
            </div>
          </div>
        </div>
      </div>

      <div class="recent-box">
        <span>Recent threads</span>
        <button type="button" class="ghost-button" :disabled="isBusy" @click="refreshList">刷新列表</button>
        <button type="button" class="ghost-button" :disabled="isBusy" @click="loadDemoCase(false)">打开最新演示</button>
        <button type="button" class="ghost-button" :disabled="isBusy" @click="loadDemoCase(true)">重新生成演示</button>
        <div class="provider-smoke-panel" aria-label="Provider smoke test">
          <div class="smoke-head">
            <span>Provider smoke test</span>
            <small>只有点击按钮并确认后才会调用真实模型，可能消耗额度。</small>
          </div>
          <div class="provider-mode-detail" aria-label="普通 workflow 调用状态">
            <div>
              <span>Writer configured</span>
              <strong>{{ providerConfiguredLabel('writer') }}</strong>
            </div>
            <div>
              <span>Image configured</span>
              <strong>{{ providerConfiguredLabel('image') }}</strong>
            </div>
            <div class="wide">
              <span>GUGA_WORKFLOW_REAL_PROVIDER_ENABLED</span>
              <strong>{{ workflowRealProviderEnabledLabel }}</strong>
              <p>{{ workflowModeTechnicalMessage }}</p>
            </div>
            <div class="wide">
              <span>Auditable search / citations</span>
              <strong>{{ auditableSearchLabel }}</strong>
              <p>{{ auditableSearchTechnicalMessage }}</p>
            </div>
          </div>
          <div class="smoke-actions">
            <button type="button" class="ghost-button compact-button" :disabled="isProviderBusy" @click="refreshProviderDiagnostics">
              {{ isCheckingProviders ? '检查中...' : '检查配置' }}
            </button>
            <button type="button" class="ghost-button compact-button" :disabled="isProviderBusy" @click="runProviderSmoke('writer')">
              {{ providerSmokeRunning === 'writer' ? '写稿测试中...' : '运行写稿 smoke test' }}
            </button>
            <button type="button" class="ghost-button compact-button" :disabled="isProviderBusy" @click="runProviderSmoke('image')">
              {{ providerSmokeRunning === 'image' ? '生图测试中...' : '运行生图 smoke test' }}
            </button>
          </div>
          <p v-if="providerSmokeStatus" class="smoke-status">{{ providerSmokeStatus }}</p>
          <p v-if="providerSmokeError" class="smoke-error">{{ providerSmokeError }}</p>
        </div>
        <button
          v-for="item in workflowList"
          :key="item.thread_id"
          type="button"
          :class="['thread-chip', { active: item.thread_id === currentThreadId }]"
          @click="openThread(item.thread_id)"
        >
          {{ item.status }}
        </button>
      </div>
    </section>

    <section class="metrics-band" aria-label="任务摘要">
      <div v-for="metric in metrics" :key="metric.label" class="metric-cell">
        <span>{{ metric.label }}</span>
        <strong>{{ metric.value }}</strong>
        <small>{{ metric.note }}</small>
      </div>
    </section>

    <section class="workbench-layout">
      <aside class="graph-panel" aria-label="LangGraph 阶段">
        <div class="section-heading">
          <span>LangGraph 主线</span>
          <strong>ContentState</strong>
        </div>

        <ol class="stage-list">
          <li v-for="stage in stages" :key="stage.code" :class="['stage-row', stage.state]">
            <span class="stage-code">{{ stage.code }}</span>
            <div>
              <strong>{{ stage.title }}</strong>
              <p>{{ stage.detail }}</p>
            </div>
            <span class="stage-tag">{{ stage.tag }}</span>
          </li>
        </ol>
      </aside>

      <section class="center-panel">
        <div class="section-heading task-heading">
          <span>当前任务</span>
          <strong>{{ status || 'idle' }}</strong>
        </div>

        <section class="topic-board" aria-label="选题评分">
          <header class="panel-header">
            <div>
              <p class="panel-kicker">Topic scoring</p>
              <h2>选题候选与质量信号</h2>
            </div>
            <span class="selected-pill">{{ topicCandidates.length ? `候选 ${topicCandidates.length}` : '等待 start' }}</span>
          </header>

          <div v-if="topicCandidates.length" class="topic-grid">
            <article
              v-for="topic in topicCandidates"
              :key="topic.id"
              :class="['topic-card', { selected: topic.id === selectedTopicId || topic.id === selectedTopic?.id }]"
            >
              <button
                type="button"
                class="topic-select"
                :disabled="!canSelectTopic || isBusy"
                @click="selectedTopicId = topic.id"
              >
                <span class="topic-score">
                  <strong>{{ topic.score || '-' }}</strong>
                  <small>score</small>
                </span>
                <span class="topic-body">
                  <span class="topic-title-line">
                    <strong>{{ topic.title }}</strong>
                    <em>{{ topic.content_type || topic.pillar_id || 'topic' }}</em>
                  </span>
                  <span class="topic-angle">{{ topic.angle }}</span>
                  <span class="score-bars" aria-label="评分拆解">
                    <span
                      v-for="item in scoreBreakdown(topic)"
                      :key="item.name"
                      :style="{ '--width': `${item.value}%` }"
                    >
                      {{ item.name }}
                    </span>
                  </span>
                </span>
              </button>
            </article>
          </div>
          <div v-else class="empty-state">
            <strong>还没有候选题</strong>
            <span>输入方向后点击开始任务，页面会读取真实 start interrupt。</span>
          </div>

          <div class="action-row">
            <button type="button" class="primary-button" :disabled="!canSelectTopic || !selectedTopicId || isBusy" @click="submitTopic">
              确认选题
            </button>
            <span>{{ interruptLabel }}</span>
          </div>
        </section>

        <section class="state-ledger" aria-label="State refs">
          <header class="panel-header compact">
            <div>
              <p class="panel-kicker">State ledger</p>
              <h2>Artifact refs / quality report</h2>
            </div>
          </header>

          <div v-if="stateRefs.length" class="ref-table">
            <div v-for="item in stateRefs" :key="item.key" class="ref-row">
              <span>{{ item.key }}</span>
              <code>{{ item.value }}</code>
              <button
                type="button"
                class="small-button"
                :disabled="artifactLoading && selectedArtifactRef === item.value"
                @click="openArtifact(item)"
              >
                查看
              </button>
            </div>
          </div>
          <div v-else class="empty-state slim">
            <strong>等待 artifact 写入</strong>
            <span>选题后会生成 research bundle、主稿、平台草稿和质量报告引用。</span>
          </div>
        </section>

        <section class="review-board" aria-label="人工中断">
          <article v-for="interrupt in interruptCards" :key="interrupt.title" class="review-panel">
            <span :class="['interrupt-dot', interrupt.status]"></span>
            <div>
              <h3>{{ interrupt.title }}</h3>
              <p>{{ interrupt.copy }}</p>
              <small>{{ interrupt.state }}</small>
            </div>
          </article>
        </section>
      </section>

      <aside class="right-rail" aria-label="模型与发布包">
        <section class="rail-section review-actions">
          <div class="section-heading">
            <span>人工审核</span>
            <strong>{{ reviewHeading }}</strong>
          </div>

          <textarea
            v-model.trim="feedback"
            :disabled="!canReview || isBusy"
            rows="4"
            placeholder="修改意见，可留空"
          ></textarea>

          <div class="review-buttons">
            <button type="button" class="primary-button" :disabled="!canReview || isBusy" @click="submitReview('approve')">
              {{ approveLabel }}
            </button>
            <button type="button" class="ghost-button" :disabled="!canReview || isBusy" @click="submitReview('request_changes')">
              驳回修改
            </button>
            <button type="button" class="danger-button" :disabled="!canReview || isBusy" @click="submitReview('reject')">
              拒绝
            </button>
          </div>
        </section>

        <section class="rail-section">
          <div class="section-heading">
            <span>模型路由</span>
            <strong>safe fallback</strong>
          </div>

          <div class="provider-list">
            <div v-for="provider in providers" :key="provider.name" class="provider-row">
              <span :class="['provider-light', provider.status]"></span>
              <div>
                <strong>{{ provider.name }}</strong>
                <p>{{ provider.note }}</p>
              </div>
            </div>
          </div>

          <div class="smoke-result-list" aria-label="最近 provider smoke test">
            <div class="section-heading inline-heading">
              <span>最近测试</span>
              <strong>{{ providerSmokeResults.length ? providerSmokeResults.length : 'none' }}</strong>
            </div>
            <div v-if="providerSmokeResults.length" class="smoke-result-items">
              <article v-for="result in providerSmokeResults.slice(0, 3)" :key="result.id || result.artifact_ref" class="smoke-result-card">
                <div>
                  <span :class="['provider-light', smokeResultTone(result)]"></span>
                  <strong>{{ smokeProviderLabel(result.provider) }} · {{ result.status }}</strong>
                </div>
                <p>{{ smokeResultSummary(result) }}</p>
                <p v-if="smokeResultDetails(result)" class="smoke-result-detail">{{ smokeResultDetails(result) }}</p>
                <code v-if="result.artifact_ref">{{ result.artifact_ref }}</code>
              </article>
            </div>
            <p v-else class="smoke-empty">还没有运行过 smoke test。检查配置不会消耗额度。</p>
          </div>
        </section>

        <section class="rail-section">
          <div class="section-heading">
            <span>质量闸门</span>
            <strong>{{ prePublishGate?.status || qualitySummary.status || 'pending' }}</strong>
          </div>

          <ul class="quality-list">
            <li v-for="gate in qualityRows" :key="gate.name">
              <span>{{ gate.name }}</span>
              <strong>{{ gate.result }}</strong>
            </li>
          </ul>
        </section>

        <section class="rail-section artifact-viewer" aria-label="Artifact viewer">
          <div class="section-heading">
            <span>Artifact 查看</span>
            <strong>{{ artifactStatusLabel }} · {{ editorStatusLabel }}</strong>
          </div>

          <div v-if="selectedArtifact" class="artifact-toolbar">
            <button
              v-if="!artifactEditMode"
              type="button"
              class="small-button"
              :disabled="!editableArtifact"
              @click="beginArtifactEdit"
            >
              编辑
            </button>
            <button
              v-if="artifactEditMode"
              type="button"
              class="primary-button compact-button"
              :disabled="isSavingArtifact || !hasUnsavedChanges"
              @click="saveArtifactEdit"
            >
              {{ isSavingArtifact ? '保存中...' : '保存' }}
            </button>
            <button
              v-if="artifactEditMode"
              type="button"
              class="ghost-button compact-button"
              :disabled="isSavingArtifact"
              @click="cancelArtifactEdit"
            >
              取消
            </button>
            <button
              type="button"
              class="ghost-button compact-button"
              :disabled="!currentThreadId || isRebuildingPackage || (!currentArtifactNeedsPackageRebuild && !packageRebuildRecommended)"
              @click="rebuildCurrentPackage"
            >
              {{ isRebuildingPackage ? '重建中...' : '重建发布包' }}
            </button>
          </div>

          <div v-if="hasUnsavedChanges" class="edit-state-banner dirty">未保存修改</div>
          <div v-else-if="saveStatus" class="edit-state-banner saved">{{ saveStatus }}</div>
          <div v-else-if="rebuildStatus" class="edit-state-banner saved">{{ rebuildStatus }}</div>
          <div v-if="packageRebuildRecommended" class="edit-state-banner review">已修改正文或平台草稿，建议重建发布包。</div>

          <div v-if="selectedArtifact && editableArtifact" class="governance-controls">
            <label>
              <span>修改原因 / 备注</span>
              <input
                v-model.trim="artifactChangeReason"
                type="text"
                placeholder="例如：人工精修开头、事实风险回滚、发布前整理"
              />
            </label>
            <label>
              <span>版本标签</span>
              <select v-model="artifactVersionLabel">
                <option value="">不打标签</option>
                <option v-for="label in versionLabelPresets" :key="label" :value="label">{{ label }}</option>
              </select>
            </label>
          </div>

          <div v-if="artifactError" class="artifact-error" role="status">
            <strong>读取失败</strong>
            <p>{{ artifactError }}</p>
          </div>

          <div v-if="saveError" class="artifact-error" role="status">
            <strong>保存失败</strong>
            <p>{{ saveError }}</p>
          </div>

          <div v-else-if="artifactLoading" class="empty-state slim">
            <strong>正在读取 artifact</strong>
            <span>{{ selectedArtifactRef }}</span>
          </div>

          <div v-else-if="selectedArtifact" class="artifact-content">
            <div class="artifact-meta">
              <span>{{ selectedArtifactKey || selectedArtifact.kind }}</span>
              <strong>{{ selectedArtifact.filename }}</strong>
              <code>{{ selectedArtifact.ref }}</code>
            </div>

            <div v-if="artifactProviderRows.length" class="artifact-provider-meta">
              <div v-for="row in artifactProviderRows" :key="row[0]">
                <span>{{ row[0] }}</span>
                <strong>{{ row[1] }}</strong>
              </div>
            </div>

            <div v-if="artifactEditMode" class="artifact-editor">
              <textarea
                v-model="editBuffer"
                :class="['artifact-edit-area', selectedArtifact.extension === '.json' ? 'json' : 'markdown']"
                spellcheck="false"
              ></textarea>
              <small>{{ selectedArtifact.extension === '.json' ? '保存前会校验 JSON.parse，后端会再次校验。' : 'Markdown / text 原文编辑，保存前会自动创建 .history 备份。' }}</small>
            </div>

            <div v-else-if="artifactViewKind === 'research_bundle' && researchBundleData" class="research-artifact">
              <div class="research-artifact-head">
                <span>Research bundle</span>
                <strong>{{ researchBundleData.input_summary?.preview || '资料整理结果' }}</strong>
              </div>
              <div class="research-summary-grid">
                <div v-for="item in researchSourceStats" :key="item.label">
                  <span>{{ item.label }}</span>
                  <strong>{{ item.value }}</strong>
                </div>
              </div>
              <div v-if="claimReviewError" class="artifact-error">
                <strong>Claim 状态保存失败</strong>
                <p>{{ claimReviewError }}</p>
              </div>
              <div v-if="claimReviewStatus" class="edit-state-banner saved">{{ claimReviewStatus }}</div>

              <section v-if="researchUrlSources.length" class="research-section">
                <h3>来源摘要</h3>
                <article v-for="source in researchUrlSources" :key="source.source_ref">
                  <span>{{ source.source_ref }} · {{ source.status }}</span>
                  <strong>{{ source.title || source.url }}</strong>
                  <p>{{ source.description || source.text_excerpt }}</p>
                  <code>{{ source.url }}</code>
                </article>
              </section>

              <section v-if="researchPastedSegments.length" class="research-section">
                <h3>用户粘贴资料</h3>
                <article v-for="segment in researchPastedSegments" :key="segment.source_ref">
                  <span>{{ segment.source_label }} · {{ segment.char_count }} 字</span>
                  <p>{{ segment.text_excerpt || segment.text }}</p>
                </article>
              </section>

              <section v-if="researchClaimReviewRows.length" class="research-section claim-governance">
                <h3>Claim 审核</h3>
                <p class="claim-governance-note">
                  每条事实都能逐条确认、标记有争议或移除。来源可信度只做提示，不代表系统已经绝对确认真假。
                </p>
                <article v-for="claim in researchClaimReviewRows" :key="claim.claim_id" class="claim-review-row">
                  <div class="claim-review-main">
                    <span>
                      {{ claimReviewStatusLabel(claim.review_status) }} · {{ evidenceStatusLabel(claim.evidence_status) }} ·
                      {{ sourceTypeLabel(claim.source_type) }} · {{ credibilityLabel(claim.credibility_level) }}
                    </span>
                    <strong>{{ claim.claim }}</strong>
                    <p>{{ claim.why_needs_verification }}</p>
                    <small>
                      来源：{{ claim.source_label || claim.source_ref }}
                      <template v-if="claim.reviewer"> · 审核人：{{ claim.reviewer }}</template>
                      <template v-if="claim.reviewed_at"> · {{ new Date(claim.reviewed_at).toLocaleString() }}</template>
                    </small>
                  </div>
                  <div v-if="claimReviewDrafts[claim.claim_id]" class="claim-review-controls">
                    <label>
                      状态
                      <select v-model="claimReviewDrafts[claim.claim_id].status">
                        <option value="pending">待确认</option>
                        <option value="confirmed">已确认</option>
                        <option value="disputed">有争议</option>
                        <option value="removed">已移除</option>
                      </select>
                    </label>
                    <label>
                      备注
                      <textarea
                        v-model="claimReviewDrafts[claim.claim_id].note"
                        rows="2"
                        placeholder="例如：已核对官方文档，或需要继续找原始来源"
                      ></textarea>
                    </label>
                    <label v-if="claimReviewDrafts[claim.claim_id].status === 'removed'">
                      移除原因
                      <textarea
                        v-model="claimReviewDrafts[claim.claim_id].removedReason"
                        rows="2"
                        placeholder="例如：夸大、无来源、和现有材料冲突"
                      ></textarea>
                    </label>
                    <button
                      type="button"
                      class="primary-button claim-review-save"
                      :disabled="claimSavingKey === claim.claim_id"
                      @click="saveClaimReview(claim)"
                    >
                      {{ claimSavingKey === claim.claim_id ? '保存中...' : '保存状态' }}
                    </button>
                  </div>
                </article>
              </section>

              <section v-if="researchFetchFailures.length" class="research-section danger">
                <h3>抓取失败</h3>
                <article v-for="failure in researchFetchFailures" :key="failure.source_ref">
                  <span>{{ failure.source_ref }}</span>
                  <p>{{ failure.reason }}</p>
                  <code>{{ failure.url }}</code>
                </article>
              </section>
            </div>

              <section v-if="researchKnowledgeHits.length" class="research-section knowledge-hits-section">
                <h3>私有知识库命中</h3>
                <p class="knowledge-hits-note">以下命中资料会进入后续内容生产上下文（research_bundle 的 knowledge_hits 字段）。</p>
                <article v-for="hit in researchKnowledgeHits" :key="hit.chunk_id" class="knowledge-hit-row">
                  <div class="knowledge-hit-head">
                    <div class="knowledge-hit-title-group">
                      <span v-if="hit.document_category" class="knowledge-category-tag">{{ hit.document_category }}</span>
                      <strong>{{ hit.document_title }}</strong>
                    </div>
                    <span class="knowledge-hit-score">{{ (hit.score || 0).toFixed(2) }}</span>
                  </div>
                  <p class="knowledge-hit-text">{{ hit.chunk_text }}</p>
                  <div class="knowledge-hit-meta">
                    <span v-for="term in (hit.matched_terms || [])" :key="term" class="knowledge-tag">{{ term }}</span>
                    <span v-for="tag in (hit.document_tags || [])" :key="'dt-' + tag" class="knowledge-doc-tag">{{ tag }}</span>
                    <small v-if="hit.reason">{{ hit.reason }}</small>
                  </div>
                </article>
              </section>
              <section v-else-if="researchBundleData && !researchKnowledgeHits.length" class="research-section knowledge-hits-section knowledge-hits-empty">
                <h3>私有知识库命中</h3>
                <p class="knowledge-hits-note">本次任务未命中私有知识库资料。可在 Content Ops 工作台导入资料后重试。</p>
              </section>

            <div v-else-if="['article', 'research_bundle', 'platform_draft'].includes(artifactViewKind)" class="article-preview">
              <div
                v-for="(block, index) in artifactMarkdownBlocks"
                :key="`${block.type}-${index}`"
                :class="['article-block', block.type]"
              >
                {{ block.text }}
              </div>
            </div>

            <div v-else-if="artifactViewKind === 'quality_report'" class="quality-artifact">
              <div class="quality-badge-grid">
                <div v-for="card in qualityArtifactCards" :key="card.label" :class="['quality-badge', card.tone]">
                  <span>{{ card.label }}</span>
                  <strong>{{ card.value }}</strong>
                </div>
              </div>
              <section v-if="hasPrePublishGate" class="pre-publish-detail">
                <div class="pre-publish-detail-head">
                  <span>pre_publish_gate</span>
                  <strong>{{ prePublishGate.status || 'pending' }}</strong>
                </div>
                <div class="gate-detail-grid">
                  <div v-for="item in prePublishGateDetailRows" :key="item.label">
                    <span>{{ item.label }}</span>
                    <strong>{{ item.value }}</strong>
                  </div>
                </div>
                <section v-if="prePublishGateReasonRows.length" class="gate-reason-list">
                  <h3>reasons</h3>
                  <div v-for="row in prePublishGateReasonRows" :key="`${row.type}-${row.text}`" :class="['gate-reason', row.type]">
                    <span>{{ row.type }}</span>
                    <p>{{ row.text }}</p>
                  </div>
                </section>
                <section v-if="prePublishGateClaimGroups.length" class="gate-claim-groups">
                  <h3>blocked / warning claims</h3>
                  <article v-for="group in prePublishGateClaimGroups" :key="group.key" :class="['gate-claim-group', group.tone]">
                    <span>{{ group.label }}</span>
                    <div v-for="claim in group.items" :key="claim.key" class="gate-claim-row">
                      <strong>{{ claim.title }}</strong>
                      <p v-if="claim.note">{{ claim.note }}</p>
                      <code v-if="claim.meta">{{ claim.meta }}</code>
                    </div>
                  </article>
                </section>
              </section>
              <pre class="artifact-pre">{{ artifactRawText }}</pre>
            </div>

            <div v-else-if="artifactViewKind === 'visual_plan'" class="visual-plan-list">
              <article v-for="plan in visualPlanItems" :key="`${plan.platform}-${plan.cover_style}`" class="visual-plan-card">
                <span>{{ plan.platform }} / {{ plan.aspect_ratio }}</span>
                <strong>{{ plan.cover_style }}</strong>
                <p>{{ plan.title_text }}</p>
                <p v-if="plan.text_pack">text pack: {{ visualPlanTextPack(plan.text_pack) }}</p>
                <p v-if="plan.last_feedback">feedback: {{ plan.last_feedback }}</p>
                <p v-if="plan.revision_history?.length">revision: {{ plan.revision_history.length }} prompt update(s)</p>
                <p v-if="plan.generated_assets?.length">generated assets: {{ plan.generated_assets.length }}</p>
                <pre>{{ plan.prompt }}</pre>
              </article>
              <section v-if="visualPlanGeneratedAssets.length" class="visual-plan-card">
                <span>generated_assets</span>
                <strong>cover revision assets</strong>
                <p v-for="asset in visualPlanGeneratedAssets" :key="`${asset.platform}-${asset.response_id || asset.file_path || asset.static_url}`">
                  {{ asset.platform }} / {{ asset.status }} / {{ asset.model || asset.provider }} / {{ asset.response_id || asset.static_url }}
                </p>
              </section>
              <pre v-if="!visualPlanItems.length" class="artifact-pre">{{ artifactJsonText }}</pre>
            </div>

            <div v-else-if="artifactViewKind === 'publish_package'" class="publish-artifact">
              <div class="publish-groups">
                <section v-if="hasPrePublishGate" class="publish-group pre-publish-detail">
                  <div class="pre-publish-detail-head">
                    <span>pre_publish_gate</span>
                    <strong>{{ prePublishGate.status || 'pending' }}</strong>
                  </div>
                  <div class="gate-detail-grid">
                    <div v-for="item in prePublishGateDetailRows" :key="`package-${item.label}`">
                      <span>{{ item.label }}</span>
                      <strong>{{ item.value }}</strong>
                    </div>
                  </div>
                  <section v-if="prePublishGateReasonRows.length" class="gate-reason-list">
                    <h3>reasons</h3>
                    <div v-for="row in prePublishGateReasonRows" :key="`package-${row.type}-${row.text}`" :class="['gate-reason', row.type]">
                      <span>{{ row.type }}</span>
                      <p>{{ row.text }}</p>
                    </div>
                  </section>
                  <section v-if="prePublishGateClaimGroups.length" class="gate-claim-groups">
                    <h3>blocked / warning claims</h3>
                    <article v-for="group in prePublishGateClaimGroups" :key="`package-${group.key}`" :class="['gate-claim-group', group.tone]">
                      <span>{{ group.label }}</span>
                      <div v-for="claim in group.items" :key="claim.key" class="gate-claim-row">
                        <strong>{{ claim.title }}</strong>
                        <p v-if="claim.note">{{ claim.note }}</p>
                        <code v-if="claim.meta">{{ claim.meta }}</code>
                      </div>
                    </article>
                  </section>
                </section>

                <section v-for="group in publishPlatformGroups" :key="group.label" class="publish-group">
                  <h3>{{ group.label }}</h3>
                  <div v-if="group.rows.length" class="publish-rows">
                    <div v-for="row in group.rows" :key="`${group.label}-${row.label}-${row.value}`">
                      <span>{{ row.label }}</span>
                      <code>{{ row.value }}</code>
                    </div>
                  </div>
                  <p v-else>未生成</p>
                </section>

                <section class="publish-group">
                  <h3>metadata</h3>
                  <div class="publish-rows">
                    <div v-for="row in publishMetadataRows" :key="row[0]">
                      <span>{{ row[0] }}</span>
                      <code>{{ row[1] }}</code>
                    </div>
                  </div>
                </section>

                <section class="publish-group">
                  <h3>assets</h3>
                  <div v-if="publishAssets.length" class="publish-rows">
                    <div v-for="asset in publishAssets" :key="`${asset.label}-${asset.value}`">
                      <span>{{ asset.label }}</span>
                      <code>{{ asset.value }}</code>
                    </div>
                  </div>
                  <p v-else>未生成图片资产</p>
                </section>
              </div>
            </div>

            <div v-else-if="artifactViewKind === 'image'" class="image-artifact">
              <img v-if="selectedArtifact.static_url" :src="selectedArtifact.static_url" alt="Artifact preview" />
              <p v-else>图片文件在 artifact root 内，但当前只返回文件 metadata，没有可用静态 URL。</p>
            </div>

            <pre v-else class="artifact-pre">{{ artifactJsonText || artifactRawText || 'Binary artifact: metadata only' }}</pre>

            <section class="history-panel" aria-label="Artifact history">
              <div class="history-header">
                <div>
                  <span>历史版本</span>
                  <strong>{{ artifactHistory.length }} snapshots</strong>
                </div>
                <button type="button" class="ghost-button compact-button" :disabled="artifactHistoryLoading" @click="refreshArtifactHistory">
                  刷新
                </button>
              </div>

              <div v-if="artifactHistoryError" class="artifact-error">
                <strong>历史读取失败</strong>
                <p>{{ artifactHistoryError }}</p>
              </div>

              <div v-else-if="artifactHistoryLoading" class="empty-state slim">
                <strong>正在读取历史版本</strong>
                <span>{{ selectedArtifact.ref }}</span>
              </div>

              <div v-else-if="artifactHistory.length" class="history-layout">
                <div class="history-list">
                  <button
                    v-for="item in artifactHistory"
                    :key="item.version"
                    type="button"
                    :class="['history-item', { active: item.version === selectedHistoryVersion }]"
                    @click="selectHistoryVersion(item.version)"
                  >
                    <strong>{{ item.filename }}</strong>
                    <em v-if="item.version_label">{{ item.version_label }}</em>
                    <span>{{ new Date(item.created_at).toLocaleString() }} · {{ formatBytes(item.size_bytes) }}</span>
                    <span v-if="item.label_note">备注：{{ item.label_note }}</span>
                    <small>{{ item.preview_text || item.sha256 }}</small>
                  </button>
                </div>

                <div class="history-detail">
                  <section class="version-governance" aria-label="Version governance">
                    <div class="history-header compact-history-header">
                      <div>
                        <span>版本治理</span>
                        <strong>标签 / 双版本 diff</strong>
                      </div>
                    </div>

                    <div v-if="selectedHistoryVersion" class="label-row">
                      <input
                        v-model.trim="labelDraft"
                        type="text"
                        placeholder="给当前选中的版本打标签"
                      />
                      <button
                        type="button"
                        class="ghost-button compact-button"
                        :disabled="isLabelingVersion || !labelDraft"
                        @click="saveSelectedVersionLabel"
                      >
                        {{ isLabelingVersion ? '标记中...' : '保存标签' }}
                      </button>
                    </div>
                    <small v-if="labelStatus" class="inline-status">{{ labelStatus }}</small>
                    <small v-if="labelError" class="inline-error">{{ labelError }}</small>

                    <div class="pair-diff-controls">
                      <select v-model="pairDiffBeforeVersion">
                        <option value="">选择旧版本</option>
                        <option v-for="option in versionOptions" :key="`before-${option.version}`" :value="option.version">
                          {{ option.label }}
                        </option>
                      </select>
                      <select v-model="pairDiffAfterVersion">
                        <option value="">选择新版本</option>
                        <option v-for="option in versionOptions" :key="`after-${option.version}`" :value="option.version">
                          {{ option.label }}
                        </option>
                      </select>
                      <button
                        type="button"
                        class="small-button"
                        :disabled="isPairDiffLoading || !pairDiffBeforeVersion || !pairDiffAfterVersion"
                        @click="loadPairDiff"
                      >
                        {{ isPairDiffLoading ? '对比中...' : '对比两个版本' }}
                      </button>
                    </div>

                    <small v-if="pairDiffError" class="inline-error">{{ pairDiffError }}</small>
                    <div v-if="pairDiffResult" class="pair-diff-box">
                      <div class="history-actions">
                        <span>{{ pairDiffResult.changed_lines_count || 0 }} changed lines</span>
                        <span>{{ pairDiffResult.before_label || '旧版本' }} -> {{ pairDiffResult.after_label || '新版本' }}</span>
                      </div>
                      <div class="diff-view pair">
                        <div v-for="(line, index) in pairDiffLines" :key="`pair-${index}-${line.text}`" :class="['diff-line', line.tone]">
                          {{ line.text }}
                        </div>
                      </div>
                    </div>
                  </section>

                  <div v-if="selectedHistoryError" class="artifact-error">
                    <strong>版本读取失败</strong>
                    <p>{{ selectedHistoryError }}</p>
                  </div>

                  <div v-else-if="selectedHistoryLoading" class="empty-state slim">
                    <strong>正在生成 diff</strong>
                    <span>{{ selectedHistoryVersion }}</span>
                  </div>

                  <div v-else-if="selectedHistoryArtifact" class="history-version-view">
                    <div class="history-actions">
                      <span>{{ selectedHistoryDiff?.changed_lines_count || 0 }} changed lines</span>
                      <button
                        type="button"
                        class="danger-button compact-button"
                        :disabled="isRollingBack"
                        @click="rollbackSelectedHistory"
                      >
                        {{ isRollingBack ? '回滚中...' : '回滚到此版本' }}
                      </button>
                    </div>
                    <pre class="history-preview">{{ selectedHistoryRawText }}</pre>
                    <div class="diff-view">
                      <div v-for="(line, index) in diffLines" :key="`${index}-${line.text}`" :class="['diff-line', line.tone]">
                        {{ line.text }}
                      </div>
                    </div>
                  </div>

                  <div v-else class="empty-state slim">
                    <strong>选择一个历史快照</strong>
                    <span>可预览内容、查看 diff，并回滚。</span>
                  </div>
                </div>
              </div>

              <div v-else class="empty-state slim">
                <strong>暂无历史快照</strong>
                <span>保存 artifact 后会在 .history 中创建可审计备份。</span>
              </div>
            </section>

            <section class="audit-panel" aria-label="Artifact audit timeline">
              <div class="history-header">
                <div>
                  <span>审计时间线</span>
                  <strong>{{ artifactAudit.length }} records</strong>
                </div>
                <button type="button" class="ghost-button compact-button" :disabled="artifactAuditLoading" @click="refreshArtifactAudit">
                  刷新
                </button>
              </div>

              <div v-if="artifactAuditError" class="artifact-error">
                <strong>审计读取失败</strong>
                <p>{{ artifactAuditError }}</p>
              </div>
              <div v-else-if="artifactAuditLoading" class="empty-state slim">
                <strong>正在读取审计日志</strong>
                <span>{{ selectedArtifact.ref }}</span>
              </div>
              <ol v-else-if="artifactAudit.length" class="audit-list">
                <li v-for="entry in artifactAudit" :key="entry.id" class="audit-item">
                  <div>
                    <strong>{{ auditOperationLabel(entry.operation_type) }}</strong>
                    <span>{{ entry.actor_name || entry.actor_id || 'local user' }} · {{ formatDateTime(entry.created_at) }}</span>
                  </div>
                  <p>{{ auditEntrySummary(entry) }}</p>
                  <small>
                    {{ shortVersion(entry.old_version) || 'none' }} -> {{ shortVersion(entry.new_version) || 'none' }}
                    <template v-if="entry.version_label"> · {{ entry.version_label }}</template>
                  </small>
                </li>
              </ol>
              <div v-else class="empty-state slim">
                <strong>暂无审计记录</strong>
                <span>保存、回滚、重建发布包或打标签后会写入本地 .audit 日志。</span>
              </div>
            </section>
          </div>

          <div v-else class="empty-state slim">
            <strong>选择一个 artifact ref</strong>
            <span>点击 State ledger 里的“查看”读取正文、报告或发布包。</span>
          </div>
        </section>

        <section class="rail-section visual-route">
          <div class="section-heading">
            <span>视觉计划</span>
            <strong>{{ refs.visual_plan_ref ? 'ready' : 'pending' }}</strong>
          </div>

          <div v-if="generatedAssets.length" class="asset-list">
            <div v-for="asset in generatedAssets" :key="`${asset.platform}-${asset.cover_style}`" class="asset-row">
              <strong>{{ asset.platform }} / {{ asset.cover_style }}</strong>
              <span>{{ asset.status }} · {{ asset.reason || asset.image_url || 'asset recorded' }}</span>
            </div>
          </div>
          <div v-else class="visual-choice">
            <span>等待内容审核通过</span>
            <strong>social_high_click / premium_infographic</strong>
            <p>后端会按平台与内容类型路由；未配置生图 provider 时返回 skipped asset。</p>
          </div>
        </section>

        <section class="rail-section">
          <div class="section-heading">
            <span>发布包预览</span>
            <strong>{{ refs.publish_package_ref ? 'local package' : 'pending' }}</strong>
          </div>

          <div v-if="publishPackageItems.length" class="package-list">
            <span v-for="item in publishPackageItems" :key="item">{{ item }}</span>
          </div>
          <div v-else class="empty-state slim">
            <strong>还没有发布包</strong>
            <span>内容审核通过后会生成 publish_package_ref。</span>
          </div>
        </section>
      </aside>
    </section>
  </main>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import {
  getGugaArtifact,
  getGugaArtifactAudit,
  getGugaArtifactClaims,
  getGugaArtifactDiff,
  getGugaArtifactHistory,
  getGugaArtifactHistoryVersion,
  getGugaArtifactVersionDiff,
  getGugaWorkflowState,
  getGugaProviderStatus,
  getLatestGugaDemoWorkflow,
  labelGugaArtifactVersion,
  listGugaWorkflows,
  listGugaProviderSmokeTests,
  recommendKnowledge,
  fetchKnowledgeLayers,
  fetchEntities,
  createEntity,
  updateEntity,
  deleteEntity,
  fetchRelationships,
  createRelationship,
  deleteRelationship,
  fetchUsageRecords,
  createUsageRecord,
  fetchUsageStats,
  updateUsageRecord,
  deleteUsageRecord,
  generateOptimizationSuggestions,
  fetchOptimizationSuggestions,
  fetchOptimizationStats,
  getOptimizationSuggestion,
  reviewOptimizationSuggestion,
  applyOptimizationSuggestion,
  revertOptimizationSuggestion,
  fetchActiveOverrides,
  deleteOptimizationSuggestion,
  fetchAppliedChanges,
  rebuildGugaPackage,
  rollbackGugaArtifact,
  runGugaProviderSmokeTest,
  resumeGugaWorkflow,
  saveGugaArtifact,
  saveGugaClaimReview,
  seedGugaDemoWorkflow,
  startGugaWorkflow
} from './api'

const topicDirection = ref('AI 内容工作流怎么做成可复用发布包')
const currentThreadId = ref('')
const currentTaskId = ref('')
const status = ref('')
const topicCandidates = ref([])
const selectedTopicId = ref('')
const selectedTopic = ref({})
const interruptInfo = ref(null)
const isCompleted = ref(false)
const isStarting = ref(false)
const isLoadingDemo = ref(false)
const isLoading = ref(false)
const apiError = ref('')
const feedback = ref('')
const workflowList = ref([])
const qualitySummary = ref({})
const workflowPrePublishGate = ref({})
const providerStatus = ref({})
const providerConfigStatus = ref({})
const providerSmokeResults = ref([])
const providerSmokeStatus = ref('')
const providerSmokeError = ref('')
const providerSmokeRunning = ref('')
const isCheckingProviders = ref(false)
const generatedAssets = ref([])
const publishTargets = ref([])
const reviewDecision = ref({})
const errors = ref([])
const selectedArtifact = ref(null)
const selectedArtifactKey = ref('')
const selectedArtifactRef = ref('')
const artifactLoading = ref(false)
const artifactError = ref('')
const artifactEditMode = ref(false)
const editBuffer = ref('')
const saveError = ref('')
const saveStatus = ref('')
const lastSavedAt = ref('')
const isSavingArtifact = ref(false)
const isRebuildingPackage = ref(false)
const rebuildStatus = ref('')
const localDirtyRefs = ref(new Set())
const artifactHistory = ref([])
const artifactHistoryLoading = ref(false)

// Task package 10: 推荐资料 / 用户勾选
const knowledgeRecommendations = ref([])
const knowledgeRecommendLoading = ref(false)
const knowledgeRecommendError = ref('')
const selectedKnowledgeHitIds = ref(new Set())
const useKnowledge = ref(true)

// Task package 14: 五层知识系统概览
const knowledgeLayers = ref([])
const knowledgeLayersLoading = ref(false)
const knowledgeLayersError = ref('')
const knowledgeLayersExpanded = ref(false)

// Task package 15: 结构化知识（实体/关系）
const structuredEntities = ref([])
const structuredRelationships = ref([])
const structuredEntitiesLoading = ref(false)
const structuredEntitiesError = ref('')
const structuredRelationshipsLoading = ref(false)
const structuredRelationshipsError = ref('')
const structuredActiveTab = ref('entities') // 'entities' | 'relationships'
const entityFormDraft = reactive({ name: '', entity_type: '', description: '', aliases: '' })
const entityEditingId = ref(null)
const entitySaving = ref(false)
const entityFormError = ref('')
const relationshipFormDraft = reactive({ source_entity_id: '', relation_type: '', target_entity_id: '', description: '' })
const relationshipSaving = ref(false)
const relationshipFormError = ref('')

// Task package 16: 员工使用记录层
const usageRecords = ref([])
const usageRecordsLoading = ref(false)
const usageRecordsError = ref('')
const usageActiveTab = ref('records') // 'records' | 'stats'
const usageFilterAction = ref('')
const usageFilterEmployeeId = ref('')
const usageFormDraft = reactive({
  employee_id: '',
  employee_name: '',
  action: '',
  document_id: '',
  knowledge_chunk: '',
  generated_content: '',
  feedback: '',
  quality_score: null,
})
const usageEditingId = ref(null)
const usageSaving = ref(false)
const usageFormError = ref('')
const usageStats = ref({ total_records: 0, by_action: {}, by_employee: [], avg_quality_score: 0, scored_count: 0 })
const usageStatsLoading = ref(false)
const usageStatsError = ref('')

// Task package 17: Agent 优化层
const optSuggestions = ref([])
const optSuggestionsLoading = ref(false)
const optSuggestionsError = ref('')
const optStats = ref({ total_suggestions: 0, total_applied_changes: 0, by_status: {}, by_type: {}, by_priority: {} })
const optStatsLoading = ref(false)
const optStatsError = ref('')
const optAppliedChanges = ref([])
const optAppliedChangesLoading = ref(false)
const optAppliedChangesError = ref('')
const optFilterStatus = ref('') // '' | pending | approved | rejected | applied
const optFilterType = ref('')
const optFilterPriority = ref('')
const optGenerating = ref(false)
const optGenerateError = ref('')
const optGenerateResult = ref(null) // { count, generated }
const optReviewingId = ref('')
const optApplyingId = ref('')
const optReviewDraft = reactive({ decision: '', admin_note: '' })
const optReviewTargetId = ref('')
const optApplyConfigDraft = ref('')
const optApplyTargetId = ref('')
const optRevertingId = ref('')
const optRevertTargetId = ref('')
const optRevertReasonDraft = ref('')
const optActiveOverrides = ref([])
const optActiveOverridesLoading = ref(false)
const optActiveOverridesError = ref('')
const optActiveOverridesAutoMerge = ref(true)
const optDetailItem = ref(null)
const optDetailLoading = ref(false)
const optDetailError = ref('')
const optActiveTab = ref('suggestions') // 'suggestions' | 'stats' | 'applied' | 'active'

const suggestionTypes = [
  { value: 'prompt_refinement', label: 'Prompt 精炼' },
  { value: 'retrieval_strategy', label: '检索策略调整' },
  { value: 'knowledge_gap', label: '知识缺口补充' },
  { value: 'workflow_adjustment', label: '工作流调整' },
  { value: 'tool_configuration', label: '工具配置优化' },
]

const priorityLevels = [
  { value: 'high', label: '高' },
  { value: 'medium', label: '中' },
  { value: 'low', label: '低' },
]

const suggestionStatuses = [
  { value: 'pending', label: '待审核' },
  { value: 'approved', label: '已批准' },
  { value: 'rejected', label: '已拒绝' },
  { value: 'applied', label: '已应用' },
]

function suggestionTypeLabel(value) {
  const found = suggestionTypes.find((t) => t.value === value)
  return found ? found.label : value
}

function priorityLabel(value) {
  const found = priorityLevels.find((p) => p.value === value)
  return found ? found.label : value
}

function suggestionStatusLabel(value) {
  const found = suggestionStatuses.find((s) => s.value === value)
  return found ? found.label : value
}

function suggestionStatusClass(value) {
  const map = { pending: 'status-pending', approved: 'status-approved', rejected: 'status-rejected', applied: 'status-applied' }
  return map[value] || 'status-pending'
}

function priorityClass(value) {
  const map = { high: 'priority-high', medium: 'priority-medium', low: 'priority-low' }
  return map[value] || 'priority-medium'
}

function formatEvidence(evidence) {
  if (!evidence || typeof evidence !== 'object') return ''
  try {
    return JSON.stringify(evidence, null, 2)
  } catch {
    return String(evidence)
  }
}

const actionTypes = [
  { value: 'query', label: '查询' },
  { value: 'generate', label: '生成' },
  { value: 'edit', label: '编辑' },
  { value: 'publish', label: '发布' },
  { value: 'feedback', label: '反馈' },
]

function actionTypeLabel(value) {
  const found = actionTypes.find((a) => a.value === value)
  return found ? found.label : value
}

const entityTypes = [
  { value: 'person', label: '人物' },
  { value: 'organization', label: '组织' },
  { value: 'event', label: '事件' },
  { value: 'concept', label: '概念' },
  { value: 'place', label: '地点' },
  { value: 'other', label: '其他' },
]

const relationTypes = [
  { value: 'related_to', label: '相关' },
  { value: 'part_of', label: '属于/部分' },
  { value: 'causes', label: '导致' },
  { value: 'supports', label: '支持' },
  { value: 'contradicts', label: '矛盾' },
  { value: 'mentions', label: '提及' },
]

const artifactHistoryError = ref('')
const selectedHistoryVersion = ref('')
const selectedHistoryArtifact = ref(null)
const selectedHistoryDiff = ref(null)
const selectedHistoryLoading = ref(false)
const selectedHistoryError = ref('')
const isRollingBack = ref(false)
const artifactAudit = ref([])
const artifactAuditLoading = ref(false)
const artifactAuditError = ref('')
const artifactChangeReason = ref('')
const artifactVersionLabel = ref('人工精修版')
const labelDraft = ref('')
const labelStatus = ref('')
const labelError = ref('')
const isLabelingVersion = ref(false)
const pairDiffBeforeVersion = ref('')
const pairDiffAfterVersion = ref('')
const pairDiffResult = ref(null)
const pairDiffError = ref('')
const isPairDiffLoading = ref(false)
const claimReviewDrafts = reactive({})
const claimSavingKey = ref('')
const claimReviewError = ref('')
const claimReviewStatus = ref('')
const researchClaimsPayload = ref(null)

const versionLabelPresets = ['初稿', '人工精修版', '发布前版本', '回滚版本']

const refs = reactive({
  research_bundle_ref: '',
  article_ref: '',
  quality_report_ref: '',
  visual_plan_ref: '',
  publish_package_ref: '',
  platform_draft_refs: {}
})

const isProviderBusy = computed(() => Boolean(providerSmokeRunning.value) || isCheckingProviders.value)
const isBusy = computed(() => isStarting.value || isLoadingDemo.value || isLoading.value || isProviderBusy.value)
const currentInterrupt = computed(() => interruptInfo.value?.action_required || '')
const canSelectTopic = computed(() => currentInterrupt.value === 'select_guga_topic')
const canReview = computed(() => ['review_guga_content', 'review_guga_publish_package'].includes(currentInterrupt.value))
const providerWarning = computed(() => {
  return errors.value.some(item => String(item.error || '').includes('not configured'))
    || generatedAssets.value.some(asset => asset.status === 'skipped')
})
const providerTileValue = computed(() => {
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  if (writer?.configured || image?.configured) {
    return workflowRealProviderEnabled.value ? 'workflow real' : 'manual only'
  }
  if (providerConfigStatus.value?.summary) return 'not configured'
  return providerWarning.value ? 'placeholder' : 'idle'
})
const providerTileNote = computed(() => {
  const writer = mergedProviderStatus('writer')
  const image = mergedProviderStatus('image')
  if (writer?.configured || image?.configured) return workflowModeTechnicalMessage.value
  if (providerConfigStatus.value?.summary) return '未配置 key 时只显示 missing 变量名'
  return providerWarning.value ? '未配置模型时安全跳过' : '等待检查配置'
})
const workflowRealProviderEnabled = computed(() => Boolean(providerConfigStatus.value?.workflow_real_provider_enabled))
const workflowRealProviderEnabledLabel = computed(() => workflowRealProviderEnabled.value ? 'true' : 'false')
const workflowModeTechnicalMessage = computed(() => {
  if (workflowRealProviderEnabled.value) {
    return '普通 workflow 最多会真实调用 1 次主稿和 1 张封面样本。'
  }
  return '当前只有手动 smoke test 会调用真实 provider；普通 workflow 仍走 placeholder/skipped。'
})
const searchCapability = computed(() => providerConfigStatus.value?.search_capability || {})
const auditableSearchLabel = computed(() => (
  searchCapability.value?.auditable_search_enabled ? 'enabled' : 'not enabled'
))
const auditableSearchTechnicalMessage = computed(() => {
  if (!providerConfigStatus.value?.search_capability) return '等待读取 provider status。'
  return searchCapability.value.technical_note
    || '当前 provider status 没有声明 web search tool，也没有返回可写入 research bundle 的 citation metadata。'
})
const shortThreadId = computed(() => currentThreadId.value ? currentThreadId.value.replace('guga_local-dev_', '').slice(0, 8) : 'none')
const apiStatusLabel = computed(() => apiError.value ? 'offline' : (status.value ? 'connected' : 'idle'))
const apiStatusNote = computed(() => apiError.value || 'GET/POST /api/v1/guga-workflow')
const interruptLabel = computed(() => {
  if (!currentInterrupt.value) return isCompleted.value ? '流程已完成' : '等待后端 interrupt'
  return currentInterrupt.value
})
const reviewHeading = computed(() => {
  if (currentInterrupt.value === 'review_guga_publish_package') return '发布包审核'
  if (currentInterrupt.value === 'review_guga_content') return '内容审稿'
  return '等待 interrupt'
})
const approveLabel = computed(() => currentInterrupt.value === 'review_guga_publish_package' ? '最终通过' : '通过并生成发布包')

const metrics = computed(() => [
  { label: '状态', value: status.value || 'idle', note: currentInterrupt.value || '未启动' },
  { label: '候选题', value: String(topicCandidates.value.length), note: selectedTopic.value?.title ? '已选题' : '等待选择' },
  { label: '质量报告', value: qualitySummary.value?.status || 'pending', note: refs.quality_report_ref || '无 ref' },
  { label: '发布包', value: refs.publish_package_ref ? 'ready' : 'pending', note: publishTargets.value.join(', ') || '未生成' }
])

const stages = computed(() => [
  stage('01', '账号规则加载', '读取 Guga account package，注入 persona、voice、banned lexicon', 'store', currentThreadId.value ? 'done' : 'waiting'),
  stage('02', '选题生成与评分', 'start 后返回 topic_candidates 与人工选题 interrupt', 'node', topicCandidates.value.length ? 'done' : currentThreadId.value ? 'active' : 'waiting'),
  stage('03', '人工选题 Interrupt', '选择 selected_topic_id 后 resume 到 research bundle', 'pause', canSelectTopic.value ? 'active' : selectedTopic.value?.id ? 'done' : 'waiting'),
  stage('04', 'Research Bundle', '资料边界和待验证项落盘为 artifact ref', 'ref', refs.research_bundle_ref ? 'done' : 'waiting'),
  stage('05', '三段式写稿', '主稿与平台草稿写入本地 artifact', 'Sonnet', refs.article_ref ? 'done' : 'waiting'),
  stage('06', '质量闸门', '规则扫描与人工复核摘要', 'gate', refs.quality_report_ref ? 'done' : 'waiting'),
  stage('07', '内容审稿 Interrupt', 'approve 继续生成视觉计划和发布包，驳回则保存决策', 'pause', stageForReview('review_guga_content')),
  stage('08', '视觉计划与生图', '未配置 provider 时生成 visual_plan_ref 与 skipped asset', 'Image 2', refs.visual_plan_ref ? 'done' : 'waiting'),
  stage('09', '生成发布包', '汇总文本、质量报告、视觉计划、图片资产和 manifest', 'package', refs.publish_package_ref ? 'done' : 'waiting'),
  stage('10', '最终发布审核 Interrupt', '只保存最终审核决策，不连接真实发布平台', 'pause', stageForReview('review_guga_publish_package'))
])

const stateRefs = computed(() => {
  const rows = [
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

const interruptCards = computed(() => [
  {
    title: '选题选择',
    copy: '后端暂停在 select_guga_topic，确认后进入写稿链路。',
    state: selectedTopic.value?.id || 'waiting selected_topic_id',
    status: selectedTopic.value?.id ? 'done' : canSelectTopic.value ? 'active' : 'idle'
  },
  {
    title: '内容审稿',
    copy: '质量报告生成后等待人工 approve、request_changes 或 reject。',
    state: refs.quality_report_ref || 'waiting quality_report_ref',
    status: currentInterrupt.value === 'review_guga_content' ? 'active' : refs.visual_plan_ref || isCompleted.value ? 'done' : 'idle'
  },
  {
    title: '最终发布审核',
    copy: '发布包生成后只做本地审核决策，不连接真实平台。',
    state: refs.publish_package_ref || 'waiting publish_package_ref',
    status: currentInterrupt.value === 'review_guga_publish_package' ? 'active' : isCompleted.value ? 'done' : 'idle'
  }
])

const providers = computed(() => [
  providerRow('Claude Sonnet writer', 'writing', mergedProviderStatus('writer')),
  providerRow('GPT Image 2 / LCONAI', 'visual_generation', mergedProviderStatus('image')),
  { name: '规则脚本', note: '禁用词、句长、结构和 artifact ref 本地检查已接通。', status: refs.quality_report_ref ? 'ok' : 'idle' },
  { name: '发布适配器', note: '当前只生成本地 publish package，不触发真实平台发布。', status: refs.publish_package_ref ? 'ok' : 'idle' }
])

const factCheckSummary = computed(() => qualitySummary.value?.fact_check_summary || {})
const factRiskCount = computed(() => {
  const factSummary = factCheckSummary.value
  return Number(factSummary.needs_verification_count ?? qualitySummary.value?.claims_to_verify_count ?? 0)
})
const artifactGateSource = computed(() => {
  if (['quality_report', 'publish_package'].includes(artifactViewKind.value)) return artifactJson.value
  return null
})
const prePublishGate = computed(() => normalizePrePublishGate(
  findPrePublishGate(workflowPrePublishGate.value, qualitySummary.value, artifactGateSource.value)
))
const hasPrePublishGate = computed(() => Boolean(prePublishGate.value))
const qualityRows = computed(() => {
  const summary = qualitySummary.value || {}
  const readability = summary.readability || {}
  const rows = [
    { name: '总状态', result: summary.status || 'pending' },
    { name: 'Strict hits', result: String((summary.strict_hits || []).length) },
    { name: 'Warn hits', result: String((summary.warn_hits || []).length) },
    { name: 'Hook', result: summary.hook_pass === undefined ? 'pending' : summary.hook_pass ? 'pass' : 'review' },
    { name: 'CTA', result: summary.cta_pass === undefined ? 'pending' : summary.cta_pass ? 'pass' : 'review' },
    { name: 'Claims', result: String(factRiskCount.value) },
    { name: 'Fetch failed', result: String(factCheckSummary.value.fetch_failure_count ?? 0) },
    { name: 'Long sentence', result: String(readability.long_sentence_count ?? 0) }
  ]
  if (prePublishGate.value) {
    rows.push(
      { name: 'Pre-publish gate', result: prePublishGate.value.status || 'present' },
      { name: 'Can publish', result: prePublishGate.value.canPublish === undefined ? 'unknown' : String(prePublishGate.value.canPublish) },
      { name: 'Blocked reasons', result: String(prePublishGate.value.blockedReasons.length) },
      { name: 'Warning reasons', result: String(prePublishGate.value.warningReasons.length) }
    )
  }
  return rows
})

const publishPackageItems = computed(() => {
  const items = []
  if (refs.publish_package_ref) items.push(refs.publish_package_ref)
  if (publishTargets.value.length) items.push(`targets: ${publishTargets.value.join(', ')}`)
  Object.entries(refs.platform_draft_refs || {}).forEach(([platform, value]) => items.push(`${platform}: ${value}`))
  generatedAssets.value.forEach(asset => items.push(`${asset.platform || 'asset'}: ${asset.status}${asset.reason ? ` (${asset.reason})` : ''}`))
  return items
})

const artifactStatusLabel = computed(() => {
  if (artifactLoading.value) return 'loading'
  if (artifactError.value) return 'error'
  if (selectedArtifact.value) return artifactViewKind.value
  return 'select ref'
})

const artifactViewKind = computed(() => {
  const key = selectedArtifactKey.value
  const filename = selectedArtifact.value?.filename || ''
  if (key === 'publish_package_ref' || filename.includes('publish_package_manifest')) return 'publish_package'
  if (key === 'quality_report_ref' || filename.includes('quality_report')) return 'quality_report'
  if (key === 'visual_plan_ref' || filename.includes('visual_plan')) return 'visual_plan'
  if (key === 'article_ref' || filename.includes('article')) return 'article'
  if (key === 'research_bundle_ref' || filename.includes('research_bundle')) return 'research_bundle'
  if (key.startsWith('platform_draft_refs.')) return 'platform_draft'
  if (selectedArtifact.value?.kind === 'image') return 'image'
  return selectedArtifact.value?.kind || 'artifact'
})

const artifactRawText = computed(() => selectedArtifact.value?.raw_text || '')
const artifactJson = computed(() => selectedArtifact.value?.parsed_json || null)
const artifactJsonText = computed(() => {
  if (selectedArtifact.value?.raw_text) return selectedArtifact.value.raw_text
  if (artifactJson.value) return JSON.stringify(artifactJson.value, null, 2)
  return ''
})
const artifactMarkdownBlocks = computed(() => toMarkdownBlocks(artifactRawText.value))
const researchBundleData = computed(() => {
  if (artifactViewKind.value !== 'research_bundle') return null
  const data = artifactJson.value
  return data && typeof data === 'object' && !Array.isArray(data) ? data : null
})
const researchSourceStats = computed(() => {
  const data = researchBundleData.value || {}
  const sourceSummary = data.source_summary || {}
  const riskSummary = researchClaimReviewSummary.value || data.risk_summary || {}
  return [
    { label: 'URL 来源', value: String(data.input_summary?.url_count ?? 0) },
    { label: '已抓取', value: String(sourceSummary.fetched_url_count ?? 0) },
    { label: '待确认', value: String(riskSummary.pending_count ?? riskSummary.needs_verification_count ?? 0) },
    { label: '已确认', value: String(riskSummary.confirmed_count ?? 0) },
    { label: '有争议', value: String(riskSummary.disputed_count ?? 0) },
    { label: '已移除', value: String(riskSummary.removed_count ?? 0) },
  ]
})
const researchUrlSources = computed(() => {
  const sources = researchBundleData.value?.url_sources || []
  return Array.isArray(sources) ? sources : []
})
const researchPastedSegments = computed(() => {
  const segments = researchBundleData.value?.pasted_source_segments || []
  return Array.isArray(segments) ? segments : []
})
const researchClaims = computed(() => {
  const claims = researchBundleData.value?.preliminary_claims || []
  return Array.isArray(claims) ? claims.slice(0, 20) : []
})
const researchClaimReviewSummary = computed(() => {
  return researchBundleData.value?.claim_review_summary
    || researchBundleData.value?.risk_summary
    || {}
})
const researchClaimReviewRows = computed(() => {
  const seen = new Set()
  const rows = []
  if (researchClaimsPayload.value?.ref === selectedArtifact.value?.ref && Array.isArray(researchClaimsPayload.value.claims)) {
    return researchClaimsPayload.value.claims.slice(0, 30)
  }
  const allClaims = [
    ...(researchBundleData.value?.preliminary_claims || []),
    ...(researchBundleData.value?.needs_verification_claims || []),
  ]
  allClaims.forEach((claim) => {
    if (!claim) return
    const key = claimKey(claim)
    if (seen.has(key)) return
    seen.add(key)
    rows.push({
      ...claim,
      claim_id: key,
      review_status: claim.review_status || 'pending',
    })
  })
  return rows.slice(0, 30)
})
const researchNeedsVerification = computed(() => {
  const claims = researchBundleData.value?.needs_verification_claims || []
  return Array.isArray(claims) ? claims.slice(0, 20) : []
})
const researchFetchFailures = computed(() => {
  const failures = researchBundleData.value?.fetch_failures || []
  return Array.isArray(failures) ? failures : []
})
const researchKnowledgeHits = computed(() => {
  const hits = researchBundleData.value?.knowledge_hits || []
  return Array.isArray(hits) ? hits : []
})
const editableArtifact = computed(() => {
  return ['markdown', 'text', 'json'].includes(selectedArtifact.value?.kind || '')
    && ['.md', '.txt', '.json'].includes(selectedArtifact.value?.extension || '')
})
const artifactExpectedVersion = computed(() => selectedArtifact.value?.metadata?.version || selectedArtifact.value?.sha256 || null)
const hasUnsavedChanges = computed(() => artifactEditMode.value && editBuffer.value !== artifactRawText.value)
const currentArtifactNeedsPackageRebuild = computed(() => {
  return ['article', 'platform_draft', 'publish_package'].includes(artifactViewKind.value)
})
const packageRebuildRecommended = computed(() => {
  return Array.from(localDirtyRefs.value).some((ref) => {
    if (!ref) return false
    if (ref === refs.article_ref) return true
    return Object.values(refs.platform_draft_refs || {}).includes(ref)
  })
})
const editorStatusLabel = computed(() => {
  if (isSavingArtifact.value) return 'saving'
  if (hasUnsavedChanges.value) return '未保存修改'
  if (lastSavedAt.value) return `已保存 ${lastSavedAt.value}`
  if (artifactEditMode.value) return '编辑中'
  return editableArtifact.value ? '可编辑' : '只读'
})

const historyAvailable = computed(() => editableArtifact.value && !!selectedArtifact.value?.ref)
const selectedHistoryRawText = computed(() => selectedHistoryArtifact.value?.raw_text || '')
const diffLines = computed(() => {
  const raw = selectedHistoryDiff.value?.unified_diff || ''
  return raw.split(/\r?\n/).filter((line) => line.length).map((line) => ({
    text: line,
    tone: diffLineTone(line),
  }))
})
const pairDiffLines = computed(() => {
  const raw = pairDiffResult.value?.unified_diff || ''
  return raw.split(/\r?\n/).filter((line) => line.length).map((line) => ({
    text: line,
    tone: diffLineTone(line),
  }))
})

const versionOptions = computed(() => {
  const options = []
  if (selectedArtifact.value?.ref) {
    const currentVersion = artifactExpectedVersion.value || selectedArtifact.value?.sha256 || ''
    options.push({
      version: currentVersion,
      label: `current · ${shortVersion(currentVersion) || 'current'}`,
    })
  }
  artifactHistory.value.forEach((item, index) => {
    options.push({
      version: item.version,
      label: `${index + 1}. ${item.version_label || shortVersion(item.version)}${item.label_note ? ` · ${item.label_note}` : ''}`,
    })
  })
  return options.filter((item) => item.version)
})

const qualityArtifactCards = computed(() => {
  const raw = artifactRawText.value
  const statusMatch = raw.match(/Status:\s*([^\n]+)/i)
  const cards = [
    {
      label: 'overall',
      value: qualitySummary.value?.status || statusMatch?.[1]?.trim() || 'pending',
    }
  ]

  raw.split(/\r?\n/).forEach((line) => {
    const match = line.match(/^-\s*(Gate\s+\d+\s+[^:]+):\s*(.+)$/i)
    if (match) {
      cards.push({ label: match[1].trim(), value: match[2].trim() })
    }
  })

  if (cards.length === 1) {
    qualityRows.value.slice(1, 5).forEach((row) => cards.push({ label: row.name, value: row.result }))
  }

  return cards.map((card) => ({ ...card, tone: qualityTone(card.value) }))
})

const prePublishGateDetailRows = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return []
  return [
    { label: 'status', value: gate.status || 'present' },
    { label: 'can_publish', value: gate.canPublish === undefined ? 'unknown' : String(gate.canPublish) },
    { label: 'blocked_reasons', value: String(gate.blockedReasons.length) },
    { label: 'warning_reasons', value: String(gate.warningReasons.length) },
    { label: 'blocked_claims', value: String(gate.counts.blocked_claims) },
    { label: 'warning_claims', value: String(gate.counts.warning_claims) },
    { label: 'disputed_claims', value: String(gate.counts.disputed_claims) },
    { label: 'pending_claims', value: String(gate.counts.pending_claims) },
    { label: 'removed_claims_still_present', value: String(gate.counts.removed_claims_still_present) },
    { label: 'generated_at', value: gate.generatedAt ? formatDateTime(gate.generatedAt) : '' },
  ].filter((item) => item.value !== '')
})
const prePublishGateReasonRows = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return []
  return [
    ...gate.blockedReasons.map((text) => ({ type: 'blocked', text: gateItemText(text) })),
    ...gate.warningReasons.map((text) => ({ type: 'warning', text: gateItemText(text) })),
  ].filter((row) => row.text)
})
const prePublishGateClaimGroups = computed(() => {
  const gate = prePublishGate.value
  if (!gate) return []
  return [
    gateClaimGroup('blocked_claims', 'Blocked claims', 'fail', gate.blockedClaims),
    gateClaimGroup('warning_claims', 'Warning claims', 'review', gate.warningClaims),
    gateClaimGroup('disputed_claims', 'Disputed claims', 'fail', gate.disputedClaims),
    gateClaimGroup('pending_claims', 'Pending claims', 'review', gate.pendingClaims),
    gateClaimGroup('removed_claims_still_present', 'Removed claims still present', 'fail', gate.removedClaimsStillPresent),
  ].filter((group) => group.items.length)
})

const visualPlanItems = computed(() => {
  const plans = artifactJson.value?.plans
  return Array.isArray(plans) ? plans : []
})

const visualPlanGeneratedAssets = computed(() => {
  const assets = artifactJson.value?.generated_assets
  return Array.isArray(assets) ? assets : []
})

function visualPlanTextPack(textPack) {
  if (!textPack || typeof textPack !== 'object') return ''
  const title = Array.isArray(textPack.main_title_lines) ? textPack.main_title_lines.join(' / ') : ''
  return [
    textPack.badge ? `badge=${textPack.badge}` : '',
    title ? `title=${title}` : '',
    textPack.subtitle ? `subtitle=${textPack.subtitle}` : '',
  ].filter(Boolean).join(' | ')
}

const artifactProviderRows = computed(() => {
  const meta = selectedArtifact.value?.metadata?.artifact_meta || {}
  const artifactMeta = meta.metadata || meta || {}
  const rows = [
    ['provider', artifactMeta.provider],
    ['provider_mode', artifactMeta.provider_mode],
    ['provider_configured', artifactMeta.provider_configured === undefined ? '' : String(artifactMeta.provider_configured)],
    ['model', artifactMeta.model],
    ['response_id', artifactMeta.response_id],
    ['elapsed_ms', artifactMeta.elapsed_ms === undefined || artifactMeta.elapsed_ms === null ? '' : String(artifactMeta.elapsed_ms)],
    ['provider_error', artifactMeta.provider_error],
  ]
  if (artifactMeta.usage && Object.keys(artifactMeta.usage).length) {
    rows.push(['usage', JSON.stringify(artifactMeta.usage)])
  }
  return rows.filter(([, value]) => value)
})

const publishManifest = computed(() => artifactViewKind.value === 'publish_package' ? artifactJson.value || {} : {})
const publishPlatformGroups = computed(() => {
  const manifest = publishManifest.value || {}
  const drafts = manifest.text?.platform_drafts || {}
  const targets = manifest.publish_targets || []
  const images = manifest.images || []
  return [
    platformGroup('小红书', ['xiaohongshu', 'xhs', '小红书'], drafts, targets, images),
    platformGroup('公众号', ['wechat', 'weixin', 'mp', '公众号'], drafts, targets, images),
    platformGroup('抖音', ['douyin', '抖音'], drafts, targets, images),
  ]
})
const publishMetadataRows = computed(() => {
  const manifest = publishManifest.value || {}
  const factReview = manifest.audit?.fact_review_summary || {}
  return [
    ['task_id', manifest.task_id],
    ['status', manifest.status],
    ['created_at', manifest.created_at],
    ['topic', manifest.selected_topic?.title],
    ['targets', Array.isArray(manifest.publish_targets) ? manifest.publish_targets.join(', ') : ''],
    ['fact_review', factReview.available ? `confirmed ${factReview.confirmed_count || 0} / pending ${factReview.pending_count || 0} / disputed ${factReview.disputed_count || 0} / removed ${factReview.removed_count || 0}` : ''],
    ['package_dir', manifest.package_dir],
    ['manifest_path', manifest.manifest_path],
  ].filter(([, value]) => value)
})
const publishAssets = computed(() => {
  const images = publishManifest.value?.images || []
  return images.map((asset, index) => ({
    label: `${asset.platform || 'asset'} · ${asset.kind || index + 1}`,
    value: `${asset.status || 'recorded'}${asset.reason ? ` · ${asset.reason}` : ''}`,
  }))
})

function stage(code, title, detail, tag, stateValue) {
  return { code, title, detail, tag, state: stateValue }
}

function stageForReview(action) {
  if (currentInterrupt.value === action) return 'active'
  if (action === 'review_guga_content' && (refs.visual_plan_ref || isCompleted.value)) return 'done'
  if (action === 'review_guga_publish_package' && isCompleted.value) return 'done'
  return 'waiting'
}

function scoreBreakdown(topic) {
  return Object.entries(topic.score_breakdown || {}).map(([name, value]) => ({ name, value: Number(value) || 0 })).slice(0, 5)
}

function providerRow(name, stageName, statusPayload = null) {
  if (statusPayload && Object.keys(statusPayload).length) {
    const generatedCount = Number(statusPayload.generated_count || 0)
    if (statusPayload.mode === 'real' || generatedCount > 0) {
      return {
        name,
        note: `${statusPayload.model || 'model'} · ${generatedCount ? `${generatedCount} 张图片` : '真实主稿样本'}`,
        status: 'ok',
      }
    }
    const configured = Boolean(statusPayload.configured)
    return {
      name,
      note: statusPayload.reason || statusPayload.workflow_note || (configured ? workflowModeTechnicalMessage.value : '未配置 provider，已返回占位或 skipped。'),
      status: configured ? 'warning' : 'idle',
    }
  }
  const hit = errors.value.find(item => item.stage === stageName)
  if (hit) return { name, note: hit.error || '未配置 provider，已返回占位结果。', status: 'warning' }
  return { name, note: status.value ? '未收到 provider 错误。' : '等待任务运行。', status: status.value ? 'ok' : 'idle' }
}

function mergedProviderStatus(kind) {
  const workflowPayload = providerStatus.value?.[kind] || {}
  const configPayload = providerConfigStatus.value?.[kind] || {}
  if (!Object.keys(configPayload).length) return workflowPayload
  return { ...workflowPayload, ...configPayload }
}

function providerConfiguredLabel(kind) {
  const payload = mergedProviderStatus(kind)
  if (!providerConfigStatus.value?.summary && !Object.keys(payload || {}).length) return '未检查'
  return payload?.configured ? '已配置' : '未配置'
}

function smokeProviderLabel(provider) {
  if (provider === 'writer') return '写稿'
  if (provider === 'image') return '生图'
  return provider || 'provider'
}

function smokeResultTone(result) {
  if (result.status === 'success') return 'ok'
  if (result.status === 'failed') return 'warning'
  return 'idle'
}

function smokeResultSummary(result) {
  const model = result.model || 'model 未配置'
  const latency = Number(result.latency_ms || 0)
  if (result.status === 'success') {
    if (result.provider === 'image') {
      return `${model} · ${latency}ms · ${result.static_url || result.image_path || '已生成图片'}`
    }
    const usage = result.usage?.total_tokens ? ` · ${result.usage.total_tokens} tokens` : ''
    return `${model} · ${latency}ms${usage}`
  }
  if (result.status === 'skipped') {
    const missing = Array.isArray(result.missing) && result.missing.length ? `缺少 ${result.missing.join(', ')}` : '未配置'
    return `${missing}，没有调用外部 API。`
  }
  const status = result.http_status ? `HTTP ${result.http_status} · ` : ''
  const kind = result.disconnected ? '上游断连 · ' : ''
  return `${kind}${status}${result.error_message || '测试失败，错误已记录但不会显示 key。'}`
}

function smokeResultDetails(result) {
  if (!result || result.status !== 'failed') return ''
  const parts = []
  if (result.error_type) parts.push(`类型：${result.error_type}`)
  if (result.diagnostic_hint) parts.push(`建议：${result.diagnostic_hint}`)
  if (result.response_text_preview) parts.push(`响应片段：${String(result.response_text_preview).slice(0, 180)}`)
  return parts.join('；')
}

function toMarkdownBlocks(text) {
  return String(text || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const heading = line.match(/^(#{1,4})\s+(.+)$/)
      if (heading) {
        return { type: `h${Math.min(heading[1].length, 3)}`, text: heading[2] }
      }
      if (/^[-*]\s+/.test(line)) {
        return { type: 'li', text: line.replace(/^[-*]\s+/, '') }
      }
      return { type: 'p', text: line }
    })
}

function qualityTone(value) {
  const normalized = String(value || '').toLowerCase()
  if (normalized.includes('fail') || normalized.includes('block') || normalized.includes('reject')) return 'fail'
  if (normalized.includes('review') || normalized.includes('warn') || normalized.includes('required')) return 'review'
  if (normalized.includes('pass') || normalized.includes('present') || normalized.includes('ready')) return 'pass'
  return 'review'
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
  return normalized
}

function countGateItems(counts, gate, key, fallbackItems) {
  const camelKey = key.replace(/_([a-z])/g, (_, char) => char.toUpperCase())
  const countKey = key.replace(/_claims$/, '_count')
  const candidates = [counts[key], counts[camelKey], gate[`${key}_count`], gate[`${camelKey}Count`], gate[countKey]]
  const found = candidates.find((value) => Number.isFinite(Number(value)))
  return found === undefined ? fallbackItems.length : Number(found)
}

function gateClaimGroup(key, label, tone, items) {
  return {
    key,
    label,
    tone,
    items: toList(items).map((item, index) => gateClaimRow(item, `${key}-${index}`)),
  }
}

function gateClaimRow(item, key) {
  if (isRecord(item)) {
    return {
      key: item.claim_id || item.id || key,
      title: item.claim || item.text || item.title || JSON.stringify(item),
      note: item.reason || item.note || item.review_note || item.why_needs_verification || '',
      meta: [
        item.review_status,
        item.evidence_status,
        item.source_label || item.source_ref,
      ].filter(Boolean).join(' · '),
    }
  }
  return { key, title: String(item || ''), note: '', meta: '' }
}

function gateItemText(item) {
  if (isRecord(item)) return item.reason || item.message || item.label || item.claim || JSON.stringify(item)
  return String(item || '')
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

function evidenceStatusLabel(value) {
  const statusText = String(value || '')
  if (statusText === 'source_fetched') return '已抓取来源'
  if (statusText === 'supported_by_input') return '仅输入支撑'
  if (statusText === 'fetch_failed') return '链接失败'
  if (statusText === 'needs_verification') return '待核查'
  return statusText || '待核查'
}

function claimReviewStatusLabel(value) {
  const statusText = String(value || 'pending')
  if (statusText === 'confirmed') return '已确认'
  if (statusText === 'disputed') return '有争议'
  if (statusText === 'removed') return '已移除'
  return '待确认'
}

function sourceTypeLabel(value) {
  const type = String(value || '')
  if (type === 'official_doc') return '官方文档'
  if (type === 'company_announcement') return '公司公告'
  if (type === 'media_report') return '媒体报道'
  if (type === 'blog_or_community') return '博客/社区'
  if (type === 'user_pasted') return '用户粘贴'
  if (type === 'fetched_webpage') return '已抓取网页'
  if (type === 'fetch_failed') return '抓取失败'
  return type || '来源待识别'
}

function credibilityLabel(value) {
  const level = String(value || '')
  if (level === 'high') return '较可靠'
  if (level === 'medium') return '需看上下文'
  if (level === 'low') return '高风险'
  return '未知'
}

function platformGroup(label, matchers, drafts, targets, images) {
  const rows = []
  Object.entries(drafts || {}).forEach(([platform, value]) => {
    if (matchesPlatform(platform, matchers)) rows.push({ label: `draft · ${platform}`, value })
  })
  ;(targets || []).forEach((platform) => {
    if (matchesPlatform(platform, matchers)) rows.push({ label: 'target', value: platform })
  })
  ;(images || []).forEach((asset, index) => {
    if (matchesPlatform(asset.platform, matchers)) {
      rows.push({
        label: `asset · ${asset.kind || index + 1}`,
        value: `${asset.status || 'recorded'}${asset.reason ? ` · ${asset.reason}` : ''}`,
      })
    }
  })
  return { label, rows }
}

function matchesPlatform(value, matchers) {
  const normalized = String(value || '').toLowerCase()
  return matchers.some((matcher) => normalized.includes(matcher.toLowerCase()))
}

function diffLineTone(line) {
  if (line.startsWith('+++') || line.startsWith('---') || line.startsWith('@@')) return 'meta'
  if (line.startsWith('+')) return 'add'
  if (line.startsWith('-')) return 'remove'
  return 'context'
}

function formatBytes(bytes) {
  const value = Number(bytes) || 0
  if (value < 1024) return `${value} B`
  return `${(value / 1024).toFixed(1)} KB`
}

function formatDateTime(value) {
  if (!value) return '未知时间'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString()
}

function shortVersion(version) {
  const text = String(version || '')
  if (!text) return ''
  return text.length > 12 ? text.slice(0, 12) : text
}

function defaultVersionLabelForKind(key) {
  if (key === 'publish_package_ref') return '发布前版本'
  if (String(key || '').startsWith('platform_draft_refs.')) return '人工精修版'
  if (key === 'article_ref') return '人工精修版'
  return ''
}

function auditOperationLabel(operation) {
  const agentLabels = {
    agent_brief_generated: 'Agent 理解总结',
    artifact_revised: 'Agent 内容修订',
    cover_prompt_revised: '封面 prompt 修订',
    cover_image_regenerated: '单平台封面重生图',
  }
  if (agentLabels[operation]) return agentLabels[operation]
  const labels = {
    save: '保存 artifact',
    rollback: '回滚 artifact',
    rebuild_package: '重建发布包',
    label_version: '标记版本',
    claim_review_update: '事实状态审核',
    pre_publish_gate_evaluated: '发布前事实闸门',
    blocked_publish_attempt: '被拦截的发布审核',
  }
  return labels[operation] || operation || '审计记录'
}

function auditEntrySummary(entry) {
  if (!entry) return ''
  if (entry.operation_type === 'agent_brief_generated') {
    const meta = entry.metadata || {}
    return `生成前理解总结；provider=${meta.provider_metadata?.mode || 'deterministic'}；选题=${meta.selected_topic_id || 'unknown'}。`
  }
  if (entry.operation_type === 'artifact_revised') {
    const meta = entry.metadata || {}
    return `按用户反馈修订 ${meta.platform || 'artifact'}；response_id=${meta.writer_metadata?.response_id || 'unknown'}。`
  }
  if (entry.operation_type === 'cover_prompt_revised') {
    const meta = entry.metadata || {}
    return `按反馈修订 ${meta.platform || 'cover'} prompt；未声称读取图片像素。`
  }
  if (entry.operation_type === 'cover_image_regenerated') {
    const meta = entry.metadata || {}
    return `重新生成 ${meta.platform || 'cover'} 单张封面；response_id=${meta.provider_metadata?.response_id || 'unknown'}。`
  }
  if (entry.operation_type === 'rollback') {
    return `回滚原因：${entry.reason || '未填写'}；目标版本 ${shortVersion(entry.rollback_target_version)}。`
  }
  if (entry.operation_type === 'rebuild_package') {
    return `重建原因：${entry.reason || '本地重建发布包'}；关联 ${entry.related_refs?.filter(Boolean).length || 0} 个 artifact。`
  }
  if (entry.operation_type === 'claim_review_update') {
    const meta = entry.metadata || {}
    return `Claim ${meta.claim_id || ''}：${claimReviewStatusLabel(meta.old_status)} -> ${claimReviewStatusLabel(meta.new_status)}；备注：${meta.review_note || entry.reason || '未填写'}。`
  }
  if (entry.operation_type === 'pre_publish_gate_evaluated') {
    const meta = entry.metadata || {}
    return `闸门状态：${meta.status || 'review'}；can_publish=${String(meta.can_publish ?? 'unknown')}；${entry.reason || '已刷新发布前事实闸门。'}`
  }
  if (entry.operation_type === 'blocked_publish_attempt') {
    const meta = entry.metadata || {}
    return `最终通过被拦截：${meta.status || 'blocked'}；${entry.reason || '请先处理事实风险后再审核发布包。'}`
  }
  if (entry.operation_type === 'label_version') {
    return `版本标签：${entry.version_label || '未命名'}；备注：${entry.reason || '无'}。`
  }
  return `修改原因：${entry.reason || '未填写'}。`
}

async function refreshList() {
  await runApi(async () => {
    const data = await listGugaWorkflows()
    workflowList.value = data.workflows || []
  }, { quiet: true })
}

async function refreshProviderDiagnostics(options = {}) {
  isCheckingProviders.value = true
  if (!options.quiet) {
    providerSmokeError.value = ''
    providerSmokeStatus.value = ''
  }
  try {
    const [statusData, resultsData] = await Promise.all([
      getGugaProviderStatus(),
      listGugaProviderSmokeTests(5),
    ])
    providerConfigStatus.value = statusData || {}
    providerSmokeResults.value = resultsData.results || []
    if (!options.quiet) {
      providerSmokeStatus.value = '配置检查完成；未触发真实模型调用。'
    }
  } catch (error) {
    providerSmokeError.value = formatApiError(error)
  } finally {
    isCheckingProviders.value = false
  }
}

async function runProviderSmoke(provider) {
  providerSmokeError.value = ''
  providerSmokeStatus.value = ''
  const label = smokeProviderLabel(provider)
  const confirmed = window.confirm(`这会调用一次真实${label}模型，可能消耗额度。是否继续？`)
  if (!confirmed) {
    providerSmokeStatus.value = '已取消；没有调用真实模型。'
    return
  }
  providerSmokeRunning.value = provider
  try {
    const result = await runGugaProviderSmokeTest(provider, true)
    providerSmokeResults.value = [result, ...providerSmokeResults.value.filter(item => item.id !== result.id)].slice(0, 5)
    providerSmokeStatus.value = result.status === 'success'
      ? `${label} smoke test 成功。`
      : result.status === 'skipped'
        ? `${label} provider 未配置，已安全跳过。`
        : `${label} smoke test 失败，${result.disconnected ? '上游断连，' : ''}错误已记录。`
    await refreshProviderDiagnostics({ quiet: true })
  } catch (error) {
    providerSmokeError.value = formatApiError(error)
  } finally {
    providerSmokeRunning.value = ''
  }
}

async function startTask() {
  isStarting.value = true
  await runApi(async () => {
    resetTask()
    const data = await startGugaWorkflow(topicDirection.value, {
      useKnowledge: useKnowledge.value,
      selectedKnowledgeHits: buildSelectedKnowledgeHits(),
    })
    applyWorkflowResponse(data)
    selectedTopicId.value = topicCandidates.value[0]?.id || ''
    await refreshList()
  })
  isStarting.value = false
}

// Task package 10: 推荐资料
async function loadKnowledgeRecommendations() {
  if (!topicDirection.value) return
  knowledgeRecommendLoading.value = true
  knowledgeRecommendError.value = ''
  try {
    const data = await recommendKnowledge(topicDirection.value, 10)
    knowledgeRecommendations.value = data.results || []
    selectedKnowledgeHitIds.value = new Set()
  } catch (err) {
    knowledgeRecommendError.value = err?.response?.data?.detail || err?.message || '推荐资料失败'
    knowledgeRecommendations.value = []
  } finally {
    knowledgeRecommendLoading.value = false
  }
}

function toggleKnowledgeHit(chunkId) {
  const next = new Set(selectedKnowledgeHitIds.value)
  if (next.has(chunkId)) {
    next.delete(chunkId)
  } else {
    next.add(chunkId)
  }
  selectedKnowledgeHitIds.value = next
}

// Task package 14: 五层知识系统概览
async function loadKnowledgeLayers() {
  knowledgeLayersLoading.value = true
  knowledgeLayersError.value = ''
  try {
    const data = await fetchKnowledgeLayers()
    knowledgeLayers.value = data.layers || []
  } catch (err) {
    knowledgeLayersError.value = err?.response?.data?.detail || err?.message || '加载五层架构失败'
    knowledgeLayers.value = []
  } finally {
    knowledgeLayersLoading.value = false
  }
}

function toggleKnowledgeLayersExpanded() {
  knowledgeLayersExpanded.value = !knowledgeLayersExpanded.value
}

// Task package 15: 结构化知识（实体/关系）
async function loadStructuredEntities() {
  structuredEntitiesLoading.value = true
  structuredEntitiesError.value = ''
  try {
    const data = await fetchEntities()
    structuredEntities.value = data.entities || []
  } catch (err) {
    structuredEntitiesError.value = extractApiError(err) || '加载实体失败'
    structuredEntities.value = []
  } finally {
    structuredEntitiesLoading.value = false
  }
}

async function loadStructuredRelationships() {
  structuredRelationshipsLoading.value = true
  structuredRelationshipsError.value = ''
  try {
    const data = await fetchRelationships()
    structuredRelationships.value = data.relationships || []
  } catch (err) {
    structuredRelationshipsError.value = extractApiError(err) || '加载关系失败'
    structuredRelationships.value = []
  } finally {
    structuredRelationshipsLoading.value = false
  }
}

function entityTypeLabel(value) {
  const found = entityTypes.find((t) => t.value === value)
  return found ? found.label : value || '未分类'
}

function relationTypeLabel(value) {
  const found = relationTypes.find((t) => t.value === value)
  return found ? found.label : value || '相关'
}

function entityNameById(id) {
  const found = structuredEntities.value.find((e) => e.id === id)
  return found ? found.name : `#${id}`
}

function resetEntityForm() {
  entityFormDraft.name = ''
  entityFormDraft.entity_type = ''
  entityFormDraft.description = ''
  entityFormDraft.aliases = ''
  entityEditingId.value = null
  entityFormError.value = ''
}

function startEditEntity(entity) {
  entityEditingId.value = entity.id
  entityFormDraft.name = entity.name || ''
  entityFormDraft.entity_type = entity.entity_type || ''
  entityFormDraft.description = entity.description || ''
  entityFormDraft.aliases = (entity.aliases || []).join(', ')
  entityFormError.value = ''
}

async function saveEntity() {
  if (!entityFormDraft.name.trim()) {
    entityFormError.value = '实体名称不能为空'
    return
  }
  entitySaving.value = true
  entityFormError.value = ''
  try {
    const aliases = entityFormDraft.aliases
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
    const payload = {
      name: entityFormDraft.name.trim(),
      entity_type: entityFormDraft.entity_type || 'other',
      description: entityFormDraft.description.trim(),
      aliases,
    }
    if (entityEditingId.value) {
      await updateEntity(entityEditingId.value, payload)
    } else {
      await createEntity(payload)
    }
    resetEntityForm()
    await loadStructuredEntities()
  } catch (err) {
    entityFormError.value = extractApiError(err) || '保存实体失败'
  } finally {
    entitySaving.value = false
  }
}

async function removeEntity(id) {
  if (!confirm('确认删除该实体？相关关系也会被删除。')) return
  try {
    await deleteEntity(id)
    await loadStructuredEntities()
    await loadStructuredRelationships()
  } catch (err) {
    entityFormError.value = extractApiError(err) || '删除实体失败'
  }
}

function resetRelationshipForm() {
  relationshipFormDraft.source_entity_id = ''
  relationshipFormDraft.relation_type = ''
  relationshipFormDraft.target_entity_id = ''
  relationshipFormDraft.description = ''
  relationshipFormError.value = ''
}

async function saveRelationship() {
  if (!relationshipFormDraft.source_entity_id || !relationshipFormDraft.target_entity_id) {
    relationshipFormError.value = '请选择源实体和目标实体'
    return
  }
  if (relationshipFormDraft.source_entity_id === relationshipFormDraft.target_entity_id) {
    relationshipFormError.value = '源实体和目标实体不能相同'
    return
  }
  relationshipSaving.value = true
  relationshipFormError.value = ''
  try {
    const payload = {
      source_entity_id: Number(relationshipFormDraft.source_entity_id),
      relation_type: relationshipFormDraft.relation_type || 'related_to',
      target_entity_id: Number(relationshipFormDraft.target_entity_id),
      description: relationshipFormDraft.description.trim(),
    }
    await createRelationship(payload)
    resetRelationshipForm()
    await loadStructuredRelationships()
  } catch (err) {
    relationshipFormError.value = extractApiError(err) || '保存关系失败'
  } finally {
    relationshipSaving.value = false
  }
}

async function removeRelationship(id) {
  if (!confirm('确认删除该关系？')) return
  try {
    await deleteRelationship(id)
    await loadStructuredRelationships()
  } catch (err) {
    relationshipFormError.value = extractApiError(err) || '删除关系失败'
  }
}

// Task package 16: 员工使用记录层方法
async function loadUsageRecords() {
  usageRecordsLoading.value = true
  usageRecordsError.value = ''
  try {
    const filters = {}
    if (usageFilterAction.value) filters.action = usageFilterAction.value
    if (usageFilterEmployeeId.value.trim()) filters.employee_id = usageFilterEmployeeId.value.trim()
    usageRecords.value = await fetchUsageRecords(currentWorkspaceId.value, filters)
  } catch (err) {
    usageRecordsError.value = extractApiError(err) || '加载使用记录失败'
    usageRecords.value = []
  } finally {
    usageRecordsLoading.value = false
  }
}

async function loadUsageStats() {
  usageStatsLoading.value = true
  usageStatsError.value = ''
  try {
    usageStats.value = await fetchUsageStats(currentWorkspaceId.value)
  } catch (err) {
    usageStatsError.value = extractApiError(err) || '加载统计失败'
  } finally {
    usageStatsLoading.value = false
  }
}

function switchUsageTab(tab) {
  usageActiveTab.value = tab
  if (tab === 'stats' && usageStats.value.total_records === 0 && !usageStatsLoading.value) {
    loadUsageStats()
  }
}

function resetUsageForm() {
  usageFormDraft.employee_id = ''
  usageFormDraft.employee_name = ''
  usageFormDraft.action = ''
  usageFormDraft.document_id = ''
  usageFormDraft.knowledge_chunk = ''
  usageFormDraft.generated_content = ''
  usageFormDraft.feedback = ''
  usageFormDraft.quality_score = null
  usageEditingId.value = null
  usageFormError.value = ''
}

function startEditUsageRecord(rec) {
  usageEditingId.value = rec.record_id
  usageFormDraft.feedback = rec.feedback || ''
  usageFormDraft.quality_score = rec.quality_score ?? null
  usageFormDraft.generated_content = rec.generated_content || ''
  usageFormError.value = ''
}

async function saveUsageRecord() {
  usageSaving.value = true
  usageFormError.value = ''
  try {
    if (usageEditingId.value) {
      const payload = {}
      if (usageFormDraft.feedback.trim()) payload.feedback = usageFormDraft.feedback.trim()
      if (usageFormDraft.quality_score != null) payload.quality_score = usageFormDraft.quality_score
      if (usageFormDraft.generated_content.trim()) payload.generated_content = usageFormDraft.generated_content.trim()
      await updateUsageRecord(usageEditingId.value, payload, currentWorkspaceId.value)
    } else {
      if (!usageFormDraft.employee_id.trim() || !usageFormDraft.employee_name.trim()) {
        usageFormError.value = '员工 ID 和名称不能为空'
        usageSaving.value = false
        return
      }
      if (!usageFormDraft.action) {
        usageFormError.value = '请选择动作类型'
        usageSaving.value = false
        return
      }
      const payload = {
        employee_id: usageFormDraft.employee_id.trim(),
        employee_name: usageFormDraft.employee_name.trim(),
        action: usageFormDraft.action,
      }
      if (usageFormDraft.document_id.trim()) payload.document_id = usageFormDraft.document_id.trim()
      if (usageFormDraft.knowledge_chunk.trim()) payload.knowledge_chunk = usageFormDraft.knowledge_chunk.trim()
      if (usageFormDraft.generated_content.trim()) payload.generated_content = usageFormDraft.generated_content.trim()
      if (usageFormDraft.feedback.trim()) payload.feedback = usageFormDraft.feedback.trim()
      if (usageFormDraft.quality_score != null) payload.quality_score = usageFormDraft.quality_score
      await createUsageRecord(payload, currentWorkspaceId.value)
    }
    resetUsageForm()
    await loadUsageRecords()
  } catch (err) {
    usageFormError.value = extractApiError(err) || '保存使用记录失败'
  } finally {
    usageSaving.value = false
  }
}

async function removeUsageRecord(recordId) {
  if (!confirm('确认删除该使用记录？')) return
  try {
    await deleteUsageRecord(recordId, currentWorkspaceId.value)
    await loadUsageRecords()
  } catch (err) {
    usageFormError.value = extractApiError(err) || '删除使用记录失败'
  }
}

// ===== Task package 17: Agent 优化层 方法 =====
async function loadOptSuggestions() {
  optSuggestionsLoading.value = true
  optSuggestionsError.value = ''
  try {
    const filters = {}
    if (optFilterStatus.value) filters.status = optFilterStatus.value
    if (optFilterType.value) filters.type = optFilterType.value
    if (optFilterPriority.value) filters.priority = optFilterPriority.value
    optSuggestions.value = await fetchOptimizationSuggestions(currentWorkspaceId.value, filters)
  } catch (err) {
    optSuggestionsError.value = extractApiError(err) || '加载优化建议失败'
    optSuggestions.value = []
  } finally {
    optSuggestionsLoading.value = false
  }
}

async function loadOptStats() {
  optStatsLoading.value = true
  optStatsError.value = ''
  try {
    optStats.value = await fetchOptimizationStats(currentWorkspaceId.value)
  } catch (err) {
    optStatsError.value = extractApiError(err) || '加载优化统计失败'
  } finally {
    optStatsLoading.value = false
  }
}

async function loadOptAppliedChanges() {
  optAppliedChangesLoading.value = true
  optAppliedChangesError.value = ''
  try {
    optAppliedChanges.value = await fetchAppliedChanges(currentWorkspaceId.value, 50)
  } catch (err) {
    optAppliedChangesError.value = extractApiError(err) || '加载已应用变更失败'
    optAppliedChanges.value = []
  } finally {
    optAppliedChangesLoading.value = false
  }
}

async function generateOptSuggestions() {
  optGenerating.value = true
  optGenerateError.value = ''
  optGenerateResult.value = null
  try {
    const result = await generateOptimizationSuggestions(currentWorkspaceId.value)
    optGenerateResult.value = result
    await loadOptSuggestions()
    await loadOptStats()
  } catch (err) {
    optGenerateError.value = extractApiError(err) || '生成优化建议失败'
  } finally {
    optGenerating.value = false
  }
}

async function viewOptDetail(suggestionId) {
  optDetailLoading.value = true
  optDetailError.value = ''
  optDetailItem.value = null
  try {
    optDetailItem.value = await getOptimizationSuggestion(suggestionId, currentWorkspaceId.value)
  } catch (err) {
    optDetailError.value = extractApiError(err) || '加载建议详情失败'
  } finally {
    optDetailLoading.value = false
  }
}

function openOptReview(suggestion) {
  optReviewTargetId.value = suggestion.id
  optReviewDraft.decision = ''
  optReviewDraft.admin_note = ''
}

function closeOptReview() {
  optReviewTargetId.value = ''
  optReviewDraft.decision = ''
  optReviewDraft.admin_note = ''
}

async function submitOptReview() {
  if (!optReviewDraft.decision) {
    optGenerateError.value = '请选择批准或拒绝'
    return
  }
  optReviewingId.value = optReviewTargetId.value
  optGenerateError.value = ''
  try {
    await reviewOptimizationSuggestion(
      optReviewTargetId.value,
      { decision: optReviewDraft.decision, admin_note: optReviewDraft.admin_note || null },
      currentWorkspaceId.value
    )
    closeOptReview()
    await loadOptSuggestions()
    await loadOptStats()
  } catch (err) {
    optGenerateError.value = extractApiError(err) || '审核提交失败'
  } finally {
    optReviewingId.value = ''
  }
}

function openOptApply(suggestion) {
  optApplyTargetId.value = suggestion.id
  optApplyConfigDraft.value = suggestion.suggested_config ? formatEvidence(suggestion.suggested_config) : ''
}

function closeOptApply() {
  optApplyTargetId.value = ''
  optApplyConfigDraft.value = ''
}

async function submitOptApply() {
  optApplyingId.value = optApplyTargetId.value
  optGenerateError.value = ''
  try {
    let appliedConfig = null
    if (optApplyConfigDraft.value.trim()) {
      try {
        appliedConfig = JSON.parse(optApplyConfigDraft.value)
      } catch {
        optGenerateError.value = '应用配置 JSON 格式错误'
        optApplyingId.value = ''
        return
      }
    }
    await applyOptimizationSuggestion(optApplyTargetId.value, appliedConfig, currentWorkspaceId.value)
    closeOptApply()
    await loadOptSuggestions()
    await loadOptStats()
    await loadOptAppliedChanges()
  } catch (err) {
    optGenerateError.value = extractApiError(err) || '应用优化建议失败'
  } finally {
    optApplyingId.value = ''
  }
}

async function removeOptSuggestion(suggestionId) {
  if (!confirm('确认删除该优化建议？仅允许删除待审核或已拒绝的建议。')) return
  optGenerateError.value = ''
  try {
    await deleteOptimizationSuggestion(suggestionId, currentWorkspaceId.value)
    await loadOptSuggestions()
    await loadOptStats()
  } catch (err) {
    optGenerateError.value = extractApiError(err) || '删除优化建议失败'
  }
}

function openOptRevert(suggestion) {
  optRevertTargetId.value = suggestion.id
  optRevertReasonDraft.value = ''
}

function closeOptRevert() {
  optRevertTargetId.value = ''
  optRevertReasonDraft.value = ''
}

async function submitOptRevert() {
  optRevertingId.value = optRevertTargetId.value
  optGenerateError.value = ''
  try {
    await revertOptimizationSuggestion(optRevertTargetId.value, optRevertReasonDraft.value, currentWorkspaceId.value)
    closeOptRevert()
    await loadOptSuggestions()
    await loadOptStats()
    await loadOptAppliedChanges()
    await loadOptActiveOverrides()
  } catch (err) {
    optGenerateError.value = extractApiError(err) || '回滚优化建议失败'
  } finally {
    optRevertingId.value = ''
  }
}

async function loadOptActiveOverrides() {
  optActiveOverridesLoading.value = true
  optActiveOverridesError.value = ''
  try {
    optActiveOverrides.value = await fetchActiveOverrides(currentWorkspaceId.value)
  } catch (err) {
    optActiveOverridesError.value = extractApiError(err) || '加载生效中 override 失败'
    optActiveOverrides.value = []
  } finally {
    optActiveOverridesLoading.value = false
  }
}

async function switchOptTab(tab) {
  optActiveTab.value = tab
  if (tab === 'active' && optActiveOverrides.value.length === 0) {
    await loadOptActiveOverrides()
  }
}

function switchStructuredTab(tab) {
  structuredActiveTab.value = tab
  if (tab === 'entities' && structuredEntities.value.length === 0 && !structuredEntitiesLoading.value) {
    loadStructuredEntities()
  }
  if (tab === 'relationships' && structuredRelationships.value.length === 0 && !structuredRelationshipsLoading.value) {
    loadStructuredRelationships()
  }
}

function layerStatusLabel(status) {
  if (status === 'implemented') return '已实现'
  if (status === 'partial') return '部分实现'
  return '规划中'
}

function buildSelectedKnowledgeHits() {
  if (!useKnowledge.value) return []
  if (!knowledgeRecommendations.value.length) return null
  const selected = knowledgeRecommendations.value.filter((hit) =>
    selectedKnowledgeHitIds.value.has(hit.chunk_id)
  )
  return selected.map((hit) => ({
    document_id: hit.document_id,
    document_title: hit.document_title,
    chunk_id: hit.chunk_id,
    chunk_text: hit.chunk_text,
    score: hit.score,
    matched_terms: hit.matched_terms || [],
    reason: hit.reason || '',
    document_category: hit.document_category || '未分类',
  }))
}

async function loadDemoCase(forceNew) {
  if (hasUnsavedChanges.value) {
    saveError.value = '当前 artifact 还有未保存修改，请先保存或取消编辑后再载入演示案例。'
    return
  }
  isLoadingDemo.value = true
  await runApi(async () => {
    const data = forceNew
      ? await seedGugaDemoWorkflow(true)
      : await getLatestGugaDemoWorkflow()
    resetArtifactViewer()
    applyWorkflowResponse(data)
    selectedTopicId.value = selectedTopic.value?.id || topicCandidates.value[0]?.id || ''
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
  if (action === 'approve' && currentInterrupt.value === 'review_guga_publish_package' && hasUnsavedChanges.value) {
    saveError.value = '还有未保存修改，请先保存或取消编辑后再最终通过。'
    return
  }
  await runApi(async () => {
    const data = await resumeGugaWorkflow(currentThreadId.value, action, {
      feedback: feedback.value
    })
    applyWorkflowResponse(data)
    await syncCurrentState()
    feedback.value = ''
    await refreshList()
  })
}

async function openThread(threadId) {
  await runApi(async () => {
    const data = await getGugaWorkflowState(threadId)
    applyWorkflowResponse(data)
  })
}

async function syncCurrentState() {
  if (!currentThreadId.value) return
  const state = await getGugaWorkflowState(currentThreadId.value)
  applyWorkflowResponse(state)
}

async function openArtifact(item) {
  selectedArtifactKey.value = item.key
  selectedArtifactRef.value = item.value
  selectedArtifact.value = null
  artifactError.value = ''
  saveError.value = ''
  saveStatus.value = ''
  artifactEditMode.value = false
  editBuffer.value = ''
  artifactChangeReason.value = ''
  artifactVersionLabel.value = defaultVersionLabelForKind(item.key)
  resetHistoryPanel()
  resetAuditPanel()
  resetClaimReviewPanel()
  artifactLoading.value = true
  try {
    selectedArtifact.value = await getGugaArtifact(item.value)
    editBuffer.value = selectedArtifact.value.raw_text || ''
    hydrateClaimReviewDrafts()
    await refreshResearchClaims()
    await Promise.all([
      refreshArtifactHistory(),
      refreshArtifactAudit(),
    ])
  } catch (error) {
    artifactError.value = formatApiError(error)
  } finally {
    artifactLoading.value = false
  }
}

function resetArtifactViewer() {
  selectedArtifact.value = null
  selectedArtifactKey.value = ''
  selectedArtifactRef.value = ''
  artifactError.value = ''
  saveError.value = ''
  saveStatus.value = ''
  lastSavedAt.value = ''
  editBuffer.value = ''
  artifactEditMode.value = false
  artifactLoading.value = false
  artifactChangeReason.value = ''
  artifactVersionLabel.value = '人工精修版'
  resetHistoryPanel()
  resetAuditPanel()
  resetClaimReviewPanel()
}

function beginArtifactEdit() {
  if (!editableArtifact.value) return
  saveError.value = ''
  saveStatus.value = ''
  editBuffer.value = selectedArtifact.value?.raw_text || ''
  artifactEditMode.value = true
}

function cancelArtifactEdit() {
  editBuffer.value = selectedArtifact.value?.raw_text || ''
  artifactEditMode.value = false
  saveError.value = ''
  saveStatus.value = ''
}

function resetHistoryPanel() {
  artifactHistory.value = []
  artifactHistoryLoading.value = false
  artifactHistoryError.value = ''
  selectedHistoryVersion.value = ''
  selectedHistoryArtifact.value = null
  selectedHistoryDiff.value = null
  selectedHistoryLoading.value = false
  selectedHistoryError.value = ''
  labelDraft.value = ''
  labelStatus.value = ''
  labelError.value = ''
  pairDiffBeforeVersion.value = ''
  pairDiffAfterVersion.value = ''
  pairDiffResult.value = null
  pairDiffError.value = ''
}

function resetAuditPanel() {
  artifactAudit.value = []
  artifactAuditLoading.value = false
  artifactAuditError.value = ''
}

function resetClaimReviewPanel() {
  Object.keys(claimReviewDrafts).forEach((key) => delete claimReviewDrafts[key])
  claimSavingKey.value = ''
  claimReviewError.value = ''
  claimReviewStatus.value = ''
  researchClaimsPayload.value = null
}

function claimKey(claim) {
  return String(claim?.claim_id || `${claim?.source_ref || 'source'}:${claim?.claim || ''}`)
}

function hydrateClaimReviewDrafts() {
  if (artifactViewKind.value !== 'research_bundle') return
  researchClaimReviewRows.value.forEach((claim) => {
    const key = claimKey(claim)
    if (!claimReviewDrafts[key]) {
      claimReviewDrafts[key] = {
        status: claim.review_status || 'pending',
        note: claim.review_note || '',
        removedReason: claim.removed_reason || '',
      }
    } else {
      claimReviewDrafts[key].status = claim.review_status || claimReviewDrafts[key].status || 'pending'
      claimReviewDrafts[key].note = claim.review_note || claimReviewDrafts[key].note || ''
      claimReviewDrafts[key].removedReason = claim.removed_reason || claimReviewDrafts[key].removedReason || ''
    }
  })
}

async function refreshResearchClaims() {
  if (artifactViewKind.value !== 'research_bundle' || !selectedArtifact.value?.ref) return
  try {
    researchClaimsPayload.value = await getGugaArtifactClaims(selectedArtifact.value.ref)
    hydrateClaimReviewDrafts()
  } catch (error) {
    claimReviewError.value = formatApiError(error)
  }
}

async function saveClaimReview(claim) {
  const key = claimKey(claim)
  const draft = claimReviewDrafts[key]
  if (!selectedArtifact.value?.ref || !draft) return
  claimSavingKey.value = key
  claimReviewError.value = ''
  claimReviewStatus.value = ''
  try {
    const result = await saveGugaClaimReview(
      selectedArtifact.value.ref,
      key,
      draft.status || 'pending',
      draft.note || '',
      draft.removedReason || '',
      artifactExpectedVersion.value,
      currentThreadId.value
    )
    selectedArtifact.value = await getGugaArtifact(selectedArtifact.value.ref)
    researchClaimsPayload.value = null
    editBuffer.value = selectedArtifact.value.raw_text || ''
    hydrateClaimReviewDrafts()
    await refreshResearchClaims()
    await Promise.all([
      refreshArtifactHistory(),
      refreshArtifactAudit(),
      syncCurrentState(),
    ])
    claimReviewStatus.value = `已保存：${claimReviewStatusLabel(result.new_status)}`
  } catch (error) {
    claimReviewError.value = formatApiError(error)
  } finally {
    claimSavingKey.value = ''
  }
}

async function refreshArtifactHistory() {
  artifactHistory.value = []
  selectedHistoryVersion.value = ''
  selectedHistoryArtifact.value = null
  selectedHistoryDiff.value = null
  artifactHistoryError.value = ''
  if (!historyAvailable.value || !selectedArtifact.value?.ref) return
  artifactHistoryLoading.value = true
  try {
    const data = await getGugaArtifactHistory(selectedArtifact.value.ref)
    artifactHistory.value = data.history || []
    if (!pairDiffAfterVersion.value && artifactExpectedVersion.value) {
      pairDiffAfterVersion.value = artifactExpectedVersion.value
    }
    if (!pairDiffBeforeVersion.value && artifactHistory.value[0]?.version) {
      pairDiffBeforeVersion.value = artifactHistory.value[0].version
    }
  } catch (error) {
    artifactHistoryError.value = formatApiError(error)
  } finally {
    artifactHistoryLoading.value = false
  }
}

async function refreshArtifactAudit() {
  artifactAudit.value = []
  artifactAuditError.value = ''
  if (!selectedArtifact.value?.ref) return
  artifactAuditLoading.value = true
  try {
    const data = await getGugaArtifactAudit(selectedArtifact.value.ref)
    artifactAudit.value = data.audit || []
  } catch (error) {
    artifactAuditError.value = formatApiError(error)
  } finally {
    artifactAuditLoading.value = false
  }
}

async function selectHistoryVersion(version) {
  if (!selectedArtifact.value?.ref || !version) return
  selectedHistoryVersion.value = version
  const item = artifactHistory.value.find((candidate) => candidate.version === version)
  labelDraft.value = item?.version_label || ''
  labelStatus.value = ''
  labelError.value = ''
  selectedHistoryLoading.value = true
  selectedHistoryError.value = ''
  selectedHistoryArtifact.value = null
  selectedHistoryDiff.value = null
  try {
    const [historyArtifact, diff] = await Promise.all([
      getGugaArtifactHistoryVersion(selectedArtifact.value.ref, version),
      getGugaArtifactDiff(selectedArtifact.value.ref, version),
    ])
    selectedHistoryArtifact.value = historyArtifact
    selectedHistoryDiff.value = diff
  } catch (error) {
    selectedHistoryError.value = formatApiError(error)
  } finally {
    selectedHistoryLoading.value = false
  }
}

async function saveSelectedVersionLabel() {
  if (!selectedArtifact.value?.ref || !selectedHistoryVersion.value || !labelDraft.value) return
  isLabelingVersion.value = true
  labelStatus.value = ''
  labelError.value = ''
  try {
    await labelGugaArtifactVersion(
      selectedArtifact.value.ref,
      selectedHistoryVersion.value,
      labelDraft.value,
      artifactChangeReason.value || '人工标记版本'
    )
    labelStatus.value = '版本标签已保存'
    await Promise.all([
      refreshArtifactHistory(),
      refreshArtifactAudit(),
    ])
  } catch (error) {
    labelError.value = formatApiError(error)
  } finally {
    isLabelingVersion.value = false
  }
}

async function loadPairDiff() {
  if (!selectedArtifact.value?.ref || !pairDiffBeforeVersion.value || !pairDiffAfterVersion.value) return
  isPairDiffLoading.value = true
  pairDiffError.value = ''
  pairDiffResult.value = null
  try {
    pairDiffResult.value = await getGugaArtifactVersionDiff(
      selectedArtifact.value.ref,
      pairDiffBeforeVersion.value,
      pairDiffAfterVersion.value
    )
  } catch (error) {
    pairDiffError.value = formatApiError(error)
  } finally {
    isPairDiffLoading.value = false
  }
}

async function rollbackSelectedHistory() {
  if (!selectedArtifact.value?.ref || !selectedHistoryVersion.value || isRollingBack.value) return
  const reason = window.prompt(
    '请输入回滚原因。系统会先备份当前版本到 .history，然后用所选历史版本覆盖当前 artifact。',
    artifactChangeReason.value || '回滚到更稳定的历史版本'
  )
  if (reason === null) return
  const confirmed = window.confirm('确认回滚？当前版本会先生成备份，并在审计时间线里记录回滚原因。')
  if (!confirmed) return
  isRollingBack.value = true
  saveError.value = ''
  saveStatus.value = ''
  try {
    const result = await rollbackGugaArtifact(
      selectedArtifact.value.ref,
      selectedHistoryVersion.value,
      reason || '回滚到历史版本',
      artifactVersionLabel.value || '回滚版本'
    )
    saveStatus.value = `回滚成功 · ${formatBytes(result.size_bytes)}`
    lastSavedAt.value = new Date(result.mtime).toLocaleTimeString()
    selectedArtifact.value = await getGugaArtifact(selectedArtifact.value.ref)
    editBuffer.value = selectedArtifact.value.raw_text || ''
    artifactEditMode.value = false
    if (['article', 'platform_draft'].includes(artifactViewKind.value)) {
      localDirtyRefs.value = new Set([...localDirtyRefs.value, selectedArtifact.value.ref])
    }
    await Promise.all([
      refreshArtifactHistory(),
      refreshArtifactAudit(),
    ])
    if (currentThreadId.value) await syncCurrentState()
  } catch (error) {
    saveError.value = formatApiError(error)
  } finally {
    isRollingBack.value = false
  }
}

async function saveArtifactEdit() {
  if (!selectedArtifact.value || !editableArtifact.value) return
  saveError.value = ''
  saveStatus.value = ''
  if (selectedArtifact.value.extension === '.json') {
    try {
      JSON.parse(editBuffer.value)
    } catch (error) {
      saveError.value = `JSON 格式不合法：${error.message}`
      return
    }
  }

  isSavingArtifact.value = true
  try {
    const result = await saveGugaArtifact(
      selectedArtifact.value.ref,
      editBuffer.value,
      artifactExpectedVersion.value,
      artifactChangeReason.value || '本地人工保存',
      artifactVersionLabel.value
    )
    saveStatus.value = `保存成功 · ${formatBytes(result.size_bytes)}`
    lastSavedAt.value = new Date(result.mtime).toLocaleTimeString()
    localDirtyRefs.value = new Set([...localDirtyRefs.value, selectedArtifact.value.ref])
    selectedArtifact.value = await getGugaArtifact(selectedArtifact.value.ref)
    editBuffer.value = selectedArtifact.value.raw_text || ''
    artifactEditMode.value = false
    artifactChangeReason.value = ''
    await Promise.all([
      refreshArtifactHistory(),
      refreshArtifactAudit(),
    ])
    if (currentThreadId.value) await syncCurrentState()
  } catch (error) {
    saveError.value = formatApiError(error)
  } finally {
    isSavingArtifact.value = false
  }
}

async function rebuildCurrentPackage() {
  if (!currentThreadId.value || isRebuildingPackage.value) return
  rebuildStatus.value = ''
  saveError.value = ''
  isRebuildingPackage.value = true
  try {
    const reason = artifactChangeReason.value || '正文或平台草稿更新后重建发布包'
    const result = await rebuildGugaPackage(currentThreadId.value, reason, artifactVersionLabel.value || '发布前版本')
    refs.publish_package_ref = result.publish_package_ref || refs.publish_package_ref
    publishTargets.value = result.publish_targets || publishTargets.value
    rebuildStatus.value = '发布包已重建'
    localDirtyRefs.value = new Set()
    await syncCurrentState()
    if (selectedArtifactKey.value === 'publish_package_ref' || artifactViewKind.value === 'publish_package') {
      await openArtifact({ key: 'publish_package_ref', value: refs.publish_package_ref })
    } else {
      await refreshArtifactAudit()
    }
    await refreshList()
  } catch (error) {
    saveError.value = formatApiError(error)
  } finally {
    isRebuildingPackage.value = false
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
  refs.article_ref = values.article_ref || refs.article_ref
  refs.platform_draft_refs = values.platform_draft_refs || refs.platform_draft_refs || {}
  refs.quality_report_ref = values.quality_report_ref || refs.quality_report_ref
  refs.visual_plan_ref = values.visual_plan_ref || refs.visual_plan_ref
  refs.publish_package_ref = values.publish_package_ref || refs.publish_package_ref
  qualitySummary.value = values.quality_summary || qualitySummary.value || {}
  workflowPrePublishGate.value = values.pre_publish_gate || values.prePublishGate || workflowPrePublishGate.value || {}
  providerStatus.value = values.provider_status || values.providerStatus || providerStatus.value || {}
  generatedAssets.value = values.generated_assets || generatedAssets.value || []
  publishTargets.value = values.publish_targets || publishTargets.value || []
  reviewDecision.value = values.review_decision || reviewDecision.value || {}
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
  providerStatus.value = {}
  generatedAssets.value = []
  publishTargets.value = []
  reviewDecision.value = {}
  errors.value = []
  refs.research_bundle_ref = ''
  refs.article_ref = ''
  refs.quality_report_ref = ''
  refs.visual_plan_ref = ''
  refs.publish_package_ref = ''
  refs.platform_draft_refs = {}
  resetArtifactViewer()
}

function formatApiError(error) {
  const detail = error?.response?.data?.detail
  if (detail) return typeof detail === 'string' ? detail : JSON.stringify(detail)
  if (error?.message === 'Network Error' || error?.code === 'ERR_NETWORK') {
    return '无法连接后端。请先启动 FastAPI；本机如 8001 被 Windows 排除，可用 8201 并设置 VITE_API_BASE_URL。'
  }
  return error?.message || '未知 API 错误'
}

onMounted(() => {
  refreshList()
  refreshProviderDiagnostics({ quiet: true })
  loadKnowledgeLayers()
  loadStructuredEntities()
  loadStructuredRelationships()
})
</script>

<style scoped>
.guga-preview-shell {
  --ink: #171715;
  --muted: #686963;
  --paper: #f6f3eb;
  --panel: #fffdf7;
  --line: #d8d3c4;
  --line-strong: #2c2c28;
  --blue: #1f58d6;
  --teal: #0c7b73;
  --gold: #b87324;
  --red: #b43d32;
  --green: #32784a;
  min-height: 100vh;
  background:
    linear-gradient(90deg, rgba(23, 23, 21, 0.04) 1px, transparent 1px),
    linear-gradient(0deg, rgba(23, 23, 21, 0.04) 1px, transparent 1px),
    var(--paper);
  background-size: 28px 28px;
  color: var(--ink);
  font-family: "Microsoft YaHei", "Noto Sans SC", "Segoe UI", sans-serif;
  padding: 24px;
}

.preview-header,
.control-band {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(320px, 0.65fr);
  gap: 20px;
  align-items: stretch;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: rgba(255, 253, 247, 0.9);
  box-shadow: 8px 8px 0 rgba(23, 23, 21, 0.12);
  padding: 24px;
}

.control-band {
  margin-top: 18px;
  box-shadow: none;
}

.eyebrow,
.panel-kicker {
  color: var(--gold);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0;
  text-transform: uppercase;
}

.header-copy h1 {
  margin-top: 8px;
  font-size: 36px;
  line-height: 1.15;
  letter-spacing: 0;
}

.header-desc {
  max-width: 860px;
  margin-top: 12px;
  color: var(--muted);
  font-size: 15px;
  line-height: 1.8;
}

.status-strip,
.metrics-band {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.metrics-band {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 20px;
}

.status-tile,
.metric-cell,
.rail-section,
.topic-board,
.state-ledger,
.review-panel,
.error-banner {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
}

.status-tile,
.metric-cell {
  min-height: 106px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.status-tile.warning,
.error-banner {
  border-color: rgba(180, 61, 50, 0.42);
  background: #fff7f2;
}

.status-label,
.metric-cell span,
.section-heading span,
.stage-tag,
.topic-title-line em,
.recent-box span,
.start-box label,
.visual-choice span,
.asset-row span {
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
}

.status-tile strong,
.metric-cell strong {
  font-size: 20px;
  line-height: 1.1;
  overflow-wrap: anywhere;
}

.metric-cell strong {
  font-size: 22px;
}

.status-tile small,
.metric-cell small {
  color: var(--muted);
  font-size: 12px;
  overflow-wrap: anywhere;
}

.error-banner {
  margin-top: 18px;
  padding: 14px 16px;
}

.error-banner p {
  margin-top: 5px;
  color: var(--red);
  font-size: 13px;
  line-height: 1.55;
}

.start-box,
.recent-box {
  min-width: 0;
}

.start-box label,
.recent-box span {
  display: block;
  margin-bottom: 8px;
}

.start-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
}

input,
textarea,
select {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: #fbfaf5;
  color: var(--ink);
  font: inherit;
  font-size: 14px;
}

input {
  min-height: 42px;
  padding: 0 12px;
}

select {
  min-height: 38px;
  padding: 0 10px;
}

textarea {
  resize: vertical;
  min-height: 96px;
  padding: 10px 12px;
  line-height: 1.55;
}

button {
  border: 1px solid var(--line-strong);
  border-radius: 7px;
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  font-weight: 800;
  transition: transform 0.15s ease, box-shadow 0.15s ease, opacity 0.15s ease;
}

button:not(:disabled):hover {
  transform: translateY(-1px);
  box-shadow: 3px 3px 0 rgba(23, 23, 21, 0.12);
}

button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.primary-button,
.ghost-button,
.danger-button {
  min-height: 40px;
  padding: 0 14px;
}

.primary-button {
  background: #20221e;
  color: #f8f4e9;
}

.ghost-button {
  background: #fbfaf5;
  color: var(--ink);
}

.danger-button {
  background: #fff3ef;
  color: var(--red);
  border-color: rgba(180, 61, 50, 0.7);
}

.recent-box {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-content: start;
}

.recent-box span {
  width: 100%;
  margin-bottom: 0;
}

.provider-smoke-panel {
  width: 100%;
  border: 1px solid rgba(45, 77, 146, 0.18);
  border-radius: 8px;
  background: #f7f9ff;
  padding: 10px;
}

.smoke-head {
  display: grid;
  gap: 2px;
  margin-bottom: 8px;
}

.smoke-head span {
  width: auto;
  color: var(--ink);
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0;
  text-transform: uppercase;
}

.smoke-head small,
.smoke-status,
.smoke-error,
.smoke-empty {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.provider-mode-detail {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px;
  margin: 8px 0 10px;
}

.provider-mode-detail div {
  min-width: 0;
  border: 1px solid rgba(45, 77, 146, 0.16);
  border-radius: 8px;
  background: #fffef9;
  padding: 8px;
}

.provider-mode-detail .wide {
  grid-column: 1 / -1;
}

.provider-mode-detail span {
  display: block;
  width: auto;
  color: var(--muted);
  font-size: 10px;
  font-weight: 900;
  letter-spacing: 0;
  overflow-wrap: anywhere;
  text-transform: uppercase;
}

.provider-mode-detail strong {
  display: block;
  margin-top: 3px;
  color: var(--ink);
  font-size: 13px;
}

.provider-mode-detail p {
  margin: 5px 0 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.smoke-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.smoke-status,
.smoke-error {
  margin: 8px 0 0;
}

.smoke-error {
  color: var(--red);
}

.thread-chip {
  min-height: 32px;
  max-width: 180px;
  padding: 0 9px;
  border-color: var(--line);
  background: #fbfaf5;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.thread-chip.active {
  border-color: var(--blue);
  color: var(--blue);
}

.workbench-layout {
  display: grid;
  grid-template-columns: minmax(270px, 0.78fr) minmax(430px, 1.45fr) minmax(300px, 0.82fr);
  gap: 16px;
  margin-top: 16px;
  align-items: start;
}

.graph-panel,
.center-panel,
.right-rail {
  min-width: 0;
}

.graph-panel {
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: #1f211d;
  color: #f8f4e9;
  padding: 16px;
}

.section-heading,
.panel-header,
.topic-title-line {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.section-heading {
  margin-bottom: 14px;
}

.section-heading strong {
  font-size: 13px;
  overflow-wrap: anywhere;
}

.graph-panel .section-heading span,
.graph-panel .stage-row p,
.graph-panel .stage-tag {
  color: #c7c2b6;
}

.stage-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin: 0;
  padding: 0;
}

.stage-row {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr) auto;
  gap: 10px;
  align-items: start;
  border: 1px solid rgba(248, 244, 233, 0.14);
  border-radius: 8px;
  padding: 10px;
  background: rgba(255, 255, 255, 0.03);
}

.stage-row.done {
  border-color: rgba(50, 120, 74, 0.55);
}

.stage-row.active {
  border-color: rgba(184, 115, 36, 0.9);
  background: rgba(184, 115, 36, 0.12);
}

.stage-row.waiting {
  opacity: 0.68;
}

.stage-code {
  width: 28px;
  height: 28px;
  border: 1px solid rgba(248, 244, 233, 0.28);
  border-radius: 6px;
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 800;
}

.stage-row strong {
  display: block;
  font-size: 13px;
  line-height: 1.45;
}

.stage-row p {
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.55;
}

.stage-tag {
  padding: 3px 6px;
  border: 1px solid rgba(248, 244, 233, 0.2);
  border-radius: 6px;
}

.center-panel,
.right-rail {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.topic-board,
.state-ledger,
.rail-section {
  padding: 16px;
}

.panel-header {
  margin-bottom: 14px;
}

.panel-header h2 {
  margin-top: 3px;
  font-size: 18px;
  line-height: 1.35;
}

.selected-pill {
  border: 1px solid rgba(12, 123, 115, 0.42);
  border-radius: 999px;
  color: var(--teal);
  font-size: 12px;
  font-weight: 800;
  padding: 5px 9px;
  white-space: nowrap;
}

.topic-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.topic-card {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
}

.topic-card.selected {
  border-color: var(--blue);
  box-shadow: inset 4px 0 0 var(--blue);
}

.topic-select {
  width: 100%;
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
  border: 0;
  background: transparent;
  text-align: left;
  padding: 12px;
}

.topic-score {
  min-height: 70px;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  display: grid;
  place-items: center;
  align-content: center;
  background: #20221e;
  color: #f8f4e9;
}

.topic-score strong {
  font-size: 26px;
  line-height: 1;
}

.topic-score small {
  color: #c7c2b6;
  font-size: 11px;
  font-weight: 700;
}

.topic-body {
  min-width: 0;
  display: block;
}

.topic-title-line strong {
  min-width: 0;
  font-size: 16px;
  line-height: 1.45;
}

.topic-title-line em {
  border: 1px solid var(--line);
  border-radius: 999px;
  font-style: normal;
  padding: 3px 7px;
  white-space: nowrap;
}

.topic-angle {
  display: block;
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.65;
}

.score-bars {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  margin-top: 10px;
}

.score-bars span {
  position: relative;
  overflow: hidden;
  min-height: 24px;
  border: 1px solid var(--line);
  border-radius: 6px;
  color: var(--ink);
  font-size: 11px;
  font-weight: 800;
  padding: 4px 6px;
  background: #efece1;
}

.score-bars span::before {
  content: "";
  position: absolute;
  inset: 0 auto 0 0;
  width: var(--width);
  background: rgba(31, 88, 214, 0.14);
  z-index: 0;
}

.action-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
}

.action-row span {
  color: var(--muted);
  font-size: 12px;
  overflow-wrap: anywhere;
}

.empty-state {
  border: 1px dashed var(--line);
  border-radius: 8px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  color: var(--muted);
  background: #fbfaf5;
}

.empty-state strong {
  color: var(--ink);
}

.empty-state.slim {
  padding: 12px;
  font-size: 13px;
}

.ref-table {
  display: flex;
  flex-direction: column;
  border-top: 1px solid var(--line);
}

.ref-row {
  display: grid;
  grid-template-columns: 155px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid var(--line);
}

.ref-row span {
  color: var(--muted);
  font-size: 12px;
  font-weight: 800;
}

.ref-row code,
.review-panel small {
  min-width: 0;
  overflow-wrap: anywhere;
  color: var(--blue);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 12px;
}

.small-button {
  min-height: 30px;
  padding: 0 10px;
  background: #f3f6ff;
  color: var(--blue);
  border-color: rgba(31, 88, 214, 0.42);
  white-space: nowrap;
}

.review-board {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.review-panel {
  min-height: 138px;
  padding: 14px;
  display: grid;
  grid-template-columns: 12px minmax(0, 1fr);
  gap: 10px;
}

.interrupt-dot,
.provider-light {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  margin-top: 5px;
  background: var(--muted);
}

.interrupt-dot.done,
.provider-light.ok {
  background: var(--green);
}

.interrupt-dot.active {
  background: var(--gold);
}

.provider-light.warning {
  background: var(--red);
}

.review-panel h3 {
  font-size: 15px;
  line-height: 1.35;
}

.review-panel p {
  margin-top: 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.review-panel small {
  display: block;
  margin-top: 10px;
}

.review-actions textarea {
  margin-bottom: 10px;
}

.review-buttons {
  display: grid;
  grid-template-columns: 1fr 1fr 0.8fr;
  gap: 8px;
}

.provider-list,
.quality-list,
.package-list,
.asset-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.provider-row {
  display: grid;
  grid-template-columns: 12px minmax(0, 1fr);
  gap: 10px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 9px;
}

.provider-row:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}

.provider-row strong,
.quality-list strong,
.visual-choice strong,
.asset-row strong {
  font-size: 13px;
}

.provider-row p,
.visual-choice p {
  margin-top: 3px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.smoke-result-list {
  border-top: 1px solid var(--line);
  margin-top: 12px;
  padding-top: 12px;
}

.inline-heading {
  margin-bottom: 8px;
}

.smoke-result-items {
  display: grid;
  gap: 8px;
}

.smoke-result-card {
  border: 1px solid rgba(23, 23, 21, 0.08);
  border-radius: 8px;
  background: #fffef9;
  padding: 9px;
}

.smoke-result-card div {
  display: grid;
  grid-template-columns: 12px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
}

.smoke-result-card p {
  margin: 6px 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.smoke-result-card .smoke-result-detail {
  color: var(--ink);
}

.smoke-result-card code {
  display: block;
  max-width: 100%;
  overflow: hidden;
  color: var(--blue);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quality-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.quality-list li {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 8px;
  color: var(--muted);
  font-size: 13px;
}

.quality-list li:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}

.quality-list strong {
  color: var(--ink);
}

.visual-route {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.visual-choice,
.asset-row {
  border: 1px solid rgba(31, 88, 214, 0.3);
  border-radius: 8px;
  padding: 11px;
  background: #f3f6ff;
}

.visual-choice strong,
.asset-row strong {
  display: block;
  margin-top: 4px;
  color: var(--blue);
}

.asset-row span {
  display: block;
  margin-top: 4px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.package-list span {
  border: 1px solid var(--line);
  border-radius: 6px;
  background: #fbfaf5;
  color: var(--ink);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 12px;
  padding: 8px 9px;
  overflow-wrap: anywhere;
}

.artifact-viewer {
  overflow: visible;
}

.artifact-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.artifact-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 10px;
}

.compact-button {
  min-height: 30px;
  padding: 0 10px;
  font-size: 12px;
}

.edit-state-banner {
  border: 1px solid var(--line);
  border-radius: 8px;
  margin-bottom: 9px;
  padding: 8px 10px;
  font-size: 12px;
  font-weight: 800;
}

.edit-state-banner.dirty {
  border-color: rgba(184, 115, 36, 0.48);
  background: #fff8ec;
  color: var(--gold);
}

.edit-state-banner.saved {
  border-color: rgba(50, 120, 74, 0.42);
  background: #f2fbf4;
  color: var(--green);
}

.edit-state-banner.review {
  border-color: rgba(31, 88, 214, 0.34);
  background: #f3f6ff;
  color: var(--blue);
}

.governance-controls {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(140px, 0.75fr);
  gap: 8px;
  margin-bottom: 10px;
}

.governance-controls label,
.label-row {
  min-width: 0;
}

.governance-controls label span {
  display: block;
  margin-bottom: 5px;
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  text-transform: uppercase;
}

.governance-controls input,
.governance-controls select {
  min-height: 36px;
  font-size: 12px;
}

.artifact-meta {
  display: grid;
  gap: 5px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
}

.artifact-meta span,
.publish-group span,
.quality-badge span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  text-transform: uppercase;
}

.artifact-meta strong {
  font-size: 14px;
  overflow-wrap: anywhere;
}

.artifact-meta code,
.publish-rows code {
  min-width: 0;
  overflow-wrap: anywhere;
  color: var(--blue);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
}

.artifact-provider-meta {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 8px;
  margin: 10px 0;
}

.artifact-provider-meta div {
  border: 1px solid rgba(36, 86, 198, 0.16);
  border-radius: 8px;
  background: #f8fbff;
  padding: 8px;
}

.artifact-provider-meta span {
  display: block;
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
}

.artifact-provider-meta strong {
  display: block;
  margin-top: 3px;
  color: var(--ink);
  font-size: 12px;
  overflow-wrap: anywhere;
}

.artifact-error {
  border: 1px solid rgba(180, 61, 50, 0.45);
  border-radius: 8px;
  background: #fff7f2;
  padding: 12px;
}

.artifact-error strong {
  color: var(--red);
  font-size: 13px;
}

.artifact-error p {
  margin-top: 5px;
  color: var(--red);
  font-size: 12px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.article-preview,
.research-artifact,
.artifact-pre,
.artifact-editor,
.quality-artifact,
.visual-plan-list,
.publish-artifact {
  max-height: 520px;
  overflow: auto;
}

.artifact-editor {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.artifact-edit-area {
  min-height: 420px;
  max-height: 520px;
  resize: vertical;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: #fffefb;
  color: var(--ink);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 12px;
  line-height: 1.65;
  padding: 12px;
  white-space: pre-wrap;
}

.artifact-edit-area.json {
  background: #20221e;
  color: #f8f4e9;
}

.artifact-editor small {
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
}

.article-preview {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffefb;
  padding: 16px;
}

.article-block {
  color: var(--ink);
  font-size: 13px;
  line-height: 1.75;
  overflow-wrap: anywhere;
}

.article-block + .article-block {
  margin-top: 9px;
}

.article-block.h1,
.article-block.h2,
.article-block.h3 {
  color: var(--line-strong);
  font-weight: 900;
  line-height: 1.35;
}

.article-block.h1 {
  font-size: 21px;
}

.article-block.h2 {
  font-size: 17px;
  border-top: 1px solid var(--line);
  padding-top: 12px;
}

.article-block.h3 {
  font-size: 15px;
}

.article-block.li {
  border-left: 3px solid rgba(31, 88, 214, 0.35);
  padding-left: 9px;
  color: var(--muted);
}

.research-artifact {
  display: grid;
  gap: 12px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #f8fbff;
  padding: 14px;
}

.research-artifact-head {
  display: grid;
  gap: 5px;
}

.research-artifact-head span,
.research-section > h3,
.research-section article > span {
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
  text-transform: uppercase;
}

.research-artifact-head strong {
  color: var(--ink);
  font-size: 14px;
  line-height: 1.55;
}

.research-summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.research-summary-grid div {
  border: 1px solid rgba(31, 88, 214, 0.14);
  border-radius: 8px;
  background: #fff;
  padding: 9px;
}

.research-summary-grid span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.research-summary-grid strong {
  display: block;
  margin-top: 4px;
  font-size: 15px;
}

.research-section {
  display: grid;
  gap: 8px;
  border-top: 1px solid rgba(31, 88, 214, 0.14);
  padding-top: 10px;
}

.research-section.danger {
  border-top-color: rgba(180, 61, 50, 0.18);
}

.research-section article {
  display: grid;
  gap: 5px;
  border: 1px solid rgba(31, 88, 214, 0.12);
  border-radius: 8px;
  background: #fff;
  padding: 10px;
}

.research-section.danger article {
  border-color: rgba(180, 61, 50, 0.18);
  background: #fff8f4;
}

.research-section strong,
.research-section p,
.research-section small,
.research-section code {
  min-width: 0;
  overflow-wrap: anywhere;
}

.research-section strong {
  font-size: 13px;
  line-height: 1.4;
}

.research-section p,
.research-section small {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.research-section code {
  color: var(--blue);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
}

.claim-governance-note {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.research-section article.claim-review-row {
  gap: 10px;
}

.claim-review-main {
  display: grid;
  gap: 5px;
}

.claim-review-controls {
  display: grid;
  grid-template-columns: minmax(120px, 0.7fr) minmax(180px, 1fr);
  gap: 8px;
  align-items: end;
}

.claim-review-controls label {
  display: grid;
  gap: 5px;
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.claim-review-controls select,
.claim-review-controls textarea {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fdfcf7;
  color: var(--ink);
  font: inherit;
  font-size: 12px;
  padding: 8px;
  resize: vertical;
}

.claim-review-save {
  min-height: 36px;
  justify-self: start;
}

.artifact-pre,
.visual-plan-card pre {
  margin: 0;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #20221e;
  color: #f8f4e9;
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
  line-height: 1.65;
  padding: 12px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.quality-artifact,
.visual-plan-list,
.publish-artifact {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.quality-badge-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.quality-badge {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 9px;
}

.quality-badge strong {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.quality-badge.pass {
  border-color: rgba(50, 120, 74, 0.45);
  background: #f2fbf4;
}

.quality-badge.review {
  border-color: rgba(184, 115, 36, 0.48);
  background: #fff8ec;
}

.quality-badge.fail {
  border-color: rgba(180, 61, 50, 0.45);
  background: #fff7f2;
}

.pre-publish-detail {
  display: grid;
  gap: 10px;
  border-color: rgba(31, 88, 214, 0.22);
  background: #f8fbff;
}

.pre-publish-detail-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.pre-publish-detail-head span,
.gate-reason-list h3,
.gate-claim-groups h3,
.gate-claim-group > span,
.gate-reason span {
  color: var(--blue);
  font-size: 11px;
  font-weight: 900;
  text-transform: uppercase;
}

.pre-publish-detail-head strong {
  font-size: 14px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.gate-detail-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.gate-detail-grid div {
  border: 1px solid rgba(31, 88, 214, 0.13);
  border-radius: 8px;
  background: #fff;
  padding: 8px;
}

.gate-detail-grid span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 900;
}

.gate-detail-grid strong {
  display: block;
  min-width: 0;
  margin-top: 4px;
  overflow-wrap: anywhere;
  font-size: 12px;
  line-height: 1.45;
}

.gate-reason-list,
.gate-claim-groups {
  display: grid;
  gap: 8px;
}

.gate-reason,
.gate-claim-group,
.gate-claim-row {
  border: 1px solid rgba(31, 88, 214, 0.13);
  border-radius: 8px;
  background: #fff;
  padding: 9px;
}

.gate-reason.blocked,
.gate-claim-group.fail {
  border-color: rgba(180, 61, 50, 0.26);
  background: #fff7f2;
}

.gate-reason.warning,
.gate-claim-group.review {
  border-color: rgba(184, 115, 36, 0.28);
  background: #fff8ec;
}

.gate-reason p,
.gate-claim-row p,
.gate-claim-row code {
  margin-top: 4px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.gate-claim-group {
  display: grid;
  gap: 7px;
}

.gate-claim-row strong {
  display: block;
  min-width: 0;
  overflow-wrap: anywhere;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.45;
}

.gate-claim-row code {
  display: block;
  color: var(--blue);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
}

.visual-plan-card,
.publish-group {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 11px;
}

.visual-plan-card span,
.visual-plan-card p,
.publish-group p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.visual-plan-card strong {
  display: block;
  margin: 4px 0;
  color: var(--blue);
  font-size: 14px;
}

.visual-plan-card pre {
  max-height: 180px;
  margin-top: 8px;
  overflow: auto;
}

.publish-groups,
.publish-rows {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.publish-group h3 {
  margin-bottom: 8px;
  font-size: 14px;
  line-height: 1.3;
}

.publish-rows div {
  display: grid;
  grid-template-columns: 82px minmax(0, 1fr);
  gap: 8px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 7px;
}

.publish-rows div:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}

.image-artifact {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
}

.image-artifact img {
  display: block;
  width: 100%;
  max-height: 360px;
  object-fit: contain;
  border-radius: 6px;
}

.image-artifact p {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.history-panel {
  border-top: 1px solid var(--line);
  padding-top: 12px;
}

.history-header,
.history-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.history-header span,
.history-actions span {
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  text-transform: uppercase;
}

.history-header strong {
  display: block;
  margin-top: 3px;
  font-size: 13px;
}

.history-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.82fr) minmax(0, 1fr);
  gap: 10px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  max-height: 420px;
  overflow: auto;
}

.history-item {
  display: grid;
  gap: 4px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  color: var(--ink);
  padding: 9px;
  text-align: left;
}

.history-item.active {
  border-color: var(--blue);
  background: #f3f6ff;
}

.history-item strong,
.history-item span,
.history-item small {
  min-width: 0;
  overflow-wrap: anywhere;
}

.history-item strong {
  font-size: 12px;
}

.history-item em {
  justify-self: start;
  border: 1px solid rgba(31, 88, 214, 0.32);
  border-radius: 999px;
  background: #f3f6ff;
  color: var(--blue);
  font-size: 11px;
  font-style: normal;
  font-weight: 900;
  padding: 2px 7px;
}

.history-item span,
.history-item small {
  color: var(--muted);
  font-size: 11px;
  line-height: 1.4;
}

.history-detail,
.history-version-view {
  min-width: 0;
}

.version-governance,
.audit-panel {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fffefb;
  padding: 10px;
}

.version-governance {
  margin-bottom: 10px;
}

.compact-history-header {
  margin-bottom: 8px;
}

.label-row,
.pair-diff-controls {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 7px;
  align-items: center;
}

.pair-diff-controls {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
  margin-top: 8px;
}

.label-row input,
.pair-diff-controls select {
  min-height: 32px;
  font-size: 12px;
}

.inline-status,
.inline-error {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  line-height: 1.4;
}

.inline-status {
  color: var(--green);
}

.inline-error {
  color: var(--red);
}

.pair-diff-box {
  margin-top: 10px;
}

.history-preview,
.diff-view {
  max-height: 220px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 8px;
}

.history-preview {
  margin: 0 0 10px;
  background: #fffefb;
  color: var(--ink);
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
  line-height: 1.55;
  padding: 10px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.diff-view {
  background: #20221e;
  color: #f8f4e9;
  font-family: "Cascadia Mono", "Consolas", monospace;
  font-size: 11px;
  line-height: 1.55;
}

.diff-view.pair {
  max-height: 260px;
}

.diff-line {
  min-height: 20px;
  padding: 2px 8px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.diff-line.add {
  background: rgba(50, 120, 74, 0.28);
  color: #dff7e6;
}

.diff-line.remove {
  background: rgba(180, 61, 50, 0.3);
  color: #ffe2de;
}

.diff-line.context {
  color: #c7c2b6;
}

.diff-line.meta {
  background: rgba(255, 255, 255, 0.06);
  color: #9fb4ff;
  font-weight: 800;
}

.audit-panel {
  border-top: 1px solid var(--line);
  margin-top: 2px;
}

.audit-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 360px;
  margin: 0;
  padding: 0;
  overflow: auto;
  list-style: none;
}

.audit-item {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfaf5;
  padding: 10px;
}

.audit-item div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  align-items: flex-start;
}

.audit-item strong {
  font-size: 12px;
}

.audit-item span,
.audit-item small,
.audit-item p {
  color: var(--muted);
  font-size: 11px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.audit-item p {
  margin: 6px 0 4px;
  color: var(--ink);
}

@media (max-width: 1180px) {
  .preview-header,
  .control-band,
  .workbench-layout {
    grid-template-columns: 1fr;
  }

  .status-strip,
  .review-board {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 760px) {
  .guga-preview-shell {
    padding: 14px;
  }

  .preview-header,
  .control-band {
    padding: 18px;
  }

  .header-copy h1 {
    font-size: 28px;
  }

  .status-strip,
  .metrics-band,
  .review-board,
  .score-bars,
  .review-buttons,
  .start-row {
    grid-template-columns: 1fr;
  }

  .topic-select {
    grid-template-columns: 1fr;
  }

  .topic-score {
    min-height: 62px;
  }

  .ref-row {
    grid-template-columns: 1fr;
  }

  .history-layout {
    grid-template-columns: 1fr;
  }

  .governance-controls,
  .pair-diff-controls,
  .label-row {
    grid-template-columns: 1fr;
  }

  .stage-row {
    grid-template-columns: 34px minmax(0, 1fr);
  }

  .stage-tag {
    grid-column: 2;
    justify-self: start;
  }
}

/* 私有知识库命中展示 */
.knowledge-hits-section { border-left: 3px solid #2575fc; }
.knowledge-hits-note { font-size: 12px; color: #666; margin: 4px 0 8px; }
.knowledge-hit-row { border: 1px solid #eee; border-radius: 6px; padding: 8px 10px; margin-bottom: 6px; }
.knowledge-hit-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.knowledge-hit-head strong { font-size: 13px; }
.knowledge-hit-score { font-size: 12px; font-weight: 600; color: #2575fc; }
.knowledge-hit-text { font-size: 12px; line-height: 1.5; margin: 4px 0; }
.knowledge-hit-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.knowledge-tag { font-size: 11px; background: #eef; color: #448; border-radius: 4px; padding: 1px 6px; }
.knowledge-category-tag { font-size: 11px; font-weight: 600; background: #2575fc; color: #fff; border-radius: 4px; padding: 1px 6px; }
.knowledge-doc-tag { font-size: 11px; background: #eef; color: #448; border-radius: 4px; padding: 1px 6px; }
.knowledge-hit-title-group { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.knowledge-hit-meta small { font-size: 11px; color: #999; flex-basis: 100%; margin-top: 2px; }

/* Task package 10: 推荐资料面板 */
.knowledge-recommend-box { margin-top: 12px; padding: 10px 12px; border: 1px solid #e3e8f0; border-radius: 8px; background: #fafbff; }
.knowledge-recommend-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.knowledge-use-toggle { display: flex; align-items: center; gap: 6px; font-size: 13px; color: #333; cursor: pointer; }
.knowledge-use-toggle input { cursor: pointer; }
.knowledge-recommend-list { margin-top: 8px; display: flex; flex-direction: column; gap: 6px; }
.knowledge-recommend-hint { font-size: 12px; color: #888; margin: 0 0 4px 0; }
.knowledge-recommend-item { display: flex; align-items: flex-start; gap: 8px; padding: 6px 8px; border: 1px solid #eef; border-radius: 6px; background: #fff; cursor: pointer; }
.knowledge-recommend-item:hover { border-color: #c8d4f0; }
.knowledge-recommend-item input { margin-top: 3px; cursor: pointer; }

/* Task package 14: 五层知识系统概览 */
.knowledge-layers-box { margin-top: 12px; padding: 10px 12px; border: 1px solid #e3e8f0; border-radius: 8px; background: #fafbff; }
.knowledge-layers-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.knowledge-layers-list { margin-top: 8px; display: flex; flex-direction: column; gap: 8px; }
.knowledge-layer-item { padding: 8px 10px; border: 1px solid #eef; border-radius: 6px; background: #fff; }
.knowledge-layer-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.knowledge-layer-index { font-size: 11px; font-weight: 700; background: #2575fc; color: #fff; border-radius: 4px; padding: 1px 6px; }
.knowledge-layer-name { font-size: 13px; }
.knowledge-layer-status { font-size: 11px; padding: 1px 6px; border-radius: 4px; }
.knowledge-layer-status.status-implemented { background: #e6f7ed; color: #1a7f3a; }
.knowledge-layer-status.status-partial { background: #fff7e6; color: #b8860b; }
.knowledge-layer-status.status-planned { background: #f0f0f0; color: #888; }
.knowledge-layer-desc { font-size: 12px; color: #555; margin: 4px 0 0 0; line-height: 1.5; }
.knowledge-layer-extra { margin-top: 6px; padding-top: 6px; border-top: 1px dashed #eee; }
.knowledge-layer-extra p { font-size: 12px; color: #666; margin: 2px 0; line-height: 1.5; }
.knowledge-recommend-text { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 0; }
.knowledge-recommend-text strong { font-size: 13px; color: #222; }
.knowledge-recommend-text em { font-size: 11px; color: #2575fc; font-style: normal; }
.knowledge-recommend-text code { font-size: 11px; color: #666; background: #f5f7fa; padding: 2px 6px; border-radius: 4px; word-break: break-all; }

/* Task package 15: 结构化知识（实体/关系） */
.structured-knowledge-box { margin-top: 12px; padding: 10px 12px; border: 1px solid #e3e8f0; border-radius: 8px; background: #fafbff; }
.structured-knowledge-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.structured-knowledge-title { font-size: 13px; font-weight: 600; color: #333; }
.structured-knowledge-tabs { display: flex; gap: 6px; }
.structured-knowledge-tabs .tab-active { background: #2575fc; color: #fff; border-color: #2575fc; }
.structured-tab-panel { margin-top: 10px; }
.entity-list, .relationship-list { display: flex; flex-direction: column; gap: 6px; max-height: 320px; overflow: auto; }
.entity-item, .relationship-item { padding: 8px 10px; border: 1px solid #eef; border-radius: 6px; background: #fff; }
.entity-item-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.entity-item-head strong { font-size: 13px; color: #222; }
.entity-type-badge { font-size: 11px; font-weight: 600; background: #eef; color: #448; border-radius: 4px; padding: 1px 6px; }
.entity-desc { font-size: 12px; color: #555; margin: 4px 0 0 0; line-height: 1.5; }
.entity-aliases { margin: 2px 0 0 0; }
.entity-aliases small { font-size: 11px; color: #888; }
.entity-item-actions, .relationship-item-actions { display: flex; gap: 6px; margin-top: 6px; }
.relationship-item-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 13px; color: #222; }
.rel-arrow { font-size: 11px; color: #2575fc; font-weight: 600; }
.relationship-desc { font-size: 12px; color: #555; margin: 4px 0 0 0; line-height: 1.5; }
.entity-form, .relationship-form { margin-top: 12px; padding: 10px; border: 1px dashed #d0d8e8; border-radius: 6px; background: #f9faff; }
.entity-form h4, .relationship-form h4 { margin: 0 0 8px 0; font-size: 13px; color: #333; }
.form-row { display: flex; flex-direction: column; gap: 4px; margin-bottom: 8px; }
.form-row label { font-size: 12px; color: #555; }
.form-row label em { color: #d33; font-style: normal; margin-left: 2px; }
.form-row input, .form-row select, .form-row textarea { font-size: 13px; padding: 6px 8px; border: 1px solid #d0d8e8; border-radius: 4px; background: #fff; }
.form-row textarea { resize: vertical; }
.form-actions { display: flex; gap: 6px; }
.compact-button { font-size: 12px; padding: 3px 10px; }
/* Task package 17: Agent 优化层样式 */
.layer-toolbar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; }
.filter-select { font-size: 12px; padding: 4px 8px; border: 1px solid #d0d8e8; border-radius: 4px; background: #fff; }
.entity-actions { display: flex; gap: 6px; margin-top: 6px; flex-wrap: wrap; }
.entity-actions .ghost-button { font-size: 12px; padding: 3px 10px; }
.entity-actions .ghost-button.danger { color: #d33; border-color: #e8d0d0; }
.status-pending { background: #fff3cd; color: #856404; }
.status-approved { background: #d4edda; color: #155724; }
.status-rejected { background: #f8d7da; color: #721c24; }
.status-applied { background: #cce5ff; color: #004085; }
.priority-high { background: #f8d7da; color: #721c24; }
.priority-medium { background: #fff3cd; color: #856404; }
.priority-low { background: #e2e3e5; color: #383d41; }
.opt-detail-panel { margin-top: 12px; padding: 12px; border: 1px solid #d0d8e8; border-radius: 6px; background: #f9faff; }
.opt-detail-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.opt-form-row { display: flex; gap: 16px; margin-bottom: 8px; }
.opt-form-row label { font-size: 13px; color: #333; display: flex; align-items: center; gap: 4px; }
.opt-textarea { width: 100%; font-size: 12px; font-family: 'Courier New', monospace; padding: 8px; border: 1px solid #d0d8e8; border-radius: 4px; background: #fff; resize: vertical; margin-bottom: 8px; box-sizing: border-box; }
.opt-config-block { background: #f5f5f5; padding: 8px; border-radius: 4px; font-size: 11px; font-family: 'Courier New', monospace; overflow: auto; max-height: 200px; white-space: pre-wrap; word-break: break-all; margin: 6px 0; }
.layer-status-implemented { background: #d4edda; color: #155724; }
</style>
