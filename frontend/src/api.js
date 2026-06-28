import axios from 'axios'

// 生产环境从 .env.production 读取 VITE_API_BASE_URL
// 开发环境走 Vite 代理（baseURL 为空时走相对路径）
const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  timeout: 120000 // 2分钟超时，因为 AI 生成需要时间
})

// ============== 认证相关 ==============

// 获取 token
export function getToken() {
  return localStorage.getItem('token')
}

// 设置 token
export function setToken(token) {
  localStorage.setItem('token', token)
}

// 移除 token
export function removeToken() {
  localStorage.removeItem('token')
}

// 检查是否已登录
export function isLoggedIn() {
  return !!getToken()
}

// 请求拦截器 - 自动添加 token
api.interceptors.request.use(
  config => {
    const token = getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => Promise.reject(error)
)

// 响应拦截器 - 401 时触发登出
api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      removeToken()
      // 触发自定义事件通知前端需要登录
      window.dispatchEvent(new CustomEvent('auth:logout'))
    }
    return Promise.reject(error)
  }
)

// 用户注册
export async function register(username, password) {
  const res = await api.post('/auth/register', { username, password })
  return res.data
}

// 用户登录
export async function login(username, password) {
  const res = await api.post('/auth/login', { username, password })
  if (res.data.access_token) {
    setToken(res.data.access_token)
  }
  return res.data
}

// 获取当前用户信息
export async function getCurrentUser() {
  const res = await api.get('/auth/me')
  return res.data
}

// 登出
export function logout() {
  removeToken()
}

// 启动工作流
export async function startWorkflow(topicDirection) {
  const res = await api.post('/workflow/start', {
    topic_direction: topicDirection
  })
  return res.data
}

// 获取工作流状态
export async function getWorkflowState(threadId) {
  const res = await api.get(`/workflow/state/${threadId}`)
  return res.data
}

// 恢复工作流 - 选择选题
export async function selectTopic(threadId, selectedTopic) {
  const res = await api.post(`/workflow/resume/${threadId}`, {
    action: 'select_topic',
    data: { selected_topic: selectedTopic }
  })
  return res.data
}

// 恢复工作流 - 审核通过
export async function approveArticle(threadId) {
  const res = await api.post(`/workflow/resume/${threadId}`, {
    action: 'approve'
  })
  return res.data
}

// 恢复工作流 - 审核驳回
export async function rejectArticle(threadId, feedback) {
  const res = await api.post(`/workflow/resume/${threadId}`, {
    action: 'reject',
    data: { feedback }
  })
  return res.data
}

// 获取工作流历史
export async function getWorkflowHistory(threadId) {
  const res = await api.get(`/workflow/history/${threadId}`)
  return res.data
}

// 获取所有工作流线程列表
export async function getAllThreads() {
  const res = await api.get('/workflow/threads')
  return res.data
}

// 删除工作流线程
export async function deleteThread(threadId) {
  const res = await api.delete(`/workflow/threads/${threadId}`)
  return res.data
}

// ============== 流式 API（仅用于文章生成场景） ==============
// 选题阶段和审核通过请使用普通接口 startWorkflow / approveArticle

/**
 * 流式启动工作流 - 选题阶段使用非流式结构化输出，包装成回调形式
 * @param {string} topicDirection - 主题方向
 * @param {Object} callbacks - 回调函数对象
 * @param {string} streamMode - 流模式（此场景下忽略，使用普通 API）
 */
// ============== Guga Content OS API ==============

export async function startGugaWorkflow(topicDirection, options = {}) {
  const res = await api.post('/guga-workflow/start', {
    topic_direction: topicDirection,
    use_knowledge: options.useKnowledge ?? null,
    selected_knowledge_hits: options.selectedKnowledgeHits ?? null
  })
  return res.data
}

export async function startRealGugaArticle(topicDirection, confirmCost = true, options = {}) {
  const res = await api.post('/guga-workflow/start-real-article', {
    topic_direction: topicDirection,
    confirm_cost: confirmCost,
    use_knowledge: options.useKnowledge ?? null,
    selected_knowledge_hits: options.selectedKnowledgeHits ?? null,
    workspace_id: options.workspaceId ?? null
  }, { timeout: 360000 })
  return res.data
}

export async function startRealGugaContentPackage(topicDirection, options = {}) {
  const res = await api.post('/guga-workflow/start-real-content-package', {
    topic_direction: topicDirection,
    confirm_cost: options.confirmCost ?? true,
    targets: options.targets || ['xiaohongshu', 'wechat', 'douyin', 'x-twitter'],
    generate_cover: options.generateCover ?? true,
    use_knowledge: options.useKnowledge ?? null,
    selected_knowledge_hits: options.selectedKnowledgeHits ?? null,
    workspace_id: options.workspaceId ?? null
  }, { timeout: 900000 })
  return res.data
}

export async function buildGugaAgentBrief(topicDirection, confirmCost = false, options = {}) {
  const res = await api.post('/guga-workflow/agent/brief', {
    topic_direction: topicDirection,
    confirm_cost: confirmCost,
    use_knowledge: options.useKnowledge ?? null,
    selected_knowledge_hits: options.selectedKnowledgeHits ?? null
  }, { timeout: 180000 })
  return res.data
}

export async function reviseGugaArtifactWithAgent(ref, feedback, options = {}) {
  const res = await api.post('/guga-workflow/artifact/revise', {
    ref,
    feedback,
    platform: options.platform || 'article',
    confirm_cost: options.confirmCost ?? true,
    version_label: options.versionLabel || '用户反馈修订版',
    expected_version: options.expectedVersion || null
  }, { timeout: 360000 })
  return res.data
}

export async function reviseGugaCoverWithAgent(visualPlanRef, platform, feedback, options = {}) {
  const res = await api.post('/guga-workflow/cover/revise', {
    visual_plan_ref: visualPlanRef,
    platform,
    feedback,
    regenerate_image: Boolean(options.regenerateImage),
    confirm_cost: options.confirmCost ?? Boolean(options.regenerateImage),
    version_label: options.versionLabel || '封面反馈修订版'
  }, { timeout: 360000 })
  return res.data
}

export async function listGugaWorkflows() {
  const res = await api.get('/guga-workflow/list')
  return res.data
}

export async function updateGugaWorkflowMetadata(threadId, payload = {}) {
  const res = await api.put(`/guga-workflow/task/${encodeURIComponent(threadId)}/metadata`, payload)
  return res.data
}

export async function duplicateGugaWorkflow(threadId, title = '') {
  const res = await api.post(`/guga-workflow/task/${encodeURIComponent(threadId)}/duplicate`, { title })
  return res.data
}

export async function deleteGugaWorkflow(threadId) {
  const res = await api.delete(`/guga-workflow/task/${encodeURIComponent(threadId)}`)
  return res.data
}

export async function exportGugaWorkflow(threadId) {
  const res = await api.post(`/guga-workflow/task/${encodeURIComponent(threadId)}/export`)
  return res.data
}

export async function getGugaTaskLibraryStatus() {
  const res = await api.get('/guga-workflow/task-library/status')
  return res.data
}

export async function backupGugaTaskLibrary() {
  const res = await api.post('/guga-workflow/task-library/backup')
  return res.data
}

export async function seedGugaDemoWorkflow(forceNew = true) {
  const res = await api.post('/guga-workflow/demo/seed', {
    force_new: forceNew
  })
  return res.data
}

export async function getLatestGugaDemoWorkflow() {
  const res = await api.get('/guga-workflow/demo/latest')
  return res.data
}

export async function getGugaProviderStatus() {
  const res = await api.get('/guga-workflow/providers/status')
  return res.data
}

export async function runGugaProviderSmokeTest(provider, confirmCost = false) {
  const res = await api.post('/guga-workflow/providers/smoke-test', {
    provider,
    confirm_cost: confirmCost
  })
  return res.data
}

export async function listGugaProviderSmokeTests(limit = 10) {
  const res = await api.get('/guga-workflow/providers/smoke-tests', {
    params: { limit }
  })
  return res.data
}

export async function getGugaWorkflowState(threadId) {
  const res = await api.get(`/guga-workflow/state/${threadId}`)
  return res.data
}

export async function resumeGugaWorkflow(threadId, action, data = {}) {
  const res = await api.post(`/guga-workflow/resume/${threadId}`, {
    action,
    data
  })
  return res.data
}

export async function getGugaArtifact(ref) {
  const res = await api.get('/guga-workflow/artifact', {
    params: { ref }
  })
  return res.data
}

export async function saveGugaArtifact(ref, rawText, expectedVersion = null, reason = '', versionLabel = '') {
  const res = await api.put('/guga-workflow/artifact', {
    ref,
    raw_text: rawText,
    expected_version: expectedVersion,
    reason,
    version_label: versionLabel
  })
  return res.data
}

export async function rebuildGugaPackage(threadId, reason = '', versionLabel = '发布前版本') {
  const res = await api.post(`/guga-workflow/rebuild-package/${threadId}`, {
    reason,
    version_label: versionLabel
  })
  return res.data
}

export async function getGugaArtifactHistory(ref) {
  const res = await api.get('/guga-workflow/artifact/history', {
    params: { ref }
  })
  return res.data
}

export async function getGugaArtifactHistoryVersion(ref, version) {
  const res = await api.get(`/guga-workflow/artifact/history/${version}`, {
    params: { ref }
  })
  return res.data
}

export async function getGugaArtifactDiff(ref, version) {
  const res = await api.get('/guga-workflow/artifact/diff', {
    params: { ref, version }
  })
  return res.data
}

export async function getGugaArtifactAudit(ref, limit = 100) {
  const res = await api.get('/guga-workflow/artifact/audit', {
    params: { ref, limit }
  })
  return res.data
}

export async function getGugaArtifactClaims(ref) {
  const res = await api.get('/guga-workflow/artifact/claims', {
    params: { ref }
  })
  return res.data
}

export async function saveGugaClaimReview(ref, claimId, reviewStatus, reviewNote = '', removedReason = '', expectedVersion = null, threadId = '') {
  const res = await api.put('/guga-workflow/artifact/claim-review', {
    ref,
    claim_id: claimId,
    review_status: reviewStatus,
    review_note: reviewNote,
    removed_reason: removedReason,
    expected_version: expectedVersion,
    thread_id: threadId
  })
  return res.data
}

export async function getGugaArtifactVersionDiff(ref, beforeVersion, afterVersion) {
  const res = await api.get('/guga-workflow/artifact/diff-versions', {
    params: {
      ref,
      before_version: beforeVersion,
      after_version: afterVersion
    }
  })
  return res.data
}

export async function labelGugaArtifactVersion(ref, version, label, note = '') {
  const res = await api.put('/guga-workflow/artifact/version-label', {
    ref,
    version,
    label,
    note
  })
  return res.data
}

export async function rollbackGugaArtifact(ref, version, reason = '', versionLabel = '回滚版本') {
  const res = await api.post('/guga-workflow/artifact/rollback', {
    ref,
    version,
    reason,
    version_label: versionLabel
  })
  return res.data
}

export async function streamStartWorkflow(topicDirection, callbacks, streamMode = 'updates') {
  try {
    // 先生成一个临时 thread_id 用于初始化回调
    callbacks.onInit?.({ thread_id: 'loading...' })
    callbacks.onStart?.({ stream_mode: streamMode })

    // 调用普通 API
    const res = await api.post('/workflow/start', {
      topic_direction: topicDirection
    })
    const data = res.data

    // 模拟流式事件回调
    callbacks.onInit?.({ thread_id: data.thread_id })

    // 节点结束事件
    callbacks.onNodeEnd?.({
      node: 'plan_topics',
      metrics: data.node_metrics?.[0] || null
    })

    // 更新事件
    callbacks.onUpdate?.('topic_selection', {
      generated_topics: data.generated_topics,
      node_metrics: data.node_metrics
    })

    // 完成事件
    callbacks.onDone?.({
      status: data.status,
      interrupt_info: data.interrupt_info,
      values: {
        generated_topics: data.generated_topics,
        node_metrics: data.node_metrics
      }
    })

  } catch (error) {
    callbacks.onError?.(error.response?.data?.detail || error.message)
  }
}

/**
 * 流式审核通过 - 使用非流式 API，包装成回调形式
 * @param {string} threadId - 线程ID
 * @param {Object} callbacks - 回调函数对象
 * @param {string} streamMode - 流模式（此场景下忽略，使用普通 API）
 */
export async function streamApproveArticle(threadId, callbacks, streamMode = 'updates') {
  try {
    callbacks.onResume?.({ thread_id: threadId, action: 'approve' })
    callbacks.onStart?.({ stream_mode: streamMode })

    // 调用普通 API
    const res = await api.post(`/workflow/resume/${threadId}`, {
      action: 'approve'
    })
    const data = res.data

    // 更新事件 - 视觉要点
    if (data.result?.visual_points) {
      callbacks.onUpdate?.('extract_visuals', {
        visual_points: data.result.visual_points,
        node_metrics: data.node_metrics
      })
    }

    // 更新事件 - 图片
    if (data.result?.image_urls) {
      callbacks.onUpdate?.('generate_images', {
        image_urls: data.result.image_urls,
        node_metrics: data.node_metrics
      })
    }

    // 完成事件
    callbacks.onDone?.({
      status: data.status,
      is_completed: data.is_completed,
      interrupt_info: data.interrupt_info,
      values: {
        article_content: data.result?.article_content || '',
        visual_points: data.result?.visual_points || [],
        image_urls: data.result?.image_urls || [],
        node_metrics: data.node_metrics
      }
    })

  } catch (error) {
    callbacks.onError?.(error.response?.data?.detail || error.message)
  }
}

/**
 * SSE 事件处理器 - 用于文章生成的流式输出
 * @param {Response} response - fetch 响应对象
 * @param {Object} callbacks - 回调函数对象
 * @param {Function} callbacks.onStart - 开始事件
 * @param {Function} callbacks.onLlmStart - LLM 开始生成
 * @param {Function} callbacks.onLlmToken - LLM token 事件 (content) - 文章逐字输出
 * @param {Function} callbacks.onLlmEnd - LLM 生成完成，包含 token 统计
 * @param {Function} callbacks.onDone - 完成事件 (finalState)
 * @param {Function} callbacks.onError - 错误事件 (message)
 */
async function handleSSEStream(response, callbacks) {
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const event = JSON.parse(line.slice(6))
          const { type, data } = event

          switch (type) {
            case 'start':
              callbacks.onStart?.(data)
              break
            case 'resume':
              callbacks.onResume?.(data)
              break
            case 'llm_start':
              callbacks.onLlmStart?.(data)
              break
            case 'llm_token':
              callbacks.onLlmToken?.(data.content)
              break
            case 'llm_end':
              callbacks.onLlmEnd?.(data)
              break
            case 'done':
              callbacks.onDone?.(data)
              break
            case 'error':
              callbacks.onError?.(data.message)
              break
          }
        } catch (e) {
          console.error('解析SSE数据失败:', e, line)
        }
      }
    }
  }
}

/**
 * 流式选择选题 - 选题后流式生成文章
 * @param {string} threadId - 线程ID
 * @param {string} selectedTopic - 选中的选题
 * @param {Object} callbacks - 回调函数对象
 */
export function streamSelectTopic(threadId, selectedTopic, callbacks) {
  const token = getToken()
  return fetch(`${API_BASE}/api/v1/workflow/stream/resume/${threadId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { 'Authorization': `Bearer ${token}` } : {})
    },
    body: JSON.stringify({
      action: 'select_topic',
      data: { selected_topic: selectedTopic }
    })
  }).then(response => handleSSEStream(response, callbacks))
}

/**
 * 流式驳回重写 - 驳回后流式重新生成文章
 * @param {string} threadId - 线程ID
 * @param {string} feedback - 修改意见
 * @param {Object} callbacks - 回调函数对象
 */
export function streamRejectArticle(threadId, feedback, callbacks) {
  const token = getToken()
  return fetch(`${API_BASE}/api/v1/workflow/stream/resume/${threadId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { 'Authorization': `Bearer ${token}` } : {})
    },
    body: JSON.stringify({
      action: 'reject',
      data: { feedback: feedback || '' }
    })
  }).then(response => handleSSEStream(response, callbacks))
}

// ============== 海报生成 API ==============

/**
 * 自定义生成海报
 * @param {Object} data - { prompt, style_tags?, aspect_ratio?, color_tone? }
 */
export async function generateCustomPoster(data) {
  const res = await api.post('/poster/generate/custom', data)
  return res.data
}

/**
 * 仅生成提示词（不生成图片），供 Nano Banana Pro 等外部工具使用
 * @param {Object} data - { prompt, style_tags?, aspect_ratio?, color_tone? }
 */
export async function generatePromptOnly(data) {
  const res = await api.post('/poster/generate-prompt', data)
  return res.data
}

/**
 * 模板生成海报（提交后台任务，避免长时间同步请求误判失败）
 * @param {Object} data - { template_id, params, style_tag?, color_option?, aspect_ratio? }
 */
export async function generateTemplatePoster(data) {
  const params = data.params || {}
  const title = Object.values(params)
    .map(value => String(value || '').trim())
    .find(Boolean) || '模板任务'

  const res = await api.post('/poster/batch/template', {
    template_id: data.template_id,
    items: [{ title, params }],
    style_tag: data.style_tag,
    color_option: data.color_option,
    aspect_ratio: data.aspect_ratio,
  })
  return { ...res.data, mode: 'batch', display_mode: 'single' }
}

/**
 * 获取海报模板列表
 */
export async function getPosterTemplates() {
  const res = await api.get('/poster/templates')
  return res.data
}

/**
 * 获取风格标签列表
 */
export async function getPosterStyles() {
  const res = await api.get('/poster/style-tags')
  return res.data
}

/**
 * 获取支持的尺寸比例
 */
export async function getPosterAspectRatios() {
  const res = await api.get('/poster/aspect-ratios')
  return res.data
}

/**
 * 以图改图
 * @param {Object} data - { image_base64, edit_prompt, aspect_ratio? }
 */
export async function generateEditPoster(data) {
  const res = await api.post('/poster/generate/edit', data)
  return res.data
}

/**
 * 风格迁移
 * @param {Object} data - { image_base64, style_tags, strength?, aspect_ratio? }
 */
export async function generateStyleTransfer(data) {
  const res = await api.post('/poster/generate/style-transfer', data)
  return res.data
}

// ============== 批量生成 API ==============

/**
 * 批量生成海报 (支持系列风格一致性)
 * @param {Object} data - { mode, aspect_ratio, color_tone, style_tags?, template_index?, series_mode, items }
 */
export async function generateBatchPoster(data) {
  const res = await api.post('/poster/batch/generate', data)
  return res.data
}

/**
 * 创建模板批量生成任务（后端串行队列）
 * @param {Object} data - { template_id, items, style_tag?, color_option?, aspect_ratio? }
 */
export async function createTemplateBatchTask(data) {
  const res = await api.post('/poster/batch/template', data)
  return res.data
}

/**
 * 向模板批量生成任务追加条目
 * @param {string} taskId - 任务 ID
 * @param {Object} data - { template_id, items, style_tag?, color_option?, aspect_ratio? }
 */
export async function appendTemplateBatchItems(taskId, data) {
  const res = await api.post(`/poster/batch/${taskId}/template-items`, data)
  return res.data
}

/**
 * 查询批量任务进度
 * @param {string} taskId - 任务 ID
 */
export async function getBatchStatus(taskId) {
  const res = await api.get(`/poster/batch/${taskId}/status`)
  return res.data
}

/**
 * 重试批量任务中的失败项
 * @param {string} taskId - 任务 ID
 */
export async function retryBatchTask(taskId) {
  const res = await api.post(`/poster/batch/${taskId}/retry`)
  return res.data
}

/**
 * 获取批量下载链接
 * @param {string} taskId - 任务 ID
 */
export function getBatchDownloadUrl(taskId) {
  return `${API_BASE}/api/v1/poster/batch/${taskId}/download`
}

// ============== 局部重绘 & 尺寸适配 (Phase 4) ==============

/**
 * 局部重绘 (Inpaint)
 * @param {Object} data - { image_base64, mask_base64, inpaint_prompt, aspect_ratio? }
 */
export async function generateInpaintPoster(data) {
  const res = await api.post('/poster/inpaint', data)
  return res.data
}

/**
 * 智能擦除 (Erase)
 * @param {Object} data - { image_base64, mask_base64 }
 */
export async function generateErasePoster(data) {
  const res = await api.post('/poster/erase', data)
  return res.data
}

/**
 * 尺寸适配/扩图 (Adapt)
 * @param {Object} data - { image_base64, source_ratio, target_ratio, strategy }
 */
export async function generateAdaptPoster(data) {
  const res = await api.post('/poster/adapt', data)
  return res.data
}

/**
 * 全平台导出 (Export All)
 * @param {Object} data - { image_base64, source_ratio }
 */
export async function generateExportAll(data) {
  const res = await api.post('/poster/export-all', data)
  return res.data
}

/**
 * 将生成的喜报同步到销售系统并关联学员
 * @param {Object} data - { image_url, query?, student_id?, title? }
 */
export async function syncPosterToSalesSystem(data) {
  const res = await api.post('/poster/sales-sync', data)
  return res.data
}

// ============== 作品库 / 素材中心 API ==============

/**
 * 分页获取作品列表
 * @param {Object} params - { mode?, is_favorite?, is_template?, tags?, keyword?, date_from?, date_to?, sort_by?, order?, page?, page_size? }
 */
export async function getGalleryList(params = {}) {
  const res = await api.get('/gallery/list', { params })
  return res.data
}

/**
 * 获取作品详情
 * @param {string} id - 作品 UUID
 */
export async function getGalleryDetail(id) {
  const res = await api.get(`/gallery/${id}`)
  return res.data
}

/**
 * 更新作品信息（标题、标签）
 * @param {string} id - 作品 UUID
 * @param {Object} data - { title?, tags? }
 */
export async function updateGalleryWork(id, data) {
  const res = await api.put(`/gallery/${id}`, data)
  return res.data
}

/**
 * 重命名作品
 * @param {string} id - 作品 UUID
 * @param {string} newTitle - 新标题（1-200 字符）
 */
export async function renameGalleryWork(id, newTitle) {
  const res = await api.patch(`/gallery/${id}/rename`, { new_title: newTitle })
  return res.data
}

/**
 * 删除作品
 * @param {string} id - 作品 UUID
 */
export async function deleteGalleryWork(id) {
  const res = await api.delete(`/gallery/${id}`)
  return res.data
}

/**
 * 切换收藏状态
 * @param {string} id - 作品 UUID
 */
export async function toggleFavorite(id) {
  const res = await api.post(`/gallery/${id}/favorite`)
  return res.data
}

/**
 * 存为个人模板
 * @param {string} id - 作品 UUID
 */
export async function saveAsTemplate(id) {
  const res = await api.post(`/gallery/${id}/save-as-template`)
  return res.data
}

/**
 * 搜索作品
 * @param {Object} params - { keyword, page?, page_size? }
 */
export async function searchGallery(params) {
  const res = await api.get('/gallery/search', { params })
  return res.data
}

/**
 * 获取筛选项（所有标签和模式枚举）
 */
export async function getGalleryFilters() {
  const res = await api.get('/gallery/filters')
  return res.data
}

/**
 * 批量删除作品
 * @param {string[]} ids - 作品 UUID 数组
 */
export async function batchDeleteWorks(ids) {
  const res = await api.post('/gallery/batch-delete', { ids })
  return res.data
}

/**
 * 批量打标签
 * @param {string[]} ids - 作品 UUID 数组
 * @param {string[]} tags - 标签列表
 */
export async function batchTagWorks(ids, tags) {
  const res = await api.post('/gallery/batch-tag', { ids, tags })
  return res.data
}

// ============== 品牌包 API (Brand Kit) ==============

export async function getBrandKit() {
  const res = await api.get('/brand/me')
  return res.data
}

export async function saveBrandKit(data) {
  const res = await api.put('/brand/me', data)
  return res.data
}

export async function resetBrandKit() {
  const res = await api.delete('/brand/me')
  return res.data
}

export async function uploadBrandLogo(logoBase64, contentType = 'image/png') {
  const res = await api.post('/brand/me/logo', {
    logo_base64: logoBase64,
    content_type: contentType,
  })
  return res.data
}

// ============== 模板中心 API (Template Center) ==============

export async function getTemplatesList(params = {}) {
  const res = await api.get('/templates/list', { params })
  return res.data
}

export async function saveTemplate(data) {
  const url = data.id ? `/templates/${data.id}` : '/templates/create'
  const method = data.id ? 'put' : 'post'
  const res = await api[method](url, data)
  return res.data
}

export async function deleteTemplate(id) {
  const res = await api.delete(`/templates/${id}`)
  return res.data
}

export async function duplicateTemplate(id) {
  const res = await api.post(`/templates/${id}/duplicate`)
  return res.data
}

export async function publishTemplate(id) {
  const res = await api.post(`/templates/${id}/publish`)
  return res.data
}

// ============== 个人中心 API (Profile) ==============
// 注意：以下为包含部分 Mock 的桩代码以支持前端独立开发

export async function getProfile() {
  const res = await api.get('/auth/me')
  // 补全由于 User 模型不够全缺失的 mock 数据
  return {
    ...res.data,
    avatar_url: '',
    nickname: res.data.username,
    bio: '这里是用来存放非常酷的个人简介的地方。',
    created_at: '2025-01-01T12:00:00Z'
  }
}

export async function updateProfile(data) {
  // Mock Update
  await new Promise(r => setTimeout(r, 500))
  return { id: 'mock-id', username: data.nickname, ...data }
}

export async function uploadAvatar(fileData) {
  // Mock Upload
  await new Promise(r => setTimeout(r, 800))
  // 返回一个随机构图当作头像
  return { avatar_url: `https://api.dicebear.com/7.x/initials/svg?seed=${Math.random()}` }
}

export async function changePassword(data) {
  // Mock Password Change
  await new Promise(r => setTimeout(r, 600))
  if (data.old_password === 'mock_wrong') throw new Error("旧密码错误")
  return { success: true }
}

export async function getProfileStats() {
  // Mock 统计聚合
  await new Promise(r => setTimeout(r, 700))
  return {
    total_works: 128,
    total_favorites: 15,
    total_templates: 4,
    storage_used_bytes: 52 * 1024 * 1024,
    mode_distribution: {
      custom: 45,
      template: 35,
      edit: 20,
      batch: 28
    },
    recent_trend: [
      { date: '2026-03-03', count: 5 },
      { date: '2026-03-04', count: 12 },
      { date: '2026-03-05', count: 8 },
      { date: '2026-03-06', count: 24 },
      { date: '2026-03-07', count: 18 },
      { date: '2026-03-08', count: 32 },
      { date: '2026-03-09', count: 15 }
    ]
  }
}

export async function getPreferences() {
  const res = await api.get('/profile/preferences')
  return res.data
}

export async function updatePreferences(data) {
  const res = await api.put('/profile/preferences', data)
  return res.data
}

// ============== 公共图片模型 API ==============

export async function getImageModels(includeInactive = false) {
  const res = await api.get('/image-models/list', {
    params: { include_inactive: includeInactive },
  })
  return res.data
}

export async function createImageModel(data) {
  const res = await api.post('/image-models/create', data)
  return res.data
}

export async function updateImageModel(id, data) {
  const res = await api.put(`/image-models/${id}`, data)
  return res.data
}

export async function deleteImageModel(id) {
  const res = await api.delete(`/image-models/${id}`)
  return res.data
}

export async function setDefaultImageModel(id) {
  const res = await api.post(`/image-models/${id}/set-default`)
  return res.data
}

// ============== 多平台适配 API (Platform Adapter) ==============

/**
 * 获取所有支持的平台规则
 */
export async function getPlatformRules() {
  const res = await api.get('/platform/rules')
  return res.data
}

/**
 * 单平台改写
 * @param {Object} data - { platform_id, source_article, source_title?, source_thread_id?, include_tags? }
 */
export async function adaptSinglePlatform(data) {
  // LLM 改写长文可能较慢，单平台 5 分钟超时
  const res = await api.post('/platform/adapt', data, { timeout: 300000 })
  return res.data
}

/**
 * 一键全平台并发改写
 * @param {Object} data - { source_article, source_title?, source_thread_id?, platform_ids? }
 */
export async function adaptAllPlatforms(data) {
  // 全平台并发改写，5 个平台同时生成，给 8 分钟超时
  const res = await api.post('/platform/adapt-all', data, { timeout: 480000 })
  return res.data
}

/**
 * 获取某工作流的所有改写版本
 * @param {string} threadId - 工作流 ID
 * @param {string} platform - (可选) 平台过滤
 */
export async function getPlatformVariantsByThread(threadId, platform) {
  const params = platform ? { platform } : {}
  const res = await api.get(`/platform/variants/${threadId}`, { params })
  return res.data
}

/**
 * 获取改写版本详情
 * @param {string} variantId - 改写版本 ID
 */
export async function getPlatformVariant(variantId) {
  const res = await api.get(`/platform/variant/${variantId}`)
  return res.data
}

/**
 * 更新改写版本（用户手动编辑）
 * @param {string} variantId - 改写版本 ID
 * @param {Object} data - { adapted_content?, suggested_title?, suggested_tags? }
 */
export async function updatePlatformVariant(variantId, data) {
  const res = await api.put(`/platform/variant/${variantId}`, data)
  return res.data
}

/**
 * 删除改写版本
 * @param {string} variantId - 改写版本 ID
 */
export async function deletePlatformVariant(variantId) {
  const res = await api.delete(`/platform/variant/${variantId}`)
  return res.data
}

// ============== 内容日历 API ==============

// 获取按月查询的日历内容条目
export async function getCalendarEvents(year, month, status = null) {
  const params = { year, month }
  if (status) params.status = status
  const response = await api.get('/calendar/events', { params })
  return response.data
}

// 创建日历条目
export async function createCalendarEvent(data) {
  const response = await api.post('/calendar/events', data)
  return response.data
}

// 更新日历条目
export async function updateCalendarEvent(eventId, data) {
  const response = await api.put(`/calendar/events/${eventId}`, data)
  return response.data
}

// 删除日历条目
export async function deleteCalendarEvent(eventId) {
  const response = await api.delete(`/calendar/events/${eventId}`)
  return response.data
}

// AI 生成月度排期计划
export async function generateCalendarPlan(data) {
  const response = await api.post('/calendar/generate-plan', data)
  return response.data
}

// 获取排期计划列表
export async function getCalendarPlans() {
  const response = await api.get('/calendar/plans')
  return response.data
}

// 获取指定月份的节日热点
export async function getMonthHotspots(month) {
  const response = await api.get('/calendar/hotspots', { params: { month } })
  return response.data
}

// 获取近期即将到来的热点
export async function getUpcomingHotspots(month, day, days = 14) {
  const response = await api.get('/calendar/hotspots/upcoming', { params: { month, day, days } })
  return response.data
}

// 将日历条目推送到工作流创作
export async function createContentFromEvent(eventId) {
  const response = await api.post(`/calendar/events/${eventId}/create-content`)
  return response.data
}

// ============== 提示词库 API (Prompt Library) ==============

/**
 * 获取提示词列表
 * @param {Object} params - { scope?: 'mine'|'public'|'all', category?, keyword? }
 */
export async function getPromptList(params = {}) {
  const res = await api.get('/prompts/list', { params })
  return res.data
}

/**
 * 创建/收藏提示词
 * @param {Object} data - { title, content, category?, tags?, source_mode? }
 */
export async function createPrompt(data) {
  const res = await api.post('/prompts/create', data)
  return res.data
}

/**
 * 编辑提示词
 * @param {string} id - 提示词 UUID
 * @param {Object} data - { title?, content?, category?, tags?, source_mode? }
 */
export async function updatePrompt(id, data) {
  const res = await api.put(`/prompts/${id}`, data)
  return res.data
}

/**
 * 删除提示词
 * @param {string} id - 提示词 UUID
 */
export async function deletePrompt(id) {
  const res = await api.delete(`/prompts/${id}`)
  return res.data
}

/**
 * 记录引用次数 +1
 * @param {string} id - 提示词 UUID
 */
export async function usePrompt(id) {
  const res = await api.post(`/prompts/${id}/use`)
  return res.data
}

/**
 * 发布为公共提示词
 * @param {string} id - 提示词 UUID
 */
export async function publishPrompt(id) {
  const res = await api.post(`/prompts/${id}/publish`)
  return res.data
}

/**
 * Fork 公共提示词到个人库
 * @param {string} id - 提示词 UUID
 */
export async function forkPrompt(id) {
  const res = await api.post(`/prompts/${id}/fork`)
  return res.data
}


// ============== 私有知识库 ==============

/**
 * 构造 workspace_id 查询参数（仅在传入时附加）
 * @param {string} [workspaceId]
 * @returns {Object}
 */
function _wsParams(workspaceId) {
  return workspaceId ? { workspace_id: workspaceId } : {}
}

/**
 * 列出知识库文档
 * @param {string} [workspaceId] - 工作空间 ID，不传则使用默认知识库
 */
export async function listKnowledgeDocuments(workspaceId) {
  const res = await api.get('/guga-knowledge/documents', { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 导入知识库文档
 * @param {Object} data - { title, content, source_type?, tags? }
 * @param {string} [workspaceId] - 工作空间 ID，不传则使用默认知识库
 */
export async function createKnowledgeDocument(data, workspaceId) {
  const res = await api.post('/guga-knowledge/documents', data, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 关键词搜索知识库切片
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function searchKnowledge(q, limit = 50, workspaceId) {
  const res = await api.get('/guga-knowledge/search', { params: { q, limit, ..._wsParams(workspaceId) } })
  return res.data
}

/**
 * RAG 检索知识库（结构化打分结果）
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function retrieveKnowledge(q, limit = 20, workspaceId) {
  const res = await api.get('/guga-knowledge/retrieve', { params: { q, limit, ..._wsParams(workspaceId) } })
  return res.data
}

/**
 * 任务包 10：生成前推荐引用资料（复用 retrieve 打分，返回候选命中供用户勾选）
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function recommendKnowledge(q, limit = 10, workspaceId) {
  const res = await api.get('/guga-knowledge/recommend', { params: { q, limit, ..._wsParams(workspaceId) } })
  return res.data
}

/**
 * 任务包 14：获取五层知识系统架构说明
 */
export async function fetchKnowledgeLayers() {
  const res = await api.get('/guga-knowledge/layers')
  return res.data
}

/**
 * 任务包 15：结构化知识层 — 实体 / 关系 API
 */

/**
 * 列出实体，可按类型过滤
 * @param {string} [workspaceId] - 工作空间 ID
 * @param {string} [entityType] - 按实体类型过滤
 */
export async function fetchEntities(workspaceId, entityType) {
  const params = { ..._wsParams(workspaceId) }
  if (entityType) params.entity_type = entityType
  const res = await api.get('/guga-knowledge/entities', { params })
  return res.data
}

/**
 * 创建实体
 * @param {Object} data - { name, type, attributes?, source_document_ids? }
 * @param {string} [workspaceId]
 */
export async function createEntity(data, workspaceId) {
  const res = await api.post('/guga-knowledge/entities', data, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 更新实体
 * @param {string} entityId
 * @param {Object} payload - { name?, type?, attributes?, source_document_ids? }
 * @param {string} [workspaceId]
 */
export async function updateEntity(entityId, payload, workspaceId) {
  const res = await api.put(`/guga-knowledge/entities/${encodeURIComponent(entityId)}`, payload, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 删除实体（级联删除关联关系）
 * @param {string} entityId
 * @param {string} [workspaceId]
 */
export async function deleteEntity(entityId, workspaceId) {
  const res = await api.delete(`/guga-knowledge/entities/${encodeURIComponent(entityId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 列出关系，可按关系类型或涉及实体过滤
 * @param {string} [workspaceId]
 * @param {Object} [filters] - { relation_type?, entity_id? }
 */
export async function fetchRelationships(workspaceId, filters) {
  const params = { ..._wsParams(workspaceId) }
  if (filters) {
    if (filters.relation_type) params.relation_type = filters.relation_type
    if (filters.entity_id) params.entity_id = filters.entity_id
  }
  const res = await api.get('/guga-knowledge/relationships', { params })
  return res.data
}

/**
 * 创建关系
 * @param {Object} data - { source_entity_id, target_entity_id, relation_type, attributes? }
 * @param {string} [workspaceId]
 */
export async function createRelationship(data, workspaceId) {
  const res = await api.post('/guga-knowledge/relationships', data, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 删除关系
 * @param {string} relationshipId
 * @param {string} [workspaceId]
 */
export async function deleteRelationship(relationshipId, workspaceId) {
  const res = await api.delete(`/guga-knowledge/relationships/${encodeURIComponent(relationshipId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 查看文档详情（含原文与切片）
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function getKnowledgeDocumentDetail(documentId, workspaceId) {
  const res = await api.get(`/guga-knowledge/documents/${encodeURIComponent(documentId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 删除知识库文档
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function deleteKnowledgeDocument(documentId, workspaceId) {
  const res = await api.delete(`/guga-knowledge/documents/${encodeURIComponent(documentId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 更新文档元信息（title / category / tags），不改正文
 * @param {string} documentId
 * @param {Object} payload - { title?, category?, tags? }
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function updateKnowledgeDocument(documentId, payload, workspaceId) {
  const res = await api.patch(`/guga-knowledge/documents/${encodeURIComponent(documentId)}`, payload, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 重新自动分类 / 打标签
 * @param {string} [workspaceId] - 工作空间 ID
 */
export async function reclassifyKnowledgeDocument(documentId, workspaceId) {
  const res = await api.post(`/guga-knowledge/documents/${encodeURIComponent(documentId)}/reclassify`, null, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 任务包 11：上传文件导入知识库（支持 txt/md/docx/pdf）
 * @param {File} file - 浏览器 File 对象
 * @param {Object} options - { title?, category?, tags?, workspaceId? }
 * @returns {Promise<Object>} 上传响应
 */
export async function uploadKnowledgeFile(file, options = {}) {
  const formData = new FormData()
  formData.append('file', file)
  const params = {}
  if (options.title) params.title = options.title
  if (options.category) params.category = options.category
  if (options.tags) params.tags = options.tags
  if (options.workspaceId) params.workspace_id = options.workspaceId
  const res = await api.post('/guga-knowledge/documents/upload', formData, {
    params,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
  return res.data
}

/**
 * 导出指定 workspace 的全部知识库（文档 + chunks），用于迁移/备份
 * @param {string} workspaceId - 工作空间 ID（必填）
 * @returns {Promise<Object>} 导出数据
 */
export async function uploadKnowledgeMedia(file, options = {}) {
  const formData = new FormData()
  formData.append('file', file)
  const params = {}
  if (options.title) params.title = options.title
  if (options.category) params.category = options.category
  if (options.tags) params.tags = options.tags
  params.workspace_id = options.workspaceId || 'default'
  const res = await api.post('/guga-knowledge/upload-media', formData, {
    params,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
  return res.data
}

export async function exportKnowledgeWorkspace(workspaceId) {
  const res = await api.get('/guga-knowledge/export', { params: { workspace_id: workspaceId } })
  return res.data
}

/**
 * 任务包 16：员工使用记录层 — 使用记录 API
 */

/**
 * 列出使用记录，可按员工/动作/文档过滤
 * @param {string} [workspaceId]
 * @param {Object} [filters] - { employee_id?, action?, document_id?, limit? }
 */
export async function fetchUsageRecords(workspaceId, filters) {
  const params = { ..._wsParams(workspaceId) }
  if (filters) {
    if (filters.employee_id) params.employee_id = filters.employee_id
    if (filters.action) params.action = filters.action
    if (filters.document_id) params.document_id = filters.document_id
    if (filters.limit) params.limit = filters.limit
  }
  const res = await api.get('/guga-knowledge/usage-records', { params })
  return res.data
}

/**
 * 创建使用记录
 * @param {Object} data - { employee_id, employee_name, action, document_id?, knowledge_chunk?, generated_content?, feedback?, quality_score? }
 * @param {string} [workspaceId]
 */
export async function createUsageRecord(data, workspaceId) {
  const res = await api.post('/guga-knowledge/usage-records', data, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 获取使用记录统计摘要
 * @param {string} [workspaceId]
 */
export async function fetchUsageStats(workspaceId) {
  const res = await api.get('/guga-knowledge/usage-records/stats', { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 查询单条使用记录
 * @param {string} recordId
 * @param {string} [workspaceId]
 */
export async function getUsageRecord(recordId, workspaceId) {
  const res = await api.get(`/guga-knowledge/usage-records/${encodeURIComponent(recordId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 更新使用记录（补充反馈和评分）
 * @param {string} recordId
 * @param {Object} payload - { feedback?, quality_score?, generated_content? }
 * @param {string} [workspaceId]
 */
export async function updateUsageRecord(recordId, payload, workspaceId) {
  const res = await api.put(`/guga-knowledge/usage-records/${encodeURIComponent(recordId)}`, payload, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 删除使用记录
 * @param {string} recordId
 * @param {string} [workspaceId]
 */
export async function deleteUsageRecord(recordId, workspaceId) {
  const res = await api.delete(`/guga-knowledge/usage-records/${encodeURIComponent(recordId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 任务包 17：Agent 优化层 — 优化建议 API
 */

/**
 * 自动生成 Agent 优化建议（分析使用记录）
 * @param {string} [workspaceId]
 * @returns {Promise<Object>} { generated: Array, count: number }
 */
export async function generateOptimizationSuggestions(workspaceId) {
  const res = await api.post('/agent-optimizations/generate', {}, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 列出优化建议，可按状态/类型/员工/优先级过滤
 * @param {string} [workspaceId]
 * @param {Object} [filters] - { status?, type?, target_employee?, priority?, limit? }
 */
export async function fetchOptimizationSuggestions(workspaceId, filters) {
  const params = { ..._wsParams(workspaceId) }
  if (filters) {
    if (filters.status) params.status = filters.status
    if (filters.type) params.type = filters.type
    if (filters.target_employee) params.target_employee = filters.target_employee
    if (filters.priority) params.priority = filters.priority
    if (filters.limit) params.limit = filters.limit
  }
  const res = await api.get('/agent-optimizations', { params })
  return res.data
}

/**
 * 获取优化建议统计摘要
 * @param {string} [workspaceId]
 */
export async function fetchOptimizationStats(workspaceId) {
  const res = await api.get('/agent-optimizations/stats', { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 查询单条优化建议
 * @param {string} suggestionId
 * @param {string} [workspaceId]
 */
export async function getOptimizationSuggestion(suggestionId, workspaceId) {
  const res = await api.get(`/agent-optimizations/${encodeURIComponent(suggestionId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 管理员审核建议（approved / rejected）
 * @param {string} suggestionId
 * @param {Object} payload - { decision, admin_note? }
 * @param {string} [workspaceId]
 */
export async function reviewOptimizationSuggestion(suggestionId, payload, workspaceId) {
  const res = await api.post(`/agent-optimizations/${encodeURIComponent(suggestionId)}/review`, payload, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 应用已批准的建议
 * @param {string} suggestionId
 * @param {Object} [appliedConfig] - 应用时保存的配置快照
 * @param {string} [workspaceId]
 */
export async function applyOptimizationSuggestion(suggestionId, appliedConfig, workspaceId) {
  const res = await api.post(
    `/agent-optimizations/${encodeURIComponent(suggestionId)}/apply`,
    { applied_config: appliedConfig || null },
    { params: _wsParams(workspaceId) }
  )
  return res.data
}

/**
 * 删除优化建议（仅允许删除 pending 或 rejected 状态）
 * @param {string} suggestionId
 * @param {string} [workspaceId]
 */
export async function deleteOptimizationSuggestion(suggestionId, workspaceId) {
  const res = await api.delete(`/agent-optimizations/${encodeURIComponent(suggestionId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 已应用变更日志
 * @param {string} [workspaceId]
 * @param {number} [limit]
 */
export async function fetchAppliedChanges(workspaceId, limit) {
  const params = { ..._wsParams(workspaceId) }
  if (limit) params.limit = limit
  const res = await api.get('/agent-optimizations/applied-changes', { params })
  return res.data
}

/**
 * 回滚已应用的建议（停用对应 override）
 * @param {string} suggestionId
 * @param {string} [reason]
 * @param {string} [workspaceId]
 */
export async function revertOptimizationSuggestion(suggestionId, reason, workspaceId) {
  const res = await api.post(
    `/agent-optimizations/${encodeURIComponent(suggestionId)}/revert`,
    { reason: reason || null },
    { params: _wsParams(workspaceId) }
  )
  return res.data
}

/**
 * 获取当前生效的 override 列表（可按员工过滤）
 * @param {string} [workspaceId]
 * @param {string} [targetEmployee]
 */
export async function fetchActiveOverrides(workspaceId, targetEmployee) {
  const params = { ..._wsParams(workspaceId) }
  if (targetEmployee) params.target_employee = targetEmployee
  const res = await api.get('/agent-optimizations/active-overrides', { params })
  return res.data
}


/**
 * 获取客户可配置 Agent 设置
 * @param {string} agentId
 * @param {string} [workspaceId]
 */
export async function getAgentConfig(agentId = 'content_writer', workspaceId) {
  const res = await api.get(`/guga-agent-config/${encodeURIComponent(agentId)}`, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 保存客户可配置 Agent 设置
 * @param {string} agentId
 * @param {Object} payload
 * @param {string} [workspaceId]
 */
export async function saveAgentConfig(agentId = 'content_writer', payload, workspaceId) {
  const res = await api.put(`/guga-agent-config/${encodeURIComponent(agentId)}`, payload, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 恢复客户可配置 Agent 默认设置
 * @param {string} agentId
 * @param {string} [workspaceId]
 */
export async function resetAgentConfig(agentId = 'content_writer', workspaceId) {
  const res = await api.post(`/guga-agent-config/${encodeURIComponent(agentId)}/reset`, {}, { params: _wsParams(workspaceId) })
  return res.data
}

/**
 * 列出内置 Agent 角色方案
 */
export async function listAgentConfigPresets() {
  const res = await api.get('/guga-agent-config/presets')
  return res.data?.presets || res.data || []
}

/**
 * 应用内置 Agent 角色方案
 * @param {string} agentId
 * @param {string} presetId
 * @param {string} [workspaceId]
 */
export async function applyAgentConfigPreset(agentId = 'content_writer', presetId, workspaceId) {
  const res = await api.post(
    `/guga-agent-config/${encodeURIComponent(agentId)}/apply-preset/${encodeURIComponent(presetId)}`,
    {},
    { params: _wsParams(workspaceId) }
  )
  return res.data
}
