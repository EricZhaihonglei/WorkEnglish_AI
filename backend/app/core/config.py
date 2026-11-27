"""应用配置：全部来自环境变量 / .env（pydantic-settings）。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

# .env 固定定位到仓库根目录，避免受启动目录影响
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    # App
    app_env: str = "development"
    app_name: str = "WorkEnglish AI"
    app_secret_key: str = "dev-insecure-secret-change-me"
    app_base_url: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000"

    # 数据库（本地快速体验默认 SQLite；生产使用 PostgreSQL）
    database_url: str = "sqlite+aiosqlite:///./workenglish_dev.db"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    # 默认 true：无 Redis 的快速开发/测试环境内联执行任务；生产环境必须在 .env 中显式设为 false
    celery_task_always_eager: bool = True

    # Auth
    access_token_expire_minutes: int = 20
    refresh_token_expire_days: int = 14

    # 存储
    storage_backend: str = "local"  # local | s3
    storage_local_dir: str = "./storage"
    s3_endpoint_url: Optional[str] = None
    s3_access_key: Optional[str] = None
    s3_secret_key: Optional[str] = None
    s3_bucket: str = "workenglish-private"
    s3_region: str = "us-east-1"
    s3_force_path_style: bool = True

    # 上传限制
    max_upload_size_mb: int = 20
    max_files_per_upload: int = 5
    max_uploads_per_day: int = 50

    # 解析器限制（V1.1 S10）
    parser_max_pages: int = 300
    parser_max_memory_mb: int = 512

    # LLM
    llm_provider: str = "mock"  # mock | openai_compatible
    llm_base_url: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_model: Optional[str] = None
    llm_timeout_seconds: int = 90
    llm_max_retries: int = 2
    llm_max_input_chars: int = 30000
    llm_max_output_tokens: int = 5000
    llm_temperature: float = 0.2

    # 用户每日 AI Token 预算（V1.1 S7）
    default_daily_ai_token_budget: int = 200000

    # CORS（逗号分隔来源列表）
    backend_cors_origins: str = "http://localhost:3000"

    # 登录限流
    rate_limit_login_attempts: int = 10
    rate_limit_login_window_seconds: int = 300

    # 日志
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.backend_cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def storage_root(self) -> Path:
        return Path(self.storage_local_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
