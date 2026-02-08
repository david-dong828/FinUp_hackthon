import os
from enum import Enum
from typing import Optional

from .provider import LLMConfig, LLMProvider
from .providers.anthropic_provider import AnthropicProvider
from .providers.mock_provider import MockProvider
from .providers.openai_provider import OpenAIProvider


class ProviderType(str, Enum):
    """Supported LLM provider types."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    MOCK = "mock"


# Default models for each provider
DEFAULT_MODELS = {
    ProviderType.OPENAI: "gpt-4o-mini",
    ProviderType.ANTHROPIC: "claude-3-haiku-20240307",
    ProviderType.MOCK: "mock-model",
}


class LLMProviderFactory:
    """Factory for creating LLM provider instances."""

    @staticmethod
    def create(
        provider_type: ProviderType | str,
        config: Optional[LLMConfig] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs,
    ) -> LLMProvider:
        """
        Create an LLM provider instance.

        Args:
            provider_type: Type of provider to create
            config: Optional LLMConfig (will be created if not provided)
            api_key: API key (overrides config and env vars)
            model: Model name (overrides config and defaults)
            **kwargs: Additional provider-specific arguments

        Returns:
            Configured LLM provider instance
        """
        if isinstance(provider_type, str):
            provider_type = ProviderType(provider_type.lower())

        # Build config if not provided
        if config is None:
            model_name = model or DEFAULT_MODELS.get(provider_type, "gpt-4o-mini")
            config = LLMConfig(
                model=model_name,
                api_key=api_key,
            )
        elif model:
            config.model = model
        if api_key:
            config.api_key = api_key

        # Create provider instance
        if provider_type == ProviderType.OPENAI:
            return OpenAIProvider(config, api_key=api_key)
        elif provider_type == ProviderType.ANTHROPIC:
            return AnthropicProvider(config, api_key=api_key)
        elif provider_type == ProviderType.MOCK:
            return MockProvider(config, **kwargs)
        else:
            raise ValueError(f"Unknown provider type: {provider_type}")

    @staticmethod
    def from_env(
        model_override: Optional[str] = None,
    ) -> LLMProvider:
        """
        Create an LLM provider from environment variables.

        Reads:
            - FINUP_LLM_PROVIDER: Provider type (openai, anthropic, mock)
            - FINUP_LLM_MODEL: Model name
            - OPENAI_API_KEY: OpenAI API key (if using OpenAI)
            - ANTHROPIC_API_KEY: Anthropic API key (if using Anthropic)

        Returns:
            Configured LLM provider instance
        """
        provider_str = os.getenv("FINUP_LLM_PROVIDER", "openai").lower()
        model = model_override or os.getenv("FINUP_LLM_MODEL")

        try:
            provider_type = ProviderType(provider_str)
        except ValueError:
            raise ValueError(
                f"Invalid FINUP_LLM_PROVIDER: {provider_str}. "
                f"Must be one of: {', '.join(p.value for p in ProviderType)}"
            )

        # Get default model if not specified
        if not model:
            model = DEFAULT_MODELS.get(provider_type)

        config = LLMConfig(model=model or "gpt-4o-mini")

        return LLMProviderFactory.create(provider_type, config)

    @staticmethod
    def create_mock(
        default_response: Optional[str] = None,
        response_map: Optional[dict[str, str]] = None,
    ) -> MockProvider:
        """
        Convenience method to create a mock provider for testing.

        Args:
            default_response: Default response to return
            response_map: Map of patterns to responses

        Returns:
            Configured mock provider
        """
        config = LLMConfig(model="mock-model")
        return MockProvider(
            config,
            default_response=default_response,
            response_map=response_map,
        )
