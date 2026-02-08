"""
Unit tests for core data models.
"""
from datetime import date
from decimal import Decimal

import pytest

from packages.core.models.transaction import Transaction, TransactionCategory
from packages.core.models.readiness import ReadinessLevel, ReadinessResult, ReadinessFactors
from packages.core.models.savings import SavingsSuggestion, SuggestionPriority, SuggestionCategory
from packages.core.models.education import EducationTopic, get_allowed_topics


class TestTransaction:
    """Tests for Transaction model."""

    def test_create_expense(self):
        """Test creating an expense transaction."""
        t = Transaction(
            date=date(2024, 1, 15),
            amount=Decimal("-50.00"),
            merchant="GROCERY STORE",
        )
        assert t.is_expense is True
        assert t.is_income is False
        assert t.absolute_amount == Decimal("50.00")

    def test_create_income(self):
        """Test creating an income transaction."""
        t = Transaction(
            date=date(2024, 1, 1),
            amount=Decimal("3500.00"),
            merchant="EMPLOYER",
            category=TransactionCategory.INCOME,
        )
        assert t.is_expense is False
        assert t.is_income is True

    def test_category_enum(self):
        """Test all category enum values."""
        assert TransactionCategory.GROCERIES.value == "groceries"
        assert TransactionCategory.HOUSING.value == "housing"
        assert len(TransactionCategory) >= 15  # At least 15 categories


class TestReadinessLevel:
    """Tests for ReadinessLevel enum."""

    def test_level_values(self):
        """Test readiness level values."""
        assert ReadinessLevel.RED.value == "red"
        assert ReadinessLevel.YELLOW.value == "yellow"
        assert ReadinessLevel.GREEN.value == "green"


class TestReadinessResult:
    """Tests for ReadinessResult model."""

    def test_allows_topic_red(self):
        """Test topic gating at RED level."""
        factors = ReadinessFactors(
            has_emergency_fund=False,
            emergency_fund_months=0.5,
            target_emergency_months=3.0,
            monthly_surplus=Decimal("-100"),
            monthly_expenses=Decimal("3000"),
            cashflow_stability=0.3,
        )
        result = ReadinessResult(
            level=ReadinessLevel.RED,
            score=20.0,
            factors=factors,
            reasoning="Test reasoning",
        )

        # RED should allow basics
        assert result.allows_topic("budgeting_basics") is True
        assert result.allows_topic("emergency_fund") is True

        # RED should block advanced
        assert result.allows_topic("index_funds") is False
        assert result.allows_topic("web3_basics") is False

    def test_allows_topic_green(self):
        """Test topic gating at GREEN level."""
        factors = ReadinessFactors(
            has_emergency_fund=True,
            emergency_fund_months=6.0,
            target_emergency_months=3.0,
            monthly_surplus=Decimal("500"),
            monthly_expenses=Decimal("3000"),
            cashflow_stability=0.9,
        )
        result = ReadinessResult(
            level=ReadinessLevel.GREEN,
            score=85.0,
            factors=factors,
            reasoning="Test reasoning",
        )

        # GREEN should allow all
        assert result.allows_topic("budgeting_basics") is True
        assert result.allows_topic("index_funds") is True
        assert result.allows_topic("web3_basics") is True


class TestSavingsSuggestion:
    """Tests for SavingsSuggestion model."""

    def test_create_suggestion(self):
        """Test creating a savings suggestion."""
        suggestion = SavingsSuggestion(
            title="Cancel unused subscription",
            description="You have a subscription you haven't used in 60 days",
            category=SuggestionCategory.SUBSCRIPTION_CANCELLATION,
            estimated_monthly_savings=Decimal("14.99"),
            estimated_annual_savings=Decimal("179.88"),
            priority=SuggestionPriority.HIGH,
            difficulty="easy",
            action_steps=["Log into account", "Cancel subscription"],
        )

        assert suggestion.priority == SuggestionPriority.HIGH
        assert suggestion.estimated_monthly_savings == Decimal("14.99")
        assert len(suggestion.action_steps) == 2


class TestEducationTopics:
    """Tests for education topic gating."""

    def test_red_topics(self):
        """Test allowed topics at RED level."""
        allowed = get_allowed_topics(ReadinessLevel.RED)

        assert EducationTopic.BUDGETING_BASICS in allowed
        assert EducationTopic.EMERGENCY_FUND in allowed
        assert EducationTopic.DEBT_MANAGEMENT in allowed

        # Should not include advanced
        assert EducationTopic.INDEX_FUNDS not in allowed
        assert EducationTopic.WEB3_BASICS not in allowed

    def test_yellow_topics(self):
        """Test allowed topics at YELLOW level."""
        allowed = get_allowed_topics(ReadinessLevel.YELLOW)

        # Should include RED topics
        assert EducationTopic.BUDGETING_BASICS in allowed

        # Should include YELLOW topics
        assert EducationTopic.COMPOUND_INTEREST in allowed
        assert EducationTopic.INDEX_FUNDS in allowed
        assert EducationTopic.DIVERSIFICATION in allowed

        # Should not include GREEN-only topics
        assert EducationTopic.WEB3_BASICS not in allowed
        assert EducationTopic.TAX_ADVANTAGED not in allowed

    def test_green_topics(self):
        """Test allowed topics at GREEN level."""
        allowed = get_allowed_topics(ReadinessLevel.GREEN)

        # Should include all topics
        assert EducationTopic.BUDGETING_BASICS in allowed
        assert EducationTopic.INDEX_FUNDS in allowed
        assert EducationTopic.WEB3_BASICS in allowed
        assert EducationTopic.TAX_ADVANTAGED in allowed

        # Should be all topics
        assert len(allowed) == len(EducationTopic)
