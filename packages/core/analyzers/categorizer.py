import re
from typing import Optional

from packages.core.models.transaction import Transaction, TransactionCategory


# Merchant name patterns for automatic categorization
MERCHANT_PATTERNS: dict[re.Pattern, TransactionCategory] = {
    # Groceries
    re.compile(r"whole foods|trader joe|safeway|kroger|publix|aldi|costco|walmart|target", re.I): TransactionCategory.GROCERIES,

    # Dining
    re.compile(r"uber eats|doordash|grubhub|mcdonald|starbucks|chipotle|subway|domino|pizza", re.I): TransactionCategory.DINING,
    re.compile(r"restaurant|cafe|coffee|diner|grill|bistro|bar & grill", re.I): TransactionCategory.DINING,

    # Transportation
    re.compile(r"uber(?! eats)|lyft|taxi|shell|chevron|exxon|bp gas|texaco|mobil|speedway", re.I): TransactionCategory.TRANSPORTATION,

    # Entertainment / Subscriptions
    re.compile(r"netflix|spotify|hulu|disney\+|hbo|youtube|apple music|amazon prime video", re.I): TransactionCategory.SUBSCRIPTIONS,
    re.compile(r"playstation|xbox|steam|nintendo|twitch", re.I): TransactionCategory.ENTERTAINMENT,

    # Utilities
    re.compile(r"electric|power|utility|water|gas company|comcast|verizon|at&t|t-mobile|sprint", re.I): TransactionCategory.UTILITIES,

    # Shopping
    re.compile(r"amazon(?! prime video)|ebay|etsy|best buy|apple store|nike|adidas|zara|h&m", re.I): TransactionCategory.SHOPPING,

    # Healthcare
    re.compile(r"cvs|walgreens|pharmacy|hospital|clinic|doctor|medical|health|dental", re.I): TransactionCategory.HEALTHCARE,

    # Insurance
    re.compile(r"geico|state farm|allstate|progressive|insurance", re.I): TransactionCategory.INSURANCE,

    # Travel
    re.compile(r"airline|united|delta|american air|southwest|marriott|hilton|airbnb|expedia|booking\.com", re.I): TransactionCategory.TRAVEL,

    # Income patterns
    re.compile(r"payroll|direct dep|salary|wage|employer|ach credit", re.I): TransactionCategory.INCOME,

    # Transfer patterns
    re.compile(r"transfer|zelle|venmo|paypal|cash app", re.I): TransactionCategory.TRANSFER,
}


def categorize_transaction(transaction: Transaction) -> TransactionCategory:
    """
    Categorize a transaction based on merchant name and existing category.

    Args:
        transaction: Transaction to categorize

    Returns:
        Best-guess category for the transaction
    """
    # If already has a valid category (not OTHER), use it
    if transaction.category and transaction.category != TransactionCategory.OTHER:
        return transaction.category

    merchant = transaction.merchant.lower()

    # Try pattern matching on merchant name
    for pattern, category in MERCHANT_PATTERNS.items():
        if pattern.search(merchant):
            return category

    # Heuristics based on amount
    if transaction.is_income:
        return TransactionCategory.INCOME

    # Default to OTHER
    return TransactionCategory.OTHER


def categorize_transactions(transactions: list[Transaction]) -> list[Transaction]:
    """
    Categorize a list of transactions, updating their category field.

    Args:
        transactions: List of transactions to categorize

    Returns:
        Same list with categories updated
    """
    for t in transactions:
        if t.category is None or t.category == TransactionCategory.OTHER:
            t.category = categorize_transaction(t)
    return transactions


def get_category_confidence(transaction: Transaction) -> float:
    """
    Get confidence score for a transaction's category assignment.

    Returns:
        Float between 0 and 1 indicating confidence
    """
    # If category came from raw data, higher confidence
    if transaction.raw_category:
        return 0.9

    # Check if merchant pattern matched
    merchant = transaction.merchant.lower()
    for pattern in MERCHANT_PATTERNS:
        if pattern.search(merchant):
            return 0.85

    # Lower confidence for amount-based or default categorization
    return 0.5
