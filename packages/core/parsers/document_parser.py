"""Document parser for extracting transaction data from PDFs and images.

Uses PyMuPDF for PDF text extraction and OpenAI Vision API for OCR on images
and PDFs that require visual interpretation.
"""

import base64
import io
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional

from packages.core.models.transaction import Transaction, TransactionCategory


@dataclass
class ParsedDocument:
    """Result of parsing a document."""
    transactions: list[Transaction]
    raw_text: str
    source_type: str  # 'pdf', 'image'
    pages_processed: int
    extraction_method: str  # 'text', 'ocr', 'vision'


def extract_text_from_pdf(content: bytes) -> tuple[str, int]:
    """
    Extract text from PDF using PyMuPDF.

    Args:
        content: PDF file content as bytes

    Returns:
        Tuple of (extracted_text, page_count)
    """
    import fitz  # PyMuPDF

    doc = fitz.open(stream=content, filetype="pdf")
    text_parts = []

    for page in doc:
        text_parts.append(page.get_text())

    page_count = len(doc)
    doc.close()

    return "\n".join(text_parts), page_count


def image_to_base64(content: bytes, mime_type: str) -> str:
    """Convert image bytes to base64 data URL."""
    b64 = base64.b64encode(content).decode("utf-8")
    return f"data:{mime_type};base64,{b64}"


def pdf_page_to_image(content: bytes, page_num: int = 0, dpi: int = 150) -> bytes:
    """
    Convert a PDF page to an image.

    Args:
        content: PDF file content as bytes
        page_num: Page number to convert (0-indexed)
        dpi: Resolution for rendering

    Returns:
        PNG image as bytes
    """
    import fitz  # PyMuPDF

    doc = fitz.open(stream=content, filetype="pdf")
    page = doc[page_num]

    # Render page to pixmap
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat)

    # Convert to PNG bytes
    img_bytes = pix.tobytes("png")
    doc.close()

    return img_bytes


async def extract_transactions_with_vision(
    content: bytes,
    file_type: str,
    llm_provider,
) -> tuple[list[Transaction], str]:
    """
    Use OpenAI Vision API to extract transactions from an image or PDF.

    Args:
        content: File content as bytes
        file_type: 'pdf' or image type ('png', 'jpg', etc.)
        llm_provider: LLM provider instance with vision capability

    Returns:
        Tuple of (transactions, raw_extracted_text)
    """
    from packages.llm.provider import Message

    # Prepare image(s) for vision API
    images = []

    if file_type == "pdf":
        # Convert PDF pages to images
        import fitz
        doc = fitz.open(stream=content, filetype="pdf")
        max_pages = min(len(doc), 5)  # Limit to first 5 pages

        for i in range(max_pages):
            img_bytes = pdf_page_to_image(content, i)
            images.append(image_to_base64(img_bytes, "image/png"))

        doc.close()
    else:
        # Single image
        mime_type = f"image/{file_type}"
        if file_type in ["jpg", "jpeg"]:
            mime_type = "image/jpeg"
        images.append(image_to_base64(content, mime_type))

    # Build prompt for transaction extraction
    extraction_prompt = """Analyze this bank statement or financial document image and extract all transactions.

For each transaction, extract:
- Date (in YYYY-MM-DD format)
- Description/Merchant name
- Amount (positive for income/deposits, negative for expenses/withdrawals)
- Category if visible (e.g., groceries, utilities, entertainment)

Return the data in this exact CSV format:
date,description,amount,category

Example:
2024-01-15,Amazon Purchase,-45.99,shopping
2024-01-14,Payroll Deposit,2500.00,income
2024-01-13,Starbucks,-5.75,food

IMPORTANT:
- Use negative amounts for expenses/withdrawals
- Use positive amounts for deposits/income
- If you can't determine the exact category, make a reasonable guess
- Extract ALL visible transactions
- Only return the CSV data, no other text"""

    # Build message with images
    content_parts = [{"type": "text", "text": extraction_prompt}]
    for img_data in images:
        content_parts.append({
            "type": "image_url",
            "image_url": {"url": img_data}
        })

    # Call vision API
    messages = [Message(role="user", content=content_parts)]

    try:
        response = await llm_provider.complete_with_vision(messages)
        raw_text = response.content

        # Parse the CSV response
        transactions = parse_csv_from_text(raw_text)
        return transactions, raw_text

    except Exception as e:
        # If vision API fails, return empty
        return [], f"Vision extraction failed: {str(e)}"


def parse_csv_from_text(text: str) -> list[Transaction]:
    """
    Parse CSV-formatted transaction data from text.

    Args:
        text: Text containing CSV data

    Returns:
        List of Transaction objects
    """
    transactions = []

    # Find CSV-like lines
    lines = text.strip().split("\n")

    for line in lines:
        line = line.strip()
        if not line or line.lower().startswith("date,"):
            continue

        # Try to parse as CSV
        parts = line.split(",")
        if len(parts) >= 3:
            try:
                # Parse date
                date_str = parts[0].strip()
                date = None
                for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"]:
                    try:
                        date = datetime.strptime(date_str, fmt).date()
                        break
                    except ValueError:
                        continue

                if not date:
                    continue

                # Parse description
                description = parts[1].strip()

                # Parse amount
                amount_str = parts[2].strip().replace("$", "").replace(",", "")
                amount = Decimal(amount_str)

                # Parse category
                category = parts[3].strip() if len(parts) > 3 else None

                # Map category string to enum if possible
                category_enum = None
                if category:
                    try:
                        category_enum = TransactionCategory(category.lower())
                    except ValueError:
                        pass

                transactions.append(Transaction(
                    date=date,
                    amount=amount,  # Keep sign: negative for expenses
                    merchant=description,
                    category=category_enum,
                ))

            except (ValueError, IndexError):
                continue

    return transactions


async def parse_document(
    content: bytes,
    filename: str,
    llm_provider=None,
) -> ParsedDocument:
    """
    Parse a document (PDF or image) and extract transactions.

    Args:
        content: File content as bytes
        filename: Original filename (used to determine type)
        llm_provider: Optional LLM provider for vision-based extraction

    Returns:
        ParsedDocument with extracted transactions
    """
    filename_lower = filename.lower()

    # Determine file type
    if filename_lower.endswith(".pdf"):
        file_type = "pdf"
    elif filename_lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
        file_type = filename_lower.split(".")[-1]
        if file_type == "jpg":
            file_type = "jpeg"
    else:
        raise ValueError(f"Unsupported file type: {filename}")

    transactions = []
    raw_text = ""
    extraction_method = "text"
    pages_processed = 1

    if file_type == "pdf":
        # Try text extraction first
        raw_text, pages_processed = extract_text_from_pdf(content)

        # Check if we got meaningful text
        if len(raw_text.strip()) > 100:
            # Try to parse transactions from text
            transactions = parse_transactions_from_text(raw_text)
            extraction_method = "text"

        # If text extraction didn't work well, use vision
        if not transactions and llm_provider:
            transactions, raw_text = await extract_transactions_with_vision(
                content, "pdf", llm_provider
            )
            extraction_method = "vision"

    else:
        # Image files - use vision API
        if llm_provider:
            transactions, raw_text = await extract_transactions_with_vision(
                content, file_type, llm_provider
            )
            extraction_method = "vision"
        else:
            raise ValueError("Vision-capable LLM provider required for image processing")

    return ParsedDocument(
        transactions=transactions,
        raw_text=raw_text,
        source_type=file_type if file_type != "jpeg" else "image",
        pages_processed=pages_processed,
        extraction_method=extraction_method,
    )


def parse_transactions_from_text(text: str) -> list[Transaction]:
    """
    Parse transactions from raw text extracted from a document.

    Uses pattern matching to find transaction-like entries.

    Args:
        text: Raw text from document

    Returns:
        List of Transaction objects
    """
    transactions = []

    # Common patterns for bank statements
    # Pattern: date, description, amount
    patterns = [
        # MM/DD/YYYY or MM/DD/YY format
        r"(\d{1,2}/\d{1,2}/\d{2,4})\s+(.+?)\s+(-?\$?[\d,]+\.?\d*)",
        # YYYY-MM-DD format
        r"(\d{4}-\d{2}-\d{2})\s+(.+?)\s+(-?\$?[\d,]+\.?\d*)",
        # DD MMM YYYY format
        r"(\d{1,2}\s+\w{3}\s+\d{4})\s+(.+?)\s+(-?\$?[\d,]+\.?\d*)",
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text, re.MULTILINE)

        for match in matches:
            try:
                date_str, description, amount_str = match

                # Parse date
                date = None
                for fmt in ["%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d", "%d %b %Y"]:
                    try:
                        date = datetime.strptime(date_str.strip(), fmt).date()
                        break
                    except ValueError:
                        continue

                if not date:
                    continue

                # Parse amount
                amount_str = amount_str.strip().replace("$", "").replace(",", "")
                amount = Decimal(amount_str)

                transactions.append(Transaction(
                    date=date,
                    amount=amount,  # Keep sign: negative for expenses
                    merchant=description.strip(),
                    category=None,
                ))

            except (ValueError, IndexError):
                continue

    return transactions
