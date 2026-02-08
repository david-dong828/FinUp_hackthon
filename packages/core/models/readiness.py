from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ReadinessLevel(str, Enum):
    """Financial readiness level for investment education."""
    RED = "red"       # Not ready - basics only
    YELLOW = "yellow" # Cautious - low-risk education
    GREEN = "green"   # Ready - broader education


class ReadinessFactors(BaseModel):
    """Factors used to determine financial readiness."""

    has_emergency_fund: bool
    emergency_fund_months: float = Field(
        ge=0,
        description="Months of expenses covered by current savings"
    )
    target_emergency_months: float = Field(
        default=3.0,
        description="Recommended emergency fund target (typically 3-6 months)"
    )
    monthly_surplus: Decimal = Field(description="Monthly income minus expenses")
    monthly_expenses: Decimal
    current_savings: Optional[Decimal] = None
    monthly_income: Optional[Decimal] = None
    cashflow_stability: float = Field(
        ge=0,
        le=1,
        description="Score from 0-1 indicating income/expense stability"
    )
    debt_to_income_ratio: Optional[float] = Field(
        default=None,
        ge=0,
        description="Monthly debt payments / monthly income"
    )
    has_high_interest_debt: bool = False


class ReadinessResult(BaseModel):
    """Complete financial readiness assessment."""

    level: ReadinessLevel
    score: float = Field(ge=0, le=100, description="Numerical readiness score")
    factors: ReadinessFactors
    reasoning: str = Field(description="Human-readable explanation of the assessment")
    recommendations: list[str] = Field(
        default_factory=list,
        description="Steps to improve financial readiness"
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Risk warnings based on current situation"
    )

    def allows_topic(self, topic: str) -> bool:
        """Check if a topic is allowed given current readiness level."""
        basic_topics = {"budgeting_basics", "emergency_fund", "debt_management"}
        intermediate_topics = basic_topics | {
            "compound_interest", "index_funds", "diversification", "web3_risks"
        }

        if self.level == ReadinessLevel.RED:
            return topic in basic_topics
        elif self.level == ReadinessLevel.YELLOW:
            return topic in intermediate_topics
        else:  # GREEN
            return True
