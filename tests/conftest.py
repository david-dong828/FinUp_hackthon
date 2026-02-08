"""
Pytest configuration and fixtures for FinUp tests.
"""
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Set test environment
os.environ.setdefault("FINUP_LLM_PROVIDER", "mock")
os.environ.setdefault("FINUP_LLM_MODEL", "mock-model")


@pytest.fixture
def sample_transactions():
    """Create sample transactions for testing."""
    from datetime import date
    from packages.core.models.transaction import Transaction, TransactionCategory

    return [
        Transaction(
            date=date(2024, 1, 1),
            amount=Decimal("3500.00"),
            merchant="EMPLOYER",
            category=TransactionCategory.INCOME,
        ),
        Transaction(
            date=date(2024, 1, 2),
            amount=Decimal("-1200.00"),
            merchant="LANDLORD",
            category=TransactionCategory.HOUSING,
        ),
        Transaction(
            date=date(2024, 1, 3),
            amount=Decimal("-85.00"),
            merchant="WHOLE FOODS",
            category=TransactionCategory.GROCERIES,
        ),
        Transaction(
            date=date(2024, 1, 4),
            amount=Decimal("-14.99"),
            merchant="NETFLIX",
            category=TransactionCategory.SUBSCRIPTIONS,
        ),
        Transaction(
            date=date(2024, 1, 5),
            amount=Decimal("-45.00"),
            merchant="SHELL GAS",
            category=TransactionCategory.TRANSPORTATION,
        ),
    ]


@pytest.fixture
def mock_llm():
    """Create a mock LLM provider for testing."""
    from packages.llm.factory import LLMProviderFactory

    return LLMProviderFactory.create_mock(
        default_response='{"suggestions": [], "analysis": {"summary": "Test"}}',
    )


@pytest.fixture
def tracer():
    """Create a disabled tracer for testing."""
    from packages.observability.tracer import OpikTracer

    return OpikTracer(enabled=False)


@pytest.fixture
def sample_csv_path(tmp_path):
    """Create a temporary CSV file for testing."""
    csv_content = """date,amount,merchant,description,category
2024-01-01,3500.00,EMPLOYER,SALARY,Income
2024-01-02,-1200.00,LANDLORD,RENT,Housing
2024-01-03,-85.00,WHOLE FOODS,GROCERIES,Groceries
2024-01-04,-14.99,NETFLIX,SUBSCRIPTION,Entertainment
2024-01-05,-45.00,SHELL GAS,FUEL,Transportation
"""
    csv_file = tmp_path / "test_transactions.csv"
    csv_file.write_text(csv_content)
    return csv_file


@pytest.fixture
def agent_context(sample_transactions):
    """Create an agent context with sample data."""
    from packages.agents.base import AgentContext

    return AgentContext(
        transactions=sample_transactions,
        user_income=Decimal("5000"),
        user_savings=Decimal("10000"),
    )
