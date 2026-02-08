from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class SuggestionPriority(str, Enum):
    """Priority level for savings suggestions."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SuggestionCategory(str, Enum):
    """Categories of savings suggestions."""
    SUBSCRIPTION_CANCELLATION = "subscription_cancellation"
    SUBSCRIPTION_DOWNGRADE = "subscription_downgrade"
    SPENDING_REDUCTION = "spending_reduction"
    SWITCHING_PROVIDER = "switching_provider"
    BEHAVIORAL_CHANGE = "behavioral_change"
    NEGOTIATION = "negotiation"
    CONSOLIDATION = "consolidation"


class SavingsSuggestion(BaseModel):
    """A single actionable savings suggestion."""

    title: str = Field(max_length=100)
    description: str
    category: SuggestionCategory
    estimated_monthly_savings: Decimal = Field(ge=0)
    estimated_annual_savings: Decimal = Field(ge=0)
    priority: SuggestionPriority
    difficulty: str = Field(description="easy, medium, or hard")
    action_steps: list[str] = Field(
        min_length=1,
        description="Concrete steps to implement this suggestion"
    )
    related_merchants: list[str] = Field(
        default_factory=list,
        description="Merchants/transactions this suggestion relates to"
    )
    confidence: float = Field(
        default=0.8,
        ge=0,
        le=1,
        description="Confidence in the estimated savings"
    )


class SavingsAnalysisResult(BaseModel):
    """Complete savings analysis with suggestions."""

    total_potential_monthly_savings: Decimal
    total_potential_annual_savings: Decimal
    suggestions: list[SavingsSuggestion]
    summary: str = Field(description="Brief summary of savings opportunities")
