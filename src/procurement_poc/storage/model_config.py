from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from procurement_poc.storage.sqlite_utils import sqlite_connection
from procurement_poc.storage.credentials import CredentialStore


PROVIDERS: tuple[dict[str, str], ...] = (
    {"id": "openai", "label": "OpenAI", "package": "langchain-openai", "key_env": "OPENAI_API_KEY", "key_arg": "api_key"},
    {"id": "anthropic", "label": "Anthropic", "package": "langchain-anthropic", "key_env": "ANTHROPIC_API_KEY", "key_arg": "api_key"},
    {"id": "azure_openai", "label": "Azure OpenAI", "package": "langchain-openai", "key_env": "AZURE_OPENAI_API_KEY", "key_arg": "api_key"},
    {"id": "azure_ai", "label": "Azure AI", "package": "langchain-azure-ai", "key_env": "AZURE_INFERENCE_CREDENTIAL", "key_arg": "api_key"},
    {"id": "google_genai", "label": "Google Gemini", "package": "langchain-google-genai", "key_env": "GOOGLE_API_KEY", "key_arg": "google_api_key"},
    {"id": "google_vertexai", "label": "Google Vertex AI", "package": "langchain-google-vertexai", "key_env": "GOOGLE_APPLICATION_CREDENTIALS", "key_arg": ""},
    {"id": "google_anthropic_vertex", "label": "Anthropic on Vertex AI", "package": "langchain-google-vertexai", "key_env": "GOOGLE_APPLICATION_CREDENTIALS", "key_arg": ""},
    {"id": "bedrock", "label": "Amazon Bedrock", "package": "langchain-aws", "key_env": "", "key_arg": ""},
    {"id": "bedrock_converse", "label": "Amazon Bedrock Converse", "package": "langchain-aws", "key_env": "", "key_arg": ""},
    {"id": "anthropic_bedrock", "label": "Anthropic on Bedrock", "package": "langchain-aws", "key_env": "", "key_arg": ""},
    {"id": "bedrock_mantle_openai", "label": "Bedrock Mantle OpenAI API", "package": "langchain-aws[openai]", "key_env": "", "key_arg": ""},
    {"id": "bedrock_mantle_anthropic", "label": "Bedrock Mantle Anthropic API", "package": "langchain-aws[anthropic]", "key_env": "", "key_arg": ""},
    {"id": "cohere", "label": "Cohere", "package": "langchain-cohere", "key_env": "COHERE_API_KEY", "key_arg": "cohere_api_key"},
    {"id": "fireworks", "label": "Fireworks AI", "package": "langchain-fireworks", "key_env": "FIREWORKS_API_KEY", "key_arg": "api_key"},
    {"id": "together", "label": "Together AI", "package": "langchain-together", "key_env": "TOGETHER_API_KEY", "key_arg": "api_key"},
    {"id": "mistralai", "label": "Mistral AI", "package": "langchain-mistralai", "key_env": "MISTRAL_API_KEY", "key_arg": "api_key"},
    {"id": "groq", "label": "Groq", "package": "langchain-groq", "key_env": "GROQ_API_KEY", "key_arg": "api_key"},
    {"id": "ollama", "label": "Ollama", "package": "langchain-ollama", "key_env": "", "key_arg": ""},
    {"id": "deepseek", "label": "DeepSeek", "package": "langchain-deepseek", "key_env": "DEEPSEEK_API_KEY", "key_arg": "api_key"},
    {"id": "xai", "label": "xAI", "package": "langchain-xai", "key_env": "XAI_API_KEY", "key_arg": "api_key"},
    {"id": "openrouter", "label": "OpenRouter", "package": "langchain-openrouter", "key_env": "OPENROUTER_API_KEY", "key_arg": "api_key"},
    {"id": "perplexity", "label": "Perplexity", "package": "langchain-perplexity", "key_env": "PPLX_API_KEY", "key_arg": "api_key"},
    {"id": "upstage", "label": "Upstage", "package": "langchain-upstage", "key_env": "UPSTAGE_API_KEY", "key_arg": "api_key"},
    {"id": "baseten", "label": "Baseten", "package": "langchain-baseten", "key_env": "BASETEN_API_KEY", "key_arg": "api_key"},
    {"id": "huggingface", "label": "Hugging Face", "package": "langchain-huggingface", "key_env": "HUGGINGFACEHUB_API_TOKEN", "key_arg": "huggingfacehub_api_token"},
    {"id": "nvidia", "label": "NVIDIA NIM", "package": "langchain-nvidia-ai-endpoints", "key_env": "NVIDIA_API_KEY", "key_arg": "api_key"},
    {"id": "litellm", "label": "LiteLLM", "package": "langchain-litellm", "key_env": "LITELLM_API_KEY", "key_arg": "api_key"},
    {"id": "ibm", "label": "IBM watsonx", "package": "langchain-ibm", "key_env": "WATSONX_APIKEY", "key_arg": "api_key"},
    {"id": "meta", "label": "Meta", "package": "langchain-meta", "key_env": "META_API_KEY", "key_arg": "api_key"},
    {"id": "langsmith", "label": "LangSmith", "package": "langchain-openai", "key_env": "LANGSMITH_API_KEY", "key_arg": "api_key"},
)
PROVIDER_BY_ID = {provider["id"]: provider for provider in PROVIDERS}


@dataclass(frozen=True)
class ModelConfig:
    provider: str
    model: str
    base_url: str = ""
    api_key_env: str = ""
    temperature: float = 0.0
    provider_options: dict[str, Any] = field(default_factory=dict)
    input_cost_per_1m_tokens: float | None = None
    output_cost_per_1m_tokens: float | None = None
    cached_input_cost_per_1m_tokens: float | None = None


class ModelConfigStore:
    """Persists model selection and endpoint settings, never API key values."""

    def __init__(self, database_path: str | Path) -> None:
        self.path = Path(database_path)
        self.credentials = CredentialStore(self.path.with_suffix(".credentials.json"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite_connection(self.path) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS model_config (config_id INTEGER PRIMARY KEY CHECK(config_id = 1), payload TEXT NOT NULL)")

    def load(self) -> ModelConfig:
        with sqlite_connection(self.path) as connection:
            row = connection.execute("SELECT payload FROM model_config WHERE config_id = 1").fetchone()
            if row:
                saved = json.loads(row[0])
                saved["provider_options"] = saved.get("provider_options") or {}
                config = ModelConfig(**saved)
                self._validate(config)
                return config
            provider = os.environ.get("LLM_PROVIDER", "openai")
            provider_meta = PROVIDER_BY_ID.get(provider, PROVIDER_BY_ID["openai"])
            default = ModelConfig(
                provider=provider,
                model=os.environ.get("LLM_MODEL", os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")),
                base_url=os.environ.get("LLM_BASE_URL", ""),
                api_key_env=os.environ.get("LLM_API_KEY_ENV", provider_meta["key_env"]),
            )
            self._validate(default)
            connection.execute("INSERT INTO model_config(config_id, payload) VALUES (1, ?)", (json.dumps(asdict(default)),))
            return default

    def save(self, payload: dict[str, Any]) -> ModelConfig:
        current = self.load()
        config = ModelConfig(
            provider=str(payload.get("provider", current.provider)).strip(),
            model=str(payload.get("model", current.model)).strip(),
            base_url=str(payload.get("base_url", current.base_url)).strip(),
            api_key_env=str(payload.get("api_key_env", current.api_key_env)).strip(),
            temperature=float(payload.get("temperature", current.temperature)),
            provider_options=payload.get("provider_options", current.provider_options or {}),
            input_cost_per_1m_tokens=self._optional_rate(payload.get("input_cost_per_1m_tokens", current.input_cost_per_1m_tokens)),
            output_cost_per_1m_tokens=self._optional_rate(payload.get("output_cost_per_1m_tokens", current.output_cost_per_1m_tokens)),
            cached_input_cost_per_1m_tokens=self._optional_rate(payload.get("cached_input_cost_per_1m_tokens", current.cached_input_cost_per_1m_tokens)),
        )
        self._validate(config)
        with sqlite_connection(self.path) as connection:
            connection.execute(
                "INSERT INTO model_config(config_id, payload) VALUES (1, ?) ON CONFLICT(config_id) DO UPDATE SET payload=excluded.payload",
                (json.dumps(asdict(config)),),
            )
        return config

    @staticmethod
    def _optional_rate(value: Any) -> float | None:
        if value is None or value == "":
            return None
        return float(value)

    @staticmethod
    def _validate(config: ModelConfig) -> None:
        if config.provider not in PROVIDER_BY_ID:
            raise ValueError(f"Unsupported provider: {config.provider}")
        if not config.model:
            raise ValueError("Model name is required")
        if not math.isfinite(config.temperature) or config.temperature < 0 or config.temperature > 2:
            raise ValueError("Temperature must be between 0 and 2")
        for name, rate in (
            ("Input token rate", config.input_cost_per_1m_tokens),
            ("Output token rate", config.output_cost_per_1m_tokens),
            ("Cached input token rate", config.cached_input_cost_per_1m_tokens),
        ):
            if rate is not None and (not math.isfinite(rate) or rate < 0):
                raise ValueError(f"{name} must be a finite, non-negative USD amount per million tokens")
        if config.base_url and not config.base_url.startswith(("https://", "http://")):
            raise ValueError("Base URL must start with http:// or https://")
        if not isinstance(config.provider_options, dict):
            raise ValueError("Provider options must be a JSON object")
        reserved = {"model", "model_provider", "base_url", "temperature", "timeout", "max_retries"}
        reserved.update(provider["key_arg"] for provider in PROVIDERS if provider["key_arg"])
        if reserved.intersection(config.provider_options):
            raise ValueError("Provider options cannot override core model, endpoint, or credential settings")

    @staticmethod
    def public(config: ModelConfig, credentials: CredentialStore | None = None) -> dict[str, Any]:
        credentials = credentials or CredentialStore()
        name = config.api_key_env or ("OPENAI_API_KEY" if config.provider == "openai" else "")
        status = credentials.status(name)
        if config.provider == "openai" and credentials.status()["source"] == "saved":
            status = credentials.status()
        if config.provider != "openai" and name == "OPENAI_API_KEY":
            status = CredentialStore(dotenv_path=credentials.dotenv_path).status(name)
        return {**asdict(config), "credential_configured": status["configured"], "credential_source": status["source"]}
