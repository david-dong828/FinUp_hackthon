import json
from typing import AsyncIterator, Optional

from packages.llm.provider import LLMConfig, LLMProvider, LLMResponse, Message


class MockProvider(LLMProvider):
    """Mock LLM provider for testing without API calls."""

    provider_name = "mock"

    def __init__(
        self,
        config: LLMConfig,
        default_response: Optional[str] = None,
        response_map: Optional[dict[str, str]] = None,
    ):
        super().__init__(config)
        self.default_response = default_response or self._get_default_mock_response()
        self.response_map = response_map or {}
        self.call_history: list[list[Message]] = []

    def _get_default_mock_response(self) -> str:
        """Get a sensible default mock response."""
        return json.dumps({
            "analysis": "Mock spending analysis",
            "suggestions": [
                {
                    "title": "Review subscriptions",
                    "description": "Consider reviewing monthly subscriptions",
                    "estimated_monthly_savings": 50.00,
                    "priority": "medium",
                    "difficulty": "easy",
                    "action_steps": ["List all subscriptions", "Cancel unused ones"]
                }
            ],
            "summary": "This is a mock response for testing purposes."
        })

    async def complete(
        self,
        messages: list[Message],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> LLMResponse:
        """Return a mock completion."""
        self.call_history.append(messages)

        # Check if there's a specific response for this prompt
        user_messages = [m for m in messages if m.role == "user"]
        if user_messages:
            last_user_message = user_messages[-1].content
            for key, response in self.response_map.items():
                if key.lower() in last_user_message.lower():
                    return LLMResponse(
                        content=response,
                        model=self.config.model,
                        usage={"prompt_tokens": 100, "completion_tokens": 50},
                        finish_reason="stop",
                    )

        return LLMResponse(
            content=self.default_response,
            model=self.config.model,
            usage={"prompt_tokens": 100, "completion_tokens": 50},
            finish_reason="stop",
        )

    async def stream(
        self,
        messages: list[Message],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream mock completion tokens."""
        self.call_history.append(messages)

        # Yield the default response word by word
        response = self.default_response
        words = response.split()
        for i, word in enumerate(words):
            if i > 0:
                yield " "
            yield word

    def set_response(self, response: str) -> None:
        """Set the default response for future calls."""
        self.default_response = response

    def add_response_pattern(self, pattern: str, response: str) -> None:
        """Add a response pattern mapping."""
        self.response_map[pattern] = response

    def clear_history(self) -> None:
        """Clear call history."""
        self.call_history = []

    def get_last_messages(self) -> list[Message]:
        """Get messages from the last call."""
        if self.call_history:
            return self.call_history[-1]
        return []
