"""
全域設定模組（Mac Mini M4 16GB 版本）

從 .env 檔案與環境變數讀取設定，並透過 Pydantic 進行驗證。
針對 Apple Silicon 環境最佳化：
- 移除 vLLM 相關設定（不支援 CUDA）
- 預設模型調整為 M4 可運行的尺寸（≤ 14B）
- 降低記憶體使用量相關參數
"""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 專案根目錄
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class DatabaseSettings(BaseSettings):
    """SQL Server 資料庫連線設定"""

    model_config = SettingsConfigDict(env_prefix="DB_")

    host: str = "localhost"
    port: int = 1433
    name: str = "social_welfare_dw"
    user: str = "readonly_user"
    password: str = ""
    # macOS 預設使用 ODBC Driver 18
    driver: str = "ODBC Driver 18 for SQL Server"

    @property
    def connection_string(self) -> str:
        """產生 pyodbc 連線字串"""
        return (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.host},{self.port};"
            f"DATABASE={self.name};"
            f"UID={self.user};"
            f"PWD={self.password};"
            "TrustServerCertificate=yes;"
        )

    @property
    def sqlalchemy_url(self) -> str:
        """產生 SQLAlchemy 連線 URL"""
        from urllib.parse import quote_plus

        params = quote_plus(self.connection_string)
        return f"mssql+pyodbc:///?odbc_connect={params}"


class LLMSettings(BaseSettings):
    """
    LLM 模型設定（M4 版本）

    僅支援 Ollama 和 Azure OpenAI。
    vLLM 需要 NVIDIA CUDA，Apple Silicon 不支援。
    """

    model_config = SettingsConfigDict(env_prefix="")

    # LLM 後端選擇（M4 僅支援 ollama 或 azure_openai）
    llm_backend: Literal["ollama", "azure_openai"] = "ollama"

    # Ollama 設定（M4 16GB 適用模型）
    ollama_base_url: str = "http://localhost:11434"
    ollama_model_primary: str = "phi4:14b"      # 主力: Phi-4 14B (~9GB)
    ollama_model_fast: str = "llama3.1:8b"       # 快速: Llama 3.1 8B (~5GB)

    # Azure OpenAI 設定（備用雲端方案）
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = "gpt-4o"
    azure_openai_api_version: str = "2024-08-01-preview"

    @property
    def primary_model(self) -> str:
        """取得主力模型名稱"""
        if self.llm_backend == "ollama":
            return self.ollama_model_primary
        else:
            return self.azure_openai_deployment

    @property
    def fast_model(self) -> str:
        """取得快速模型名稱"""
        if self.llm_backend == "ollama":
            return self.ollama_model_fast
        else:
            return self.azure_openai_deployment

    @property
    def base_url(self) -> str:
        """取得 LLM API Base URL"""
        if self.llm_backend == "ollama":
            return self.ollama_base_url
        else:
            return self.azure_openai_endpoint


class VannaSettings(BaseSettings):
    """Vanna.ai 設定"""

    model_config = SettingsConfigDict(env_prefix="VANNA_")

    model_name: str = "social_welfare_tw"


class ChromaSettings(BaseSettings):
    """ChromaDB 向量資料庫設定"""

    model_config = SettingsConfigDict(env_prefix="CHROMA_")

    persist_dir: str = str(PROJECT_ROOT / "data" / "chromadb")


class AppSettings(BaseSettings):
    """應用程式設定"""

    model_config = SettingsConfigDict(env_prefix="APP_")

    title: str = "社工資料查詢平台"
    port: int = 8501


class SecuritySettings(BaseSettings):
    """安全設定（M4 版本降低記憶體使用）"""

    model_config = SettingsConfigDict(env_prefix="")

    # M4 16GB 降低查詢上限以節省記憶體
    max_query_rows: int = Field(default=5000, alias="MAX_QUERY_ROWS")
    # M4 推理較慢，延長逾時
    sql_timeout_seconds: int = Field(default=90, alias="SQL_TIMEOUT_SECONDS")
    enable_query_logging: bool = Field(default=True, alias="ENABLE_QUERY_LOGGING")


class LogSettings(BaseSettings):
    """日誌設定"""

    model_config = SettingsConfigDict(env_prefix="LOG_")

    level: str = "INFO"
    dir: str = str(PROJECT_ROOT / "logs")


class Settings:
    """整合所有設定的主類別"""

    def __init__(self):
        self.db = DatabaseSettings()
        self.llm = LLMSettings()
        self.vanna = VannaSettings()
        self.chroma = ChromaSettings()
        self.app = AppSettings()
        self.security = SecuritySettings()
        self.log = LogSettings()


# 全域設定實例（單例模式）
_settings: Settings | None = None


def get_settings() -> Settings:
    """取得全域設定實例"""
    global _settings
    if _settings is None:
        # 載入 .env 檔案
        from dotenv import load_dotenv

        load_dotenv(PROJECT_ROOT / ".env")
        _settings = Settings()
    return _settings
