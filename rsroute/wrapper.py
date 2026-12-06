"""one single wrapper for each model and provider"""

import inspect
from typing import Any, Dict, Optional, Union, List

from rsroute.base import BaseEstimator, BaseEstimatorAgent
from rsroute.urls import END_POINTS, URLS
from langchain_core.tools import StructuredTool

from rsroute.chat_models import (
    ChatGemini,
    ChatGPT,
    ChatMistral,
    ChatOpenRouter,
    ChatGroq
)

from rsroute.agents import (
    GeminiAgent,
    GroqAgent,
    ChatGPTAgent,
    ChatOpenRouterAgent,
    MistralAgent
)

PROVIDERS = {
    "gemini": ChatGemini,
    "openai": ChatGPT,
    "mistral": ChatMistral,
    "openrouter": ChatOpenRouter,
    "groq": ChatGroq,
}

PROVIDERS_AGENT = {
    "gemini_agent": GeminiAgent,
    "groq_agent": GroqAgent,
    "openai_agent": ChatGPTAgent,
    "openrouter_agent": ChatOpenRouterAgent,
    "mistral_agent": MistralAgent,
}


class init_chat_model(BaseEstimator):
    """Unified wrapper to initialize any RSRoute chat model"""

    def __new__(
        cls,
        provider: str,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        master_key: Optional[str] = None,
        max_tokens: Optional[int] = None,
        system_prompt: Optional[Any] = None,
        temperature : Optional[float] = 0.7,
        end_point: Optional[str] = None,
        rsroute_url: Optional[str] = None,
        **provider_specific_parameters: Any,
    ) -> Union[BaseEstimator]:
        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("`provider` must be a non-empty string.")

        provider_key = provider.strip().lower()
        provider_cls = PROVIDERS.get(provider_key)
        if provider_cls is None:
            available = ", ".join(PROVIDERS.keys())
            raise ValueError(
                f"Unsupported provider '{provider}'. Available providers: {available}"
            )

        if max_tokens is None and "max_token" in provider_specific_parameters:
            max_tokens = provider_specific_parameters.pop("max_token")
        else:
            provider_specific_parameters.pop("max_token", None)

        common_params: Dict[str, Any] = {
            "model": model,
            "timeout": timeout,
            "master_key": master_key,
            "max_tokens": max_tokens,
            "system_prompt": system_prompt,
            "end_point": end_point,
            "rsroute_url": rsroute_url,
            "temperature": temperature
        }
        init_kwargs: Dict[str, Any] = {
            key: value for key, value in common_params.items() if value is not None
        }

        sig = inspect.signature(provider_cls.__init__)
        allowed_specific_params = {
            name
            for name, param in sig.parameters.items()
            if name != "self"
            and param.kind != inspect.Parameter.VAR_KEYWORD
            and name not in common_params
        }

        for key, value in provider_specific_parameters.items():
            if key in allowed_specific_params and value is not None:
                init_kwargs[key] = value

        return provider_cls(**init_kwargs)




class init_agent_model(BaseEstimatorAgent):
    """Unified wrapper to initialize any RSRoute agent."""

    def __new__(
        cls,
        provider: str,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        master_key: Optional[str] = None,
        max_tokens: Optional[int] = None,
        system_prompt: Optional[Any] = None,
        temperature : Optional[float] = 0.7,
        end_point: Optional[str] = None,
        rsroute_url: Optional[str] = None,
        tools : List[StructuredTool] = None,
        max_tool_calling : int = 12,
        **provider_specific_parameters: Any,
    ) -> Union[BaseEstimatorAgent]:
        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("`provider` must be a non-empty string.")

        provider_key = provider.strip().lower()
        provider_cls = PROVIDERS_AGENT.get(provider_key + "_agent")
        if provider_cls is None:
            available = ", ".join(PROVIDERS_AGENT.keys())
            raise ValueError(
                f"Unsupported provider '{provider}'. Available providers: {available}"
            )

        if max_tokens is None and "max_token" in provider_specific_parameters:
            max_tokens = provider_specific_parameters.pop("max_token")
        else:
            provider_specific_parameters.pop("max_token", None)

        common_params: Dict[str, Any] = {
            "model": model,
            "timeout": timeout,
            "master_key": master_key,
            "max_tokens": max_tokens,
            "system_prompt": system_prompt,
            "end_point": end_point,
            "rsroute_url": rsroute_url,
            "tools": tools,
            "max_tool_calling": max_tool_calling,
            "temperature": temperature
        }
        init_kwargs: Dict[str, Any] = {
            key: value for key, value in common_params.items() if value is not None
        }

        sig = inspect.signature(provider_cls.__init__)
        allowed_specific_params = {
            name
            for name, param in sig.parameters.items()
            if name != "self"
            and param.kind != inspect.Parameter.VAR_KEYWORD
            and name not in common_params
        }

        for key, value in provider_specific_parameters.items():
            if key in allowed_specific_params and value is not None:
                init_kwargs[key] = value

        return provider_cls(**init_kwargs)