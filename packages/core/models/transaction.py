from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TransactionCategory(str, Enum):
    """Categories for classifying transactions."""
    HOUSING = "housing"
    UTILITIES = "utilities"
    GROCERIES = "groceries"
    DINING = "dining"
    TRANSPORTATION = "transportation"
    ENTERTAINMENT = "entertainment"
    SHOPPING = "shopping"
    HEALTHCARE = "healthcare"
    SUBSCRIPTIONS = "subscriptions"
    PERSONAL_CARE = "personal_care"
    EDUCATION = "education"
    TRAVEL = "travel"
    INSURANCE = "insurance"
    DEBT_PAYMENT = "debt_payment"
    SAVINGS = "savings"
    INCOME = "income"
    TRANSFER = "transfer"
    OTHER = "other"


class Transaction(BaseModel):
    """Represents a single financial transaction."""

    date: date
    amount: Decimal = Field(description="Negative for expenses, positive for income")
    merchant: str
    description: Optional[str] = None
    category: Optional[TransactionCategory] = None
    is_recurring: bool = False
    raw_category: Optional[str] = Field(
        default=None,
        description="Original category from CSV if provided"
    )

    @property
    def is_expense(self) -> bool:
        """Check if this transaction is an expense."""
        return self.amount < 0

    @property
    def is_income(self) -> bool:
        """Check if this transaction is income."""
        return self.amount > 0

    @property
    def absolute_amount(self) -> Decimal:
        """Get the absolute value of the transaction amount."""
        return abs(self.amount)

    model_config = {"frozen": False}
