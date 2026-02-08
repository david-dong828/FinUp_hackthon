import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional

from packages.core.models.transaction import Transaction, TransactionCategory


# Common date formats to try
DATE_FORMATS = [
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%m-%d-%Y",
]


def parse_date(date_str: str) -> datetime:
    """Parse a date string trying multiple formats."""
    date_str = date_str.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unable to parse date: {date_str}")


def parse_amount(amount_str: str) -> Decimal:
    """Parse an amount string, handling various formats."""
    # Remove currency symbols, spaces, and handle parentheses for negatives
    amount_str = amount_str.strip()
    amount_str = amount_str.replace("$", "").replace(",", "").replace(" ", "")

    # Handle parentheses notation for negative numbers: (100.00) -> -100.00
    if amount_str.startswith("(") and amount_str.endswith(")"):
        amount_str = "-" + amount_str[1:-1]

    try:
        return Decimal(amount_str)
    except InvalidOperation:
        raise ValueError(f"Unable to parse amount: {amount_str}")


def normalize_category(raw_category: Optional[str]) -> Optional[TransactionCategory]:
    """Map raw category strings to TransactionCategory enum."""
    if not raw_category:
        return None

    raw = raw_category.lower().strip()

    # Category mappings
    mappings: dict[str, TransactionCategory] = {
        # Housing
        "housing": TransactionCategory.HOUSING,
        "rent": TransactionCategory.HOUSING,
        "mortgage": TransactionCategory.HOUSING,

        # Utilities
        "utilities": TransactionCategory.UTILITIES,
        "utility": TransactionCategory.UTILITIES,
        "electric": TransactionCategory.UTILITIES,
        "gas": TransactionCategory.UTILITIES,
        "water": TransactionCategory.UTILITIES,
        "internet": TransactionCategory.UTILITIES,
        "phone": TransactionCategory.UTILITIES,

        # Groceries
        "groceries": TransactionCategory.GROCERIES,
        "grocery": TransactionCategory.GROCERIES,
        "supermarket": TransactionCategory.GROCERIES,
        "food & drink": TransactionCategory.GROCERIES,

        # Dining
        "dining": TransactionCategory.DINING,
        "restaurants": TransactionCategory.DINING,
        "restaurant": TransactionCategory.DINING,
        "food delivery": TransactionCategory.DINING,
        "fast food": TransactionCategory.DINING,

        # Transportation
        "transportation": TransactionCategory.TRANSPORTATION,
        "transport": TransactionCategory.TRANSPORTATION,
        "gas station": TransactionCategory.TRANSPORTATION,
        "fuel": TransactionCategory.TRANSPORTATION,
        "uber": TransactionCategory.TRANSPORTATION,
        "lyft": TransactionCategory.TRANSPORTATION,
        "parking": TransactionCategory.TRANSPORTATION,
        "auto": TransactionCategory.TRANSPORTATION,

        # Entertainment
        "entertainment": TransactionCategory.ENTERTAINMENT,
        "movies": TransactionCategory.ENTERTAINMENT,
        "streaming": TransactionCategory.ENTERTAINMENT,
        "games": TransactionCategory.ENTERTAINMENT,

        # Shopping
        "shopping": TransactionCategory.SHOPPING,
        "retail": TransactionCategory.SHOPPING,
        "clothing": TransactionCategory.SHOPPING,
        "electronics": TransactionCategory.SHOPPING,
        "amazon": TransactionCategory.SHOPPING,

        # Healthcare
        "healthcare": TransactionCategory.HEALTHCARE,
        "health": TransactionCategory.HEALTHCARE,
        "medical": TransactionCategory.HEALTHCARE,
        "pharmacy": TransactionCategory.HEALTHCARE,
        "doctor": TransactionCategory.HEALTHCARE,

        # Subscriptions
        "subscriptions": TransactionCategory.SUBSCRIPTIONS,
        "subscription": TransactionCategory.SUBSCRIPTIONS,

        # Income
        "income": TransactionCategory.INCOME,
        "salary": TransactionCategory.INCOME,
        "payroll": TransactionCategory.INCOME,
        "direct deposit": TransactionCategory.INCOME,

        # Transfer
        "transfer": TransactionCategory.TRANSFER,
        "transfers": TransactionCategory.TRANSFER,

        # Insurance
        "insurance": TransactionCategory.INSURANCE,

        # Travel
        "travel": TransactionCategory.TRAVEL,
        "flights": TransactionCategory.TRAVEL,
        "hotels": TransactionCategory.TRAVEL,
        "vacation": TransactionCategory.TRAVEL,

        # Education
        "education": TransactionCategory.EDUCATION,
        "tuition": TransactionCategory.EDUCATION,
        "books": TransactionCategory.EDUCATION,

        # Personal care
        "personal care": TransactionCategory.PERSONAL_CARE,
        "personal": TransactionCategory.PERSONAL_CARE,
        "beauty": TransactionCategory.PERSONAL_CARE,
    }

    # Check exact matches first
    if raw in mappings:
        return mappings[raw]

    # Check partial matches
    for key, category in mappings.items():
        if key in raw or raw in key:
            return category

    return TransactionCategory.OTHER


def detect_column_names(headers: list[str]) -> dict[str, str]:
    """Detect which columns contain date, amount, merchant, etc."""
    headers_lower = [h.lower().strip() for h in headers]

    column_map: dict[str, str] = {}

    # Date column detection
    date_keywords = ["date", "transaction date", "trans date", "posted"]
    for keyword in date_keywords:
        for i, h in enumerate(headers_lower):
            if keyword in h:
                column_map["date"] = headers[i]
                break
        if "date" in column_map:
            break

    # Amount column detection
    amount_keywords = ["amount", "transaction amount", "debit", "credit", "value"]
    for keyword in amount_keywords:
        for i, h in enumerate(headers_lower):
            if keyword in h:
                column_map["amount"] = headers[i]
                break
        if "amount" in column_map:
            break

    # Merchant/description column detection
    merchant_keywords = ["merchant", "description", "name", "payee", "vendor", "memo"]
    for keyword in merchant_keywords:
        for i, h in enumerate(headers_lower):
            if keyword in h:
                column_map["merchant"] = headers[i]
                break
        if "merchant" in column_map:
            break

    # Category column detection
    category_keywords = ["category", "type", "classification"]
    for keyword in category_keywords:
        for i, h in enumerate(headers_lower):
            if keyword in h:
                column_map["category"] = headers[i]
                break
        if "category" in column_map:
            break

    return column_map


def parse_transactions_from_content(
    content: str,
    date_col: Optional[str] = None,
    amount_col: Optional[str] = None,
    merchant_col: Optional[str] = None,
    category_col: Optional[str] = None,
) -> list[Transaction]:
    """
    Parse transactions from CSV content string.

    Args:
        content: CSV content as a string
        date_col: Name of the date column (auto-detected if not provided)
        amount_col: Name of the amount column (auto-detected if not provided)
        merchant_col: Name of the merchant/description column (auto-detected if not provided)
        category_col: Name of the category column (auto-detected if not provided)

    Returns:
        List of Transaction objects
    """
    import io

    transactions: list[Transaction] = []

    # Handle BOM if present
    if content.startswith('\ufeff'):
        content = content[1:]

    reader = csv.DictReader(io.StringIO(content))

    if reader.fieldnames is None:
        raise ValueError("CSV content has no headers")

    # Auto-detect columns if not specified
    column_map = detect_column_names(list(reader.fieldnames))

    date_col = date_col or column_map.get("date")
    amount_col = amount_col or column_map.get("amount")
    merchant_col = merchant_col or column_map.get("merchant")
    category_col = category_col or column_map.get("category")

    if not date_col:
        raise ValueError("Could not detect date column")
    if not amount_col:
        raise ValueError("Could not detect amount column")
    if not merchant_col:
        raise ValueError("Could not detect merchant column")

    for row_num, row in enumerate(reader, start=2):
        try:
            date_val = parse_date(row[date_col])
            amount_val = parse_amount(row[amount_col])
            merchant_val = row[merchant_col].strip()

            raw_category = row.get(category_col, "") if category_col else None
            category = normalize_category(raw_category)

            transaction = Transaction(
                date=date_val.date(),
                amount=amount_val,
                merchant=merchant_val,
                description=row.get("description", merchant_val),
                category=category,
                raw_category=raw_category if raw_category else None,
            )
            transactions.append(transaction)

        except (ValueError, KeyError) as e:
            # Skip invalid rows
            continue

    # Sort by date
    transactions.sort(key=lambda t: t.date)

    return transactions


def parse_transactions(
    csv_path: str | Path,
    date_col: Optional[str] = None,
    amount_col: Optional[str] = None,
    merchant_col: Optional[str] = None,
    category_col: Optional[str] = None,
) -> list[Transaction]:
    """
    Parse transactions from a CSV file.

    Args:
        csv_path: Path to the CSV file
        date_col: Name of the date column (auto-detected if not provided)
        amount_col: Name of the amount column (auto-detected if not provided)
        merchant_col: Name of the merchant/description column (auto-detected if not provided)
        category_col: Name of the category column (auto-detected if not provided)

    Returns:
        List of Transaction objects
    """
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    transactions: list[Transaction] = []

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        if reader.fieldnames is None:
            raise ValueError("CSV file has no headers")

        # Auto-detect columns if not specified
        column_map = detect_column_names(list(reader.fieldnames))

        date_col = date_col or column_map.get("date")
        amount_col = amount_col or column_map.get("amount")
        merchant_col = merchant_col or column_map.get("merchant")
        category_col = category_col or column_map.get("category")

        if not date_col:
            raise ValueError("Could not detect date column")
        if not amount_col:
            raise ValueError("Could not detect amount column")
        if not merchant_col:
            raise ValueError("Could not detect merchant column")

        for row_num, row in enumerate(reader, start=2):  # Start at 2 (1 for header)
            try:
                date_val = parse_date(row[date_col])
                amount_val = parse_amount(row[amount_col])
                merchant_val = row[merchant_col].strip()

                raw_category = row.get(category_col, "") if category_col else None
                category = normalize_category(raw_category)

                transaction = Transaction(
                    date=date_val.date(),
                    amount=amount_val,
                    merchant=merchant_val,
                    description=row.get("description", merchant_val),
                    category=category,
                    raw_category=raw_category if raw_category else None,
                )
                transactions.append(transaction)

            except (ValueError, KeyError) as e:
                # Log warning but continue processing
                print(f"Warning: Skipping row {row_num}: {e}")
                continue

    # Sort by date
    transactions.sort(key=lambda t: t.date)

    return transactions
