from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from packages.core.models.spending import RecurringCharge
from packages.core.models.transaction import Transaction, TransactionCategory


def detect_recurring_charges(
    transactions: list[Transaction],
    min_occurrences: int = 2,
    amount_tolerance: float = 0.10,  # 10% tolerance for amount variation
) -> list[RecurringCharge]:
    """
    Detect recurring charges/subscriptions from transaction history.

    Args:
        transactions: List of transactions to analyze
        min_occurrences: Minimum times a charge must appear to be considered recurring
        amount_tolerance: Percentage tolerance for amount variations

    Returns:
        List of detected recurring charges
    """
    # Group transactions by merchant (normalized)
    merchant_transactions: dict[str, list[Transaction]] = defaultdict(list)

    for t in transactions:
        if t.is_expense:
            # Normalize merchant name for grouping
            merchant_key = normalize_merchant_name(t.merchant)
            merchant_transactions[merchant_key].append(t)

    recurring_charges: list[RecurringCharge] = []

    for merchant_key, txns in merchant_transactions.items():
        if len(txns) < min_occurrences:
            continue

        # Sort by date
        txns.sort(key=lambda t: t.date)

        # Check if amounts are similar (within tolerance)
        amounts = [abs(t.amount) for t in txns]
        avg_amount = sum(amounts) / len(amounts)

        similar_amounts = all(
            abs(a - avg_amount) / avg_amount <= amount_tolerance
            for a in amounts
        )

        if not similar_amounts:
            continue

        # Detect frequency
        frequency, confidence = detect_frequency(txns)

        if frequency is None or confidence < 0.5:
            continue

        # Calculate estimated annual cost
        annual_cost = calculate_annual_cost(avg_amount, frequency)

        # Get the original merchant name from most recent transaction
        original_merchant = txns[-1].merchant

        # Get category (most common among transactions)
        category = get_most_common_category(txns)

        recurring_charge = RecurringCharge(
            merchant=original_merchant,
            amount=Decimal(str(round(float(avg_amount), 2))),
            frequency=frequency,
            category=category,
            confidence=confidence,
            first_seen=txns[0].date,
            last_seen=txns[-1].date,
            occurrence_count=len(txns),
            estimated_annual_cost=annual_cost,
        )

        recurring_charges.append(recurring_charge)

    # Sort by annual cost (highest first)
    recurring_charges.sort(key=lambda r: r.estimated_annual_cost, reverse=True)

    return recurring_charges


def normalize_merchant_name(merchant: str) -> str:
    """Normalize merchant name for grouping similar merchants."""
    # Convert to lowercase
    name = merchant.lower()

    # Remove common suffixes/prefixes
    removals = [
        "inc", "llc", "ltd", "corp", "co", "the",
        "*", "#", "www.", ".com", ".net",
    ]
    for r in removals:
        name = name.replace(r, "")

    # Remove numbers (often transaction IDs)
    import re
    name = re.sub(r"\d+", "", name)

    # Remove extra whitespace and special characters
    name = re.sub(r"[^a-z\s]", "", name)
    name = " ".join(name.split())

    return name.strip()


def detect_frequency(transactions: list[Transaction]) -> tuple[Optional[str], float]:
    """
    Detect the frequency of recurring transactions.

    Returns:
        Tuple of (frequency_string, confidence_score)
    """
    if len(transactions) < 2:
        return None, 0.0

    # Calculate gaps between transactions in days
    gaps: list[int] = []
    for i in range(1, len(transactions)):
        gap = (transactions[i].date - transactions[i - 1].date).days
        gaps.append(gap)

    if not gaps:
        return None, 0.0

    avg_gap = sum(gaps) / len(gaps)

    # Frequency detection with tolerance ranges
    frequency_ranges = {
        "weekly": (5, 9),      # 7 days +/- 2
        "biweekly": (12, 16),  # 14 days +/- 2
        "monthly": (26, 34),   # 30 days +/- 4
        "quarterly": (85, 95), # 90 days +/- 5
        "annual": (355, 375),  # 365 days +/- 10
    }

    for freq_name, (min_days, max_days) in frequency_ranges.items():
        if min_days <= avg_gap <= max_days:
            # Calculate confidence based on gap consistency
            gap_variance = sum((g - avg_gap) ** 2 for g in gaps) / len(gaps)
            gap_stddev = gap_variance ** 0.5

            # Lower stddev = higher confidence
            expected_variance = (max_days - min_days) / 2
            confidence = max(0.5, min(0.95, 1 - (gap_stddev / expected_variance) * 0.3))

            return freq_name, confidence

    return None, 0.0


def calculate_annual_cost(amount: Decimal, frequency: str) -> Decimal:
    """Calculate estimated annual cost based on frequency."""
    multipliers = {
        "weekly": 52,
        "biweekly": 26,
        "monthly": 12,
        "quarterly": 4,
        "annual": 1,
    }

    multiplier = multipliers.get(frequency, 12)  # Default to monthly
    return Decimal(str(round(float(amount) * multiplier, 2)))


def get_most_common_category(transactions: list[Transaction]) -> TransactionCategory:
    """Get the most common category among transactions."""
    category_counts: dict[TransactionCategory, int] = defaultdict(int)

    for t in transactions:
        if t.category:
            category_counts[t.category] += 1

    if not category_counts:
        return TransactionCategory.SUBSCRIPTIONS

    return max(category_counts, key=category_counts.get)  # type: ignore
