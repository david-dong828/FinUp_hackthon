from datetime import datetime
from functools import wraps
from typing import Callable, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


def trace_agent(agent_name: str):
    """
    Decorator to automatically trace agent execution.

    Wraps the execute method of an agent to:
    - Create a span for the execution
    - Log input/output types
    - Track duration and status
    - Capture errors

    Usage:
        class MyAgent(BaseAgent):
            @trace_agent("my_agent")
            async def execute(self, input_data, context):
                ...
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        async def wrapper(self, *args, **kwargs):
            tracer = getattr(self, "tracer", None)
            if tracer is None:
                return await func(self, *args, **kwargs)

            with tracer.span(f"{agent_name}.execute") as span:
                start_time = datetime.utcnow()
                span_metadata = {}

                # Log input type
                if args:
                    span_metadata["input_type"] = type(args[0]).__name__

                try:
                    result = await func(self, *args, **kwargs)

                    # Log success
                    span_metadata["status"] = "success"
                    if result is not None:
                        span_metadata["output_type"] = type(result).__name__

                    return result

                except Exception as e:
                    # Log error
                    span_metadata["status"] = "error"
                    span_metadata["error"] = str(e)
                    span_metadata["error_type"] = type(e).__name__
                    raise

                finally:
                    duration = (datetime.utcnow() - start_time).total_seconds()
                    span_metadata["duration_seconds"] = duration
                    span.update(metadata=span_metadata)

        return wrapper

    return decorator


def trace_step(step_name: str):
    """
    Decorator to trace individual processing steps within an agent.

    Usage:
        @trace_step("parse_transactions")
        async def _parse(self, data):
            ...
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        async def wrapper(self, *args, **kwargs):
            tracer = getattr(self, "tracer", None)
            if tracer is None:
                return await func(self, *args, **kwargs)

            with tracer.span(step_name):
                return await func(self, *args, **kwargs)

        return wrapper

    return decorator


def trace_sync_step(step_name: str):
    """
    Decorator to trace synchronous processing steps.

    Usage:
        @trace_sync_step("calculate_totals")
        def _calculate(self, data):
            ...
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            tracer = getattr(self, "tracer", None)
            if tracer is None:
                return func(self, *args, **kwargs)

            with tracer.span(step_name):
                return func(self, *args, **kwargs)

        return wrapper

    return decorator
