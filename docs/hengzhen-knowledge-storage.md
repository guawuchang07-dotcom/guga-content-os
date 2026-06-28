# 私有知识库存储与 Workspace 隔离设计

## 1. 背景与目标

"恒臻"项目的私有知识库（Private Knowledge Base）用于存储客户上传的领域资料，供 RAG 检索在内容生成时引用。早期版本只有单一全局知识库，所有文档混在同一目录下。为支持多客户/多项目隔离，现引入 **workspace_id** 维度，实现：

- 不同 workspace 的文档、切片互不可见
- 默认 workspace（空字符串）与命名 workspace 物理隔离
- 生成流程（guga_workflow）按 workspace 检索引用资料
- 支持整库导出，用于迁移/备份

## 2. 存储目录结构

知识库根目录位于 `settings.guga_artifact_root` 的同级 `guga_knowledge/`：

```
{artifact_root_parent}/guga_knowledge/
├── documents/              ← 默认 workspace 文档元数据
├── chunks/                 ← 默认 workspace 切片
├── text/                   ← 默认 workspace 原文
└── workspaces/
    ├── ws-a/
    │   ├── documents/
    │   ├── chunks/
    │   └── text/
    ├── ws-b/
    │   ├── documents/
    │   ├── chunks/
    │   └── text/
    └── ...
```

- **默认 workspace**（`workspace_id == ""`）：直接使用 `guga_knowledge/` 根目录，兼容旧数据。
- **命名 workspace**：使用 `guga_knowledge/workspaces/{workspace_id}/` 子目录，完全独立。

## 3. 核心类：`KnowledgeBase`

文件：`app/guga/knowledge_base.py`

### 3.1 构造

```python
class KnowledgeBase:
    def __init__(self, base_dir: Path, workspace_id: str = ""):
        self.workspace_id = workspace_id
        # 命名 workspace 时追加 workspaces/{id} 子路径
        if workspace_id:
            self.base_dir = base_dir.resolve() / "workspaces" / workspace_id
        else:
            self.base_dir = base_dir.resolve()
        self.documents_dir = self.base_dir / "documents"
        self.chunks_dir = self.base_dir / "chunks"
        self.text_dir = self.base_dir / "text"
```

### 3.2 工厂函数

```python
def knowledge_base_for(workspace_id: str | None) -> KnowledgeBase:
    """返回指定 workspace 的知识库实例；workspace_id 为空时返回默认单例。"""
```

所有 API 层和工作流层均通过 `knowledge_base_for(workspace_id)` 获取实例，避免手动构造路径。

### 3.3 关键方法

| 方法 | 说明 | workspace 隔离 |
|------|------|---------------|
| `create_document(*, title, content, ...)` | 创建文档并自动切片 | 写入当前 workspace |
| `list_documents()` | 列出文档元数据 | 仅当前 workspace |
| `get_document(document_id)` | 查看文档详情 | 仅当前 workspace |
| `search(keyword)` | 关键词搜索切片 | 仅当前 workspace |
| `retrieve(query, limit)` | RAG 打分检索 | 仅当前 workspace |
| `delete_document(document_id)` | 删除文档 | 仅当前 workspace |
| `update_document(document_id, payload)` | 更新元信息 | 仅当前 workspace |
| `reclassify_document(document_id)` | 重新自动分类 | 仅当前 workspace |
| `export_workspace()` | 导出全部文档+切片 | 仅当前 workspace |

## 4. API 层

文件：`app/routers/guga_knowledge.py`

所有路由接受可选的 `workspace_id` 查询参数：

| 路由 | 方法 | workspace_id 参数 |
|------|------|------------------|
| `/guga-knowledge/documents` | GET / POST | `?workspace_id=xxx` |
| `/guga-knowledge/documents/upload` | POST | `?workspace_id=xxx` |
| `/guga-knowledge/documents/{id}` | GET / DELETE / PATCH | `?workspace_id=xxx` |
| `/guga-knowledge/documents/{id}/reclassify` | POST | `?workspace_id=xxx` |
| `/guga-knowledge/search` | GET | `?workspace_id=xxx` |
| `/guga-knowledge/retrieve` | GET | `?workspace_id=xxx` |
| `/guga-knowledge/recommend` | GET | `?workspace_id=xxx` |
| `/guga-knowledge/export` | GET | `?workspace_id=xxx`（必填） |

- `workspace_id` 省略或为空时使用默认知识库。
- `export` 端点要求必传 `workspace_id`，返回该 workspace 的全部文档与切片 JSON。

## 5. 检索层

文件：`app/guga/knowledge_retrieval.py`

`build_research_bundle(query, workspace_id=None)` 在构建研究资料包时：
1. 通过 `knowledge_base_for(workspace_id)` 获取实例
2. 调用 `retrieve()` 只在当前 workspace 内打分
3. 返回的命中结果附带 `workspace_id` 标记

## 6. 工作流层

文件：`app/guga/guga_workflow.py`

`start_real_article` 和 `start_real_content_package` 两个端点：
- 请求体新增 `workspace_id` 字段
- 调用 `build_research_bundle(topic_direction, workspace_id=workspace_id)` 传透
- 生成结果中引用的知识命中均来自指定 workspace

## 7. 前端

文件：`frontend/src/api.js` + `frontend/src/ContentOpsStudio.vue`

- `api.js`：所有知识库函数新增 `workspaceId` 参数，通过 `_wsParams()` 辅助函数拼到查询串
- `ContentOpsStudio.vue`：新增 `knowledgeWorkspaceId` 响应式状态，所有调用透传
- `startRealGugaArticle` / `startRealGugaContentPackage` 的 options 新增 `workspaceId`

## 8. 测试

文件：`tests/test_guga_knowledge_workspace.py`

覆盖场景：
- 存储路径隔离（命名 vs 默认）
- 文档互不可见（list / get / delete / search）
- export_workspace 只含当前 workspace 数据
- `knowledge_base_for` 工厂函数行为

运行：

```bash
pytest tests/test_guga_knowledge_workspace.py -v
```

## 9. 迁移指南

旧数据位于 `guga_knowledge/documents/` 等根目录，属于默认 workspace，无需迁移。新建命名 workspace 时数据自动写入 `workspaces/{id}/` 子目录，不影响旧数据。
