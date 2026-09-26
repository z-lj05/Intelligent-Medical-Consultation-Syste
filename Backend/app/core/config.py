import os

from pydantic_settings import BaseSettings

# requests / httpx 会自动读取这些环境变量里的代理设置（大小写两种写法都认）
_PROXY_ENV_NAMES = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
    "http_proxy", "https_proxy", "all_proxy",
)


class Settings(BaseSettings):
    # 环境配置
    ENV: str = "development"  # 默认值为 "development"

    # 基础配置
    PROJECT_NAME: str = "FastAPI Template"
    API_V1_STR: str = "/api/v1"
    API_PORT: int = 8001

    # Docker 端口配置（可选，用于 docker-compose）
    REDIS_EXTERNAL_PORT: int = 6386
    NGINX_HTTP_PORT: int = 8086
    NGINX_HTTPS_PORT: int = 8446
    FLOWER_PORT: int = 5556

    # 数据库配置
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "app"

    # Redis 配置
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""

    # Celery 配置
    CELERY_BROKER_URL: str = ""  # 将在 __init__ 中设置
    CELERY_RESULT_BACKEND: str = ""  # 将在 __init__ 中设置

    # HTTP 代理配置 - 仅在测试环境中使用
    USE_HTTP_PROXY: bool = False  # 默认不使用代理
    HTTP_PROXY: str = "http://127.0.0.1:7890"
    HTTPS_PROXY: str = "http://127.0.0.1:7890"

    # 邮件配置
    MAIL_MAILER: str = "smtp"
    MAIL_HOST: str = "localhost"
    MAIL_PORT: int = 1025
    MAIL_USERNAME: str = "user"
    MAIL_PASSWORD: str = "password"
    MAIL_FROM_ADDRESS: str = "noreply@example.com"
    MAIL_FROM_NAME: str = "FastAPI Template"
    MAIL_ENCRYPTION: str = "none"

    # Brevo 配置
    BREVO_API_KEY: str = "dummy-api-key"
    BREVO_EMAIL_FROM: str = "noreply@example.com"
    BREVO_EMAIL_FROM_NAME: str = "FastAPI Template"

    # 管理员邮箱
    ADMIN_EMAIL: str = "admin@example.com"

    # JWT 配置
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # 邮箱验证码配置
    EMAIL_VERIFICATION_CODE_TTL: int = 600  # 验证码有效期10分钟

    # S3 配置
    AWS_ACCESS_KEY_ID: str = "your-access-key"
    AWS_SECRET_ACCESS_KEY: str = "your-secret-key"
    AWS_REGION: str = "us-east-1"
    AWS_BUCKET_NAME: str = "your-bucket-name"
    AWS_ENDPOINT: str = "https://s3.amazonaws.com"

    # AI 配置
    DASHSCOPE_API_KEY: str = "dummy-api-key"
    DASHSCOPE_EMBEDDING_MODEL: str = "text-embedding-v3"
    DASHSCOPE_RERANK_MODEL: str = "gte-rerank-v2"
    # 留空 = 走 DashScope 默认 endpoint（推荐）。
    # 只有确实要用「业务空间专属 endpoint」时才填这里——那种地址绑定了特定账号的业务空间，
    # 换个 key 调用会直接 403 Endpoint.AccessDenied: Workspace endpoint access denied。
    DASHSCOPE_RERANK_BASE_URL: str = ""
    # Rerank 精排开关（默认关：多一次外部调用 = 多一份延迟和费用）
    # 打开后 rag_service.search() 的**所有调用点自动生效**，不用逐个改；
    # 显式传 rerank=True/False 仍可覆盖（离线 A/B 评测要用）。
    RAG_RERANK_ENABLED: bool = False
    DEEPSEEK_API_KEY: str = "dummy-api-key"
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    LLM_DAILY_TOKEN_BUDGET: int = 1_000_000
    LLM_TIMEOUT_SECONDS: int = 30

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"  # 可选，指定编码

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # 在所有属性从环境变量加载完成后设置 Celery URL
        if self.REDIS_PASSWORD:
            redis_url = (
                f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/0"
            )
        else:
            redis_url = f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"
        self.CELERY_BROKER_URL = redis_url
        self.CELERY_RESULT_BACKEND = redis_url

        self._apply_proxy_env()

    def _apply_proxy_env(self) -> None:
        """按 USE_HTTP_PROXY 开关，决定进程环境里**留不留**代理变量。

        为什么必须在这里做、而且必须每个进程都做：

        docker compose 的 `env_file: .env` 会把 .env 里的 HTTP_PROXY / HTTPS_PROXY
        原样注入容器环境，而 requests / httpx **会自动读环境变量里的代理**。
        .env 里写的 `127.0.0.1:7890` 是开发机上的代理，进到容器里 127.0.0.1 指的是
        容器自己 —— 于是所有外呼（DashScope / DeepSeek）全部报
        `ProxyError: Unable to connect to proxy`，而且报错发生在第三方 SDK 内部，
        表面上看不出是配置问题。

        原实现把这个清理写在 `app/utils/utils.py:configure_http_proxy()` 里，
        但**全项目没有任何地方调用它**（死代码）→ 清理从没生效过。
        改在这里的好处：Settings 是所有入口（FastAPI / Celery worker / Celery beat /
        离线脚本）都必然加载的东西，一处生效、全部覆盖，不依赖"记得手动调一次"。
        """
        if self.USE_HTTP_PROXY:
            os.environ["HTTP_PROXY"] = self.HTTP_PROXY
            os.environ["HTTPS_PROXY"] = self.HTTPS_PROXY
            return
        for name in _PROXY_ENV_NAMES:
            os.environ.pop(name, None)


settings = Settings()
