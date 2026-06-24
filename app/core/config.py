"""
应用配置模块
使用 pydantic-settings 管理环境变量
"""
from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置类"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )
    
    # 应用配置
    app_name: str = "AI内容运营助手"
    debug: bool = True
    
    # 数据库配置 (SQLAlchemy AsyncIO)
    database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/aicontent"
    
    # PostgreSQL 连接配置 (psycopg3 / LangGraph Checkpointer)
    postgres_uri: str = "postgresql://postgres:password@localhost:5432/aicontent"

    # Local development fallback. Production should set DEBUG=false so database
    # and checkpointer startup failures stay fatal.
    allow_debug_start_without_database: bool = True
    langgraph_checkpointer_mode: Literal["auto", "postgres", "memory"] = "auto"
    guga_debug_auth_enabled: bool = True
    
    # ============== 日志配置 ==============
    # 日志级别: DEBUG, INFO, WARNING, ERROR
    log_level: str = "INFO"
    
    # 日志输出目标: file, loki, aliyun, volcengine
    # 目前支持 file，后续可扩展云服务
    log_target: Literal["file", "loki", "aliyun", "volcengine"] = "file"
    
    # 日志文件目录
    log_dir: str = "logs"
    
    # 是否输出 JSON 格式（文件始终是 JSON，此选项影响控制台）
    log_json: bool = False
    
    # 是否在控制台输出日志（开发时建议开启）
    log_console: bool = True
    
    # 是否启用 PII 脱敏（邮箱、信用卡、API Key、手机号）
    log_pii_anonymize: bool = True

    # ============== 销售系统对接配置 ==============
    # AiWxChat / 销售系统后端地址，例如 http://127.0.0.1:8010
    sales_api_base_url: str = ""
    # 如销售系统部署层需要 Bearer Token，可在这里配置；本地 AiWxChat 当前素材/学员接口不强制认证
    sales_api_token: str = ""
    sales_api_timeout: float = 30.0
    sales_uploaded_by: str = "graph_xiaohongshu"

    # ============== 咕嘎 AI 实验室迁移配置 ==============
    # 账号规则文件目录。默认读取旧项目的规则包，不把业务规则硬编码到新项目。
    guga_account_dir: str = r"D:\guga-ai-lab\account"
    # 新项目内的任务产物根目录，后续用于 research bundle、草稿、视觉计划和发布包。
    guga_artifact_root: str = "static/guga_artifacts"

    # Claude/Sonnet 写稿接口，OpenAI-compatible /v1/chat/completions。
    guga_claude_base_url: str = ""
    guga_claude_model: str = "claude-sonnet-4-6"
    guga_claude_api_key: str = ""

    # GPT Image 2 / LCONAI 图片接口，OpenAI Images-compatible。
    lconai_base_url: str = "https://s.lconai.com/v1"
    lconai_api_key: str = ""
    guga_image_model: str = "gpt-image-2"
    # 普通 Guga workflow 默认不自动调用真实 provider；真实连通性优先走手动 smoke test。
    guga_workflow_real_provider_enabled: bool = False

    # ============== 管理员配置 ==============
    # 逗号分隔用户名；另外系统会把最早创建的用户视为管理员，便于老项目无角色字段时使用。
    admin_usernames: str = "admin"
    
    # ============== JWT 认证配置 ==============
    jwt_secret_key: str = "your-super-secret-key-change-in-production-2024"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24小时
    
    @property
    def async_database_url(self) -> str:
        """获取异步数据库 URL"""
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()


settings = get_settings()
