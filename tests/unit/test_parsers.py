"""
Unit tests for CSV parser.
"""
from decimal import Decimal
from pathlib import Path

import pytest

from packages.core.parsers.csv_parser import (
    parse_date,
    parse_amount,
    normalize_category,
    parse_transactions,
)
from packages.core.models.transaction import TransactionCategory


class TestParseFunctions:
    """Tests for parsing helper functions."""

    def test_parse_date_iso(self):
        """Test parsing ISO format date."""
        result = parse_date("2024-01-15")
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_date_us_format(self):
        """Test parsing US format date."""
        result = parse_date("01/15/2024")
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_date_invalid(self):
        """Test parsing invalid date raises error."""
        with pytest.raises(ValueError):
            parse_date("not-a-date")

    def test_parse_amount_simple(self):
        """Test parsing simple amount."""
        assert parse_amount("100.00") == Decimal("100.00")
        assert parse_amount("-50.00") == Decimal("-50.00")

    def test_parse_amount_with_currency(self):
        """Test parsing amount with currency symbol."""
        assert parse_amount("$100.00") == Decimal("100.00")
        assert parse_amount("-$50.00") == Decimal("-50.00")

    def test_parse_amount_with_commas(self):
        """Test parsing amount with thousand separators."""
        assert parse_amount("1,234.56") == Decimal("1234.56")
        assert parse_amount("$1,234.56") == Decimal("1234.56")

    def test_parse_amount_parentheses_negative(self):
        """Test parsing parentheses notation for negative."""
        assert parse_amount("(100.00)") == Decimal("-100.00")
        assert parse_amount("($1,234.56)") == Decimal("-1234.56")

    def test_normalize_category_groceries(self):
        """Test normalizing grocery categories."""
        assert normalize_category("groceries") == TransactionCategory.GROCERIES
        assert normalize_category("Groceries") == TransactionCategory.GROCERIES
        assert normalize_category("grocery") == TransactionCategory.GROCERIES
        assert normalize_category("supermarket") == TransactionCategory.GROCERIES

    def test_normalize_category_dining(self):
        """Test normalizing dining categories."""
        assert normalize_category("dining") == TransactionCategory.DINING
        assert normalize_category("restaurants") == TransactionCategory.DINING
        assert normalize_category("food delivery") == TransactionCategory.DINING

    def test_normalize_category_income(self):
        """Test normalizing income categories."""
        assert normalize_category("income") == TransactionCategory.INCOME
        assert normalize_category("salary") == TransactionCategory.INCOME
        assert normalize_category("payroll") == TransactionCategory.INCOME

    def test_normalize_category_unknown(self):
        """Test normalizing unknown category."""
        assert normalize_category("random stuff") == TransactionCategory.OTHER
        assert normalize_category("") is None
        assert normalize_category(None) is None


class TestParseTransactions:
    """Tests for full CSV parsing."""

    def test_parse_simple_csv(self, sample_csv_path):
        """Test parsing a simple CSV file."""
        transactions = parse_transactions(sample_csv_path)

        assert len(transactions) == 5

        # Check first transaction (income)
        income = next(t for t in transactions if t.is_income)
        assert income.amount == Decimal("3500.00")
        assert income.merchant == "EMPLOYER"

        # Check expense
        expense = next(t for t in transactions if t.merchant == "WHOLE FOODS")
        assert expense.amount == Decimal("-85.00")

    def test_parse_nonexistent_file(self):
        """Test parsing nonexistent file raises error."""
        with pytest.raises(FileNotFoundError):
            parse_transactions(Path("/nonexistent/file.csv"))

    def test_transactions_sorted_by_date(self, sample_csv_path):
        """Test that transactions are sorted by date."""
        transactions = parse_transactions(sample_csv_path)

        dates = [t.date for t in transactions]
        assert dates == sorted(dates)
