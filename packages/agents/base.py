from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Generic, Optional, TypeVar

from packages.core.models.education import EducationResponse
from packages.core.models.readiness import ReadinessResult
from packages.core.models.savings import SavingsAnalysisResult
from packages.core.models.spending import SpendSummary
from packages.core.models.transaction import Transaction
from packages.llm.provider import LLMProvider
from packages.observability.tracer import OpikTracer

InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT")


@dataclass
class AgentContext:
    """
    Shared context passed between agents in the pipeline.

    This object is mutated as agents process data, allowing
    downstream agents to access results from upstream agents.
    """

    # Input data
    transactions: list[Transaction] = field(default_factory=list)
    user_income: Optional[Decimal] = None
    user_savings: Optional[Decimal] = None
    user_fixed_costs: Optional[Decimal] = None

    # Results from agents (populated during pipeline execution)
    spend_summary: Optional[SpendSummary] = None
    savings_analysis: Optional[SavingsAnalysisResult] = None
    readiness_result: Optional[ReadinessResult] = None
    education_response: Optional[EducationResponse] = None

    # Metadata
    run_id: Optional[str] = None
    version_tag: str = "mvp"

    @property
    def has_spending_data(self) -> bool:
        """Check if spending analysis has been completed."""
        return self.spend_summary is not None

    @property
    def has_readiness(self) -> bool:
        """Check if readiness evaluation has been completed."""
        return self.readiness_result is not None

    @property
    def transaction_count(self) -> int:
        """Get the number of transactions."""
        return len(self.transactions)

    def get_monthly_expenses(self) -> Optional[Decimal]:
        """Calculate monthly expenses from spend summary."""
        if self.spend_summary is None:
            return None

        # Estimate monthly from the period
        days = (self.spend_summary.period_end - self.spend_summary.period_start).days + 1
        if days <= 0:
            return None

        daily_avg = self.spend_summary.total_expenses / days
        return daily_avg * 30  # Approximate monthly


class BaseAgent(ABC, Generic[InputT, OutputT]):
    """
    Base class for all FinUp agents.

    Each agent:
    - Receives typed input and context
    - Uses an LLM for reasoning
    - Produces typed output
    - Is traced via Opik
    """

    def __init__(
        self,
        llm: LLMProvider,
        tracer: OpikTracer,
        name: str,
    ):
        self.llm = llm
        self.tracer = tracer
        self.name = name

    @abstractmethod
    async def execute(
        self,
        input_data: InputT,
        context: AgentContext,
    ) -> OutputT:
        """
        Execute the agent's main task.

        Args:
            input_data: Primary input for this agent
            context: Shared context with results from other agents

        Returns:
            Agent's output
        """
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """
        Get the system prompt for this agent.

        Returns:
            System prompt string
        """
        pass

    def _log_step(self, step_name: str, data: dict[str, Any]) -> None:
        """Log a processing step to the tracer."""
        with self.tracer.span(f"{self.name}.{step_name}"):
            self.tracer.log_output(data)

    async def _call_llm(
        self,
        user_prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> str:
        """
        Make an LLM call with tracing.

        Args:
            user_prompt: The user prompt
            system_prompt: Override system prompt (uses default if None)
            temperature: LLM temperature

        Returns:
            LLM response content
        """
        from packages.llm.provider import Message

        system = system_prompt or self.get_system_prompt()

        with self.tracer.span(f"{self.name}.llm_call") as span:
            messages = [
                Message.system(system),
                Message.user(user_prompt),
            ]

            response = await self.llm.complete(messages, temperature=temperature)

            # Log full LLM call details including usage and cost
            self.tracer.log_llm_call(
                model=response.model,
                provider=getattr(self.llm, 'provider_name', 'unknown'),
                system_prompt=system,
                user_prompt=user_prompt,
                response=response.content,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                temperature=temperature,
            )

            return response.content
