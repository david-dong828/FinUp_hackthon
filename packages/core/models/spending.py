from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from .transaction import TransactionCategory


class CategoryBreakdown(BaseModel):
    """Spending breakdown for a single category."""

    category: TransactionCategory
    total_amount: Decimal = Field(description="Total spent in this category (positive)")
    transaction_count: int
    percentage_of_spending: float = Field(ge=0, le=100)
    average_per_transaction: Decimal
    month_over_month_change: Optional[float] = Field(
        default=None,
        description="Percentage change from previous month"
    )


class RecurringCharge(BaseModel):
    """Detected recurring charge or subscription."""

    merchant: str
    amount: Decimal = Field(description="Typical charge amount (positive)")
    frequency: str = Field(description="weekly, monthly, quarterly, or annual")
    category: TransactionCategory
    confidence: float = Field(ge=0, le=1, description="Detection confidence score")
    first_seen: date
    last_seen: date
    occurrence_count: int
    estimated_annual_cost: Decimal


class SpendSummary(BaseModel):
    """Complete spending summary for a period."""

    period_start: date
    period_end: date
    total_income: Decimal
    total_expenses: Decimal = Field(description="Positive value")
    net_cashflow: Decimal = Field(description="Income minus expenses")
    category_breakdown: list[CategoryBreakdown]
    recurring_charges: list[RecurringCharge]
    top_merchants: list[tuple[str, Decimal]] = Field(
        description="List of (merchant, total_spent) tuples"
    )
    daily_average_spending: Decimal
    transaction_count: int

    @property
    def savings_rate(self) -> float:
        """Calculate savings rate as percentage of income."""
        if self.total_income == 0:
            return 0.0
        return float(self.net_cashflow / self.total_income * 100)
