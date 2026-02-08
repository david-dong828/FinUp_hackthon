import os
from typing import AsyncIterator, Optional

from anthropic import AsyncAnthropic

from packages.llm.provider import LLMConfig, LLMProvider, LLMResponse, Message


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider implementation."""

    provider_name = "anthropic"

    def __init__(
        self,
        config: LLMConfig,
        api_key: Optional[str] = None,
    ):
        super().__init__(config)
        self.api_key = api_key or config.api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Anthropic API key not provided")

        self.client = AsyncAnthropic(
            api_key=self.api_key,
            timeout=config.timeout,
        )

    async def complete(
        self,
        messages: list[Message],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> LLMResponse:
        """Send messages and get a completion from Anthropic."""
        # Extract system message (Anthropic handles it separately)
        system_content = None
        chat_messages = []

        for m in messages:
            if m.role == "system":
                system_content = m.content
            else:
                chat_messages.append({"role": m.role, "content": m.content})

        # Ensure we have at least one user message
        if not chat_messages:
            raise ValueError("At least one user message is required")

        response = await self.client.messages.create(
            model=self.config.model,
            system=system_content or "",
            messages=chat_messages,
            temperature=temperature or self.config.temperature,
            max_tokens=max_tokens or self.config.max_tokens,
        )

        # Extract text content
        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        return LLMResponse(
            content=content,
            model=response.model,
            usage={
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
            },
            finish_reason=response.stop_reason or "end_turn",
        )

    async def stream(
        self,
        messages: list[Message],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream completion tokens from Anthropic."""
        # Extract system message
        system_content = None
        chat_messages = []

        for m in messages:
            if m.role == "system":
                system_content = m.content
            else:
                chat_messages.append({"role": m.role, "content": m.content})

        async with self.client.messages.stream(
            model=self.config.model,
            system=system_content or "",
            messages=chat_messages,
            temperature=temperature or self.config.temperature,
            max_tokens=max_tokens or self.config.max_tokens,
        ) as stream:
            async for text in stream.text_stream:
                yield text
