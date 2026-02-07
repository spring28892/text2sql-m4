"""
LLM 模型管理器（Mac Mini M4 版本）

僅支援 Ollama 和 Azure OpenAI 兩種後端。
vLLM 需要 NVIDIA CUDA，Apple Silicon 不支援，已移除。

Apple Silicon 效能參考（M4 16GB）:
- llama3.1:8b (4-bit):  ~20-25 tokens/sec
- phi4:14b (4-bit):     ~12-18 tokens/sec
- codellama:13b (4-bit): ~15-20 tokens/sec
"""

from abc import ABC, abstractmethod

import httpx
from loguru import logger

from config.settings import get_settings, LLMSettings


class BaseLLMClient(ABC):
    """LLM 客戶端基礎類別"""

    @abstractmethod
    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        """生成文字回應"""
        ...

    @abstractmethod
    def generate_sync(self, prompt: str, model: str = None, **kwargs) -> str:
        """同步生成文字回應"""
        ...

    @abstractmethod
    def health_check(self) -> bool:
        """健康檢查"""
        ...


class OllamaClient(BaseLLMClient):
    """
    Ollama LLM 客戶端

    在 Apple Silicon 上使用 Metal 加速推理。
    Ollama 會自動管理模型的載入/卸載（16GB 記憶體下一次僅載入一個模型）。
    """

    def __init__(self, settings: LLMSettings):
        self.base_url = settings.ollama_base_url
        self.default_model = settings.ollama_model_primary
        # M4 推理較慢，延長 timeout
        self.timeout = 180.0  # 3 分鐘（14B 模型可能需要較長時間）

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": kwargs.get("temperature", 0.0),
                        "num_predict": kwargs.get("max_tokens", 1024),
                        "top_p": kwargs.get("top_p", 0.95),
                        # M4 記憶體有限，限制 context window
                        "num_ctx": kwargs.get("num_ctx", 4096),
                    },
                },
            )
            response.raise_for_status()
            return response.json()["response"]

    def generate_sync(self, prompt: str, model: str = None, **kwargs) -> str:
        model = model or self.default_model
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": kwargs.get("temperature", 0.0),
                        "num_predict": kwargs.get("max_tokens", 1024),
                        "top_p": kwargs.get("top_p", 0.95),
                        "num_ctx": kwargs.get("num_ctx", 4096),
                    },
                },
            )
            response.raise_for_status()
            return response.json()["response"]

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    def list_models(self) -> list[str]:
        """列出已安裝的模型"""
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                if response.status_code == 200:
                    models = response.json().get("models", [])
                    return [m["name"] for m in models]
        except Exception:
            pass
        return []

    def get_model_info(self, model: str) -> dict | None:
        """取得模型資訊（含大小）"""
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.post(
                    f"{self.base_url}/api/show",
                    json={"name": model},
                )
                if response.status_code == 200:
                    return response.json()
        except Exception:
            pass
        return None


class AzureOpenAIClient(BaseLLMClient):
    """Azure OpenAI 客戶端（雲端備用方案）"""

    def __init__(self, settings: LLMSettings):
        self.endpoint = settings.azure_openai_endpoint
        self.api_key = settings.azure_openai_api_key
        self.deployment = settings.azure_openai_deployment
        self.api_version = settings.azure_openai_api_version

    def _get_chat_url(self) -> str:
        return (
            f"{self.endpoint}openai/deployments/{self.deployment}"
            f"/chat/completions?api-version={self.api_version}"
        )

    def _get_headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "api-key": self.api_key,
        }

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                self._get_chat_url(),
                headers=self._get_headers(),
                json={
                    "messages": [
                        {"role": "system", "content": "You are a SQL expert. Generate SQL queries based on the user's question and the provided database schema."},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": kwargs.get("max_tokens", 2048),
                    "temperature": kwargs.get("temperature", 0.0),
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

    def generate_sync(self, prompt: str, model: str = None, **kwargs) -> str:
        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                self._get_chat_url(),
                headers=self._get_headers(),
                json={
                    "messages": [
                        {"role": "system", "content": "You are a SQL expert. Generate SQL queries based on the user's question and the provided database schema."},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": kwargs.get("max_tokens", 2048),
                    "temperature": kwargs.get("temperature", 0.0),
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

    def health_check(self) -> bool:
        if not self.api_key or not self.endpoint:
            return False
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(
                    f"{self.endpoint}openai/models?api-version={self.api_version}",
                    headers=self._get_headers(),
                )
                return response.status_code == 200
        except Exception:
            return False


class LLMManager:
    """
    LLM 管理器（M4 版本）

    根據設定自動選擇後端（Ollama 或 Azure OpenAI）。
    支援主力模型和快速模型的切換。

    M4 16GB 注意事項:
    - Ollama 會自動管理模型載入/卸載
    - 切換模型時有 5-10 秒的載入延遲（首次）
    - 建議盡量使用同一個模型以減少切換開銷
    """

    def __init__(self):
        self.settings = get_settings().llm
        self._client: BaseLLMClient | None = None
        self._init_client()

    def _init_client(self):
        """根據設定初始化對應的 LLM 客戶端"""
        backend = self.settings.llm_backend

        if backend == "ollama":
            self._client = OllamaClient(self.settings)
            logger.info(f"LLM 後端: Ollama ({self.settings.ollama_base_url})")
            logger.info(f"  主力模型: {self.settings.ollama_model_primary}")
            logger.info(f"  快速模型: {self.settings.ollama_model_fast}")
        elif backend == "azure_openai":
            self._client = AzureOpenAIClient(self.settings)
            logger.info(f"LLM 後端: Azure OpenAI ({self.settings.azure_openai_endpoint})")
        else:
            raise ValueError(
                f"不支援的 LLM 後端: {backend}。"
                f"Mac Mini M4 僅支援 'ollama' 或 'azure_openai'"
            )

    @property
    def client(self) -> BaseLLMClient:
        return self._client

    async def generate(
        self, prompt: str, use_fast_model: bool = False, **kwargs
    ) -> str:
        """
        生成文字回應

        Parameters
        ----------
        prompt : str
            提示詞
        use_fast_model : bool
            是否使用快速模型（適用於簡單查詢）
            注意：在 M4 上切換模型有延遲，路由器會盡量減少切換
        """
        model = self.settings.fast_model if use_fast_model else self.settings.primary_model
        logger.debug(f"使用模型: {model} (fast={use_fast_model})")
        return await self._client.generate(prompt, model=model, **kwargs)

    def generate_sync(
        self, prompt: str, use_fast_model: bool = False, **kwargs
    ) -> str:
        """同步版本的文字生成"""
        model = self.settings.fast_model if use_fast_model else self.settings.primary_model
        logger.debug(f"使用模型: {model} (fast={use_fast_model})")
        return self._client.generate_sync(prompt, model=model, **kwargs)

    def health_check(self) -> dict:
        """
        執行健康檢查

        Returns
        -------
        dict
            包含後端名稱、狀態、模型資訊
        """
        is_healthy = self._client.health_check()
        result = {
            "backend": self.settings.llm_backend,
            "platform": "Apple Silicon (M4)",
            "status": "healthy" if is_healthy else "unhealthy",
            "primary_model": self.settings.primary_model,
            "fast_model": self.settings.fast_model,
            "base_url": self.settings.base_url,
        }

        # 如果是 Ollama，額外列出已安裝的模型
        if isinstance(self._client, OllamaClient) and is_healthy:
            result["installed_models"] = self._client.list_models()

        return result


# 全域 LLM 管理器（單例模式）
_llm_manager: LLMManager | None = None


def get_llm_manager() -> LLMManager:
    """取得全域 LLM 管理器"""
    global _llm_manager
    if _llm_manager is None:
        _llm_manager = LLMManager()
    return _llm_manager
