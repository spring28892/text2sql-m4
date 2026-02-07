"""
LLM 模型管理器

支援多種 LLM 後端：Ollama、vLLM、Azure OpenAI。
提供統一介面進行文字生成。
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
    """Ollama LLM 客戶端"""

    def __init__(self, settings: LLMSettings):
        self.base_url = settings.ollama_base_url
        self.default_model = settings.ollama_model_primary

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": kwargs.get("temperature", 0.0),
                        "num_predict": kwargs.get("max_tokens", 2048),
                        "top_p": kwargs.get("top_p", 0.95),
                    },
                },
            )
            response.raise_for_status()
            return response.json()["response"]

    def generate_sync(self, prompt: str, model: str = None, **kwargs) -> str:
        model = model or self.default_model
        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": kwargs.get("temperature", 0.0),
                        "num_predict": kwargs.get("max_tokens", 2048),
                        "top_p": kwargs.get("top_p", 0.95),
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


class VLLMClient(BaseLLMClient):
    """vLLM OpenAI-compatible 客戶端"""

    def __init__(self, settings: LLMSettings):
        self.base_url = settings.vllm_base_url
        self.default_model = settings.vllm_model_primary

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/completions",
                json={
                    "model": model,
                    "prompt": prompt,
                    "max_tokens": kwargs.get("max_tokens", 2048),
                    "temperature": kwargs.get("temperature", 0.0),
                    "top_p": kwargs.get("top_p", 0.95),
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["text"]

    def generate_sync(self, prompt: str, model: str = None, **kwargs) -> str:
        model = model or self.default_model
        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                f"{self.base_url}/completions",
                json={
                    "model": model,
                    "prompt": prompt,
                    "max_tokens": kwargs.get("max_tokens", 2048),
                    "temperature": kwargs.get("temperature", 0.0),
                    "top_p": kwargs.get("top_p", 0.95),
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["text"]

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/models")
                return response.status_code == 200
        except Exception:
            return False


class AzureOpenAIClient(BaseLLMClient):
    """Azure OpenAI 客戶端（備用方案）"""

    def __init__(self, settings: LLMSettings):
        self.endpoint = settings.azure_openai_endpoint
        self.api_key = settings.azure_openai_api_key
        self.deployment = settings.azure_openai_deployment
        self.api_version = settings.azure_openai_api_version

    def _get_url(self) -> str:
        return (
            f"{self.endpoint}openai/deployments/{self.deployment}"
            f"/completions?api-version={self.api_version}"
        )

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
    LLM 管理器

    根據設定自動選擇後端，並提供統一的生成介面。
    支援主力模型（精準）和快速模型（快速回應）的切換。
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
        elif backend == "vllm":
            self._client = VLLMClient(self.settings)
            logger.info(f"LLM 後端: vLLM ({self.settings.vllm_base_url})")
        elif backend == "azure_openai":
            self._client = AzureOpenAIClient(self.settings)
            logger.info(f"LLM 後端: Azure OpenAI ({self.settings.azure_openai_endpoint})")
        else:
            raise ValueError(f"不支援的 LLM 後端: {backend}")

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
        return {
            "backend": self.settings.llm_backend,
            "status": "healthy" if is_healthy else "unhealthy",
            "primary_model": self.settings.primary_model,
            "fast_model": self.settings.fast_model,
            "base_url": self.settings.base_url,
        }


# 全域 LLM 管理器（單例模式）
_llm_manager: LLMManager | None = None


def get_llm_manager() -> LLMManager:
    """取得全域 LLM 管理器"""
    global _llm_manager
    if _llm_manager is None:
        _llm_manager = LLMManager()
    return _llm_manager
