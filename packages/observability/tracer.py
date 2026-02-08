import hashlib
import os
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Generator, Optional

try:
    import opik
    OPIK_AVAILABLE = True
except ImportError:
    OPIK_AVAILABLE = False


# Token pricing per 1M tokens (approximate, update as needed)
TOKEN_PRICING = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25},
    "claude-3-sonnet-20240229": {"input": 3.00, "output": 15.00},
    "claude-3-opus-20240229": {"input": 15.00, "output": 75.00},
}


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Calculate estimated cost for LLM usage."""
    pricing = TOKEN_PRICING.get(model, {"input": 1.0, "output": 2.0})
    input_cost = (prompt_tokens / 1_000_000) * pricing["input"]
    output_cost = (completion_tokens / 1_000_000) * pricing["output"]
    return input_cost + output_cost


def hash_prompt(prompt: str) -> str:
    """Create a short hash of a prompt for version tracking."""
    return hashlib.md5(prompt.encode()).hexdigest()[:12]


class OpikTracer:
    """
    Wrapper around Opik for tracing agent runs.

    Falls back to no-op if Opik is not available or configured.
    """

    def __init__(
        self,
        project_name: Optional[str] = None,
        enabled: bool = True,
    ):
        self.project_name = project_name or os.getenv("OPIK_PROJECT_NAME", "finup-mvp")
        self.enabled = enabled and OPIK_AVAILABLE
        self._client: Any = None
        self._current_trace: Any = None
        self._current_span: Any = None
        self._trace_stack: list[Any] = []
        self._span_stack: list[Any] = []

        # Track cumulative LLM usage for the current trace
        self._trace_usage: dict[str, Any] = {}

        if self.enabled:
            try:
                # Create Opik client with project name
                api_key = os.getenv("OPIK_API_KEY")
                workspace = os.getenv("OPIK_WORKSPACE")
                self._client = opik.Opik(
                    project_name=self.project_name,
                    api_key=api_key,
                    workspace=workspace,
                )
            except Exception as e:
                print(f"Warning: Failed to initialize Opik: {e}")
                self.enabled = False

    @contextmanager
    def trace(
        self,
        name: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> Generator[Any, None, None]:
        """
        Create a new trace for a complete agent run.

        Args:
            name: Name of the trace (e.g., "spending_analysis")
            metadata: Additional metadata to attach to the trace

        Yields:
            Trace object (or mock if Opik not available)
        """
        if not self.enabled or self._client is None:
            yield MockTrace(name)
            return

        # Reset trace-level usage tracking
        self._trace_usage = {
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_cost": 0.0,
            "llm_calls": 0,
        }

        trace = self._client.trace(
            name=name,
            metadata=metadata or {},
            start_time=datetime.now(),
        )
        self._current_trace = trace
        self._trace_stack.append(trace)

        try:
            yield trace
        finally:
            # Add cumulative usage to trace metadata
            trace.update(metadata={
                **(metadata or {}),
                "llm_usage": self._trace_usage,
            })
            trace.end()
            self._trace_stack.pop()
            self._current_trace = self._trace_stack[-1] if self._trace_stack else None

    @contextmanager
    def span(
        self,
        name: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> Generator[Any, None, None]:
        """
        Create a span within the current trace.

        Args:
            name: Name of the span (e.g., "categorization")
            metadata: Additional metadata for the span

        Yields:
            Span object (or mock if no active trace)
        """
        if not self.enabled or self._current_trace is None:
            yield MockSpan(name)
            return

        span = self._current_trace.span(
            name=name,
            metadata=metadata or {},
            start_time=datetime.now(),
        )
        self._current_span = span
        self._span_stack.append(span)

        try:
            yield span
        finally:
            span.end()
            self._span_stack.pop()
            self._current_span = self._span_stack[-1] if self._span_stack else None

    def log_input(self, data: dict[str, Any]) -> None:
        """Log input data to the current span or trace."""
        target = self._current_span or self._current_trace
        if target and self.enabled:
            try:
                target.update(input=data)
            except Exception:
                pass

    def log_output(self, data: dict[str, Any]) -> None:
        """Log output data to the current span or trace."""
        target = self._current_span or self._current_trace
        if target and self.enabled:
            try:
                target.update(output=data)
            except Exception:
                pass

    def log_llm_call(
        self,
        model: str,
        provider: str,
        system_prompt: str,
        user_prompt: str,
        response: str,
        prompt_tokens: int,
        completion_tokens: int,
        temperature: float = 0.7,
    ) -> None:
        """
        Log an LLM call with full details including usage and cost.

        Args:
            model: Model name
            provider: Provider name (openai, anthropic, etc.)
            system_prompt: System prompt text
            user_prompt: User prompt text
            response: LLM response text
            prompt_tokens: Number of input tokens
            completion_tokens: Number of output tokens
            temperature: Temperature used
        """
        cost = calculate_cost(model, prompt_tokens, completion_tokens)

        # Update trace-level cumulative usage (if tracking is active)
        if self._trace_usage:
            self._trace_usage["total_prompt_tokens"] += prompt_tokens
            self._trace_usage["total_completion_tokens"] += completion_tokens
            self._trace_usage["total_cost"] += cost
            self._trace_usage["llm_calls"] += 1

        target = self._current_span or self._current_trace
        if target and self.enabled:
            try:
                target.update(
                    metadata={
                        "model": model,
                        "provider": provider,
                        "temperature": temperature,
                        "system_prompt_hash": hash_prompt(system_prompt),
                        "user_prompt_hash": hash_prompt(user_prompt),
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "total_tokens": prompt_tokens + completion_tokens,
                        "estimated_cost_usd": round(cost, 6),
                    },
                    input={
                        "system_prompt": system_prompt[:500] + "..." if len(system_prompt) > 500 else system_prompt,
                        "user_prompt": user_prompt[:1000] + "..." if len(user_prompt) > 1000 else user_prompt,
                    },
                    output={
                        "response": response[:1000] + "..." if len(response) > 1000 else response,
                    }
                )
            except Exception:
                pass

    def log_evaluation_scores(
        self,
        scores: dict[str, float],
        category: str = "evaluation",
    ) -> None:
        """
        Log evaluation scores as feedback scores on the current trace.

        Args:
            scores: Dictionary of score_name -> score_value (0-5 scale)
            category: Category name for the scores
        """
        if self._current_trace and self.enabled:
            try:
                for name, value in scores.items():
                    self._current_trace.log_feedback_score(
                        name=name,
                        value=value,
                        category_name=category,
                    )
            except Exception:
                pass

    def log_model_metadata(
        self,
        provider: str,
        model: str,
        prompt_version: str = "v1",
    ) -> None:
        """
        Log model metadata to the current trace.

        Args:
            provider: LLM provider name
            model: Model name
            prompt_version: Version tag for prompts
        """
        if self._current_trace and self.enabled:
            try:
                self._current_trace.update(metadata={
                    "llm_provider": provider,
                    "llm_model": model,
                    "prompt_version": prompt_version,
                })
            except Exception:
                pass

    def add_review_label(
        self,
        label: str,
        reason: Optional[str] = None,
    ) -> None:
        """
        Add a human review label to the current trace.

        Args:
            label: Review label (good, needs_edit, unsafe)
            reason: Optional reason for the label
        """
        if self._current_trace and self.enabled:
            try:
                # Log as a feedback score with specific category
                label_scores = {"good": 5.0, "needs_edit": 2.5, "unsafe": 0.0}
                score = label_scores.get(label, 2.5)

                self._current_trace.log_feedback_score(
                    name="human_review",
                    value=score,
                    category_name="review",
                )

                # Also add as metadata
                self._current_trace.update(metadata={
                    "human_review_label": label,
                    "human_review_reason": reason,
                })
            except Exception:
                pass

    def log_error(self, error: str, step: Optional[str] = None) -> None:
        """Log an error to the current span or trace."""
        target = self._current_span or self._current_trace
        if target and self.enabled:
            try:
                error_metadata = {"error": error}
                if step:
                    error_metadata["error_step"] = step
                target.update(metadata=error_metadata)
            except Exception:
                pass

    def flush(self) -> None:
        """Flush any pending data to Opik."""
        if self._client and self.enabled:
            try:
                self._client.flush()
            except Exception:
                pass

    @property
    def current_trace_id(self) -> Optional[str]:
        """Get the current trace ID."""
        if self._current_trace and self.enabled:
            try:
                return self._current_trace.id
            except Exception:
                pass
        return None


class MockTrace:
    """Mock trace object for when Opik is not available."""

    def __init__(self, name: str):
        self.name = name
        self.id = f"mock-trace-{name}"
        self._attributes: dict[str, Any] = {}

    def span(self, name: str, **kwargs) -> "MockSpan":
        return MockSpan(name)

    def update(self, **kwargs) -> None:
        self._attributes.update(kwargs)

    def log_feedback_score(self, **kwargs) -> None:
        pass

    def end(self) -> None:
        pass


class MockSpan:
    """Mock span object for when Opik is not available."""

    def __init__(self, name: str):
        self.name = name
        self._attributes: dict[str, Any] = {}

    def update(self, **kwargs) -> None:
        self._attributes.update(kwargs)

    def end(self) -> None:
        pass
