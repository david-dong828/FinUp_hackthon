import os
from typing import AsyncIterator, Optional

from openai import AsyncOpenAI

from packages.llm.provider import LLMConfig, LLMProvider, LLMResponse, Message


class OpenAIProvider(LLMProvider):
    """OpenAI API provider implementation."""

    provider_name = "openai"

    def __init__(
        self,
        config: LLMConfig,
        api_key: Optional[str] = None,
    ):
        super().__init__(config)
        self.api_key = api_key or config.api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key not provided")

        self.client = AsyncOpenAI(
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
        """Send messages and get a completion from OpenAI."""
        formatted_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
        ]

        response = await self.client.chat.completions.create(
            model=self.config.model,
            messages=formatted_messages,
            temperature=temperature or self.config.temperature,
            max_tokens=max_tokens or self.config.max_tokens,
            **kwargs,
        )

        choice = response.choices[0]

        return LLMResponse(
            content=choice.message.content or "",
            model=response.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
            },
            finish_reason=choice.finish_reason or "stop",
        )

    async def complete_with_vision(
        self,
        messages: list[Message],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> LLMResponse:
        """
        Send messages with image content and get a completion.

        Messages can contain content as a list of parts including text and images.
        """
        formatted_messages = []
        for m in messages:
            if isinstance(m.content, list):
                # Multi-part content (text + images)
                formatted_messages.append({
                    "role": m.role,
                    "content": m.content,
                })
            else:
                formatted_messages.append({
                    "role": m.role,
                    "content": m.content,
                })

        # Use gpt-4o for vision tasks
        vision_model = "gpt-4o"

        response = await self.client.chat.completions.create(
            model=vision_model,
            messages=formatted_messages,
            temperature=temperature or 0.3,
            max_tokens=max_tokens or 4000,
            **kwargs,
        )

        choice = response.choices[0]

        return LLMResponse(
            content=choice.message.content or "",
            model=response.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
            },
            finish_reason=choice.finish_reason or "stop",
        )

    async def stream(
        self,
        messages: list[Message],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream completion tokens from OpenAI."""
        formatted_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
        ]

        stream = await self.client.chat.completions.create(
            model=self.config.model,
            messages=formatted_messages,
            temperature=temperature or self.config.temperature,
            max_tokens=max_tokens or self.config.max_tokens,
            stream=True,
            **kwargs,
        )

        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
