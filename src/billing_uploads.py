from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from src.extractors import extract_text
from src.logging_utils import log_event


def _field(text: str, labels: tuple[str, ...], required: bool = True) -> str:
    alternatives = "|".join(re.escape(label) for label in labels)
    pattern = (
        rf"(?im)^\s*(?:[-*]\s*)?(?:\*\*)?"
        rf"(?:{alternatives})"
        rf"(?:\*\*)?\s*[:#-]\s*(.+?)\s*$"
    )
    match = re.search(pattern, text)
    if not match:
        if required:
            raise ValueError(f"Missing required invoice field: {labels[0]}")
        return ""
    value = match.group(1).strip().strip("*").strip()
    if not value:
        raise ValueError(f"Empty invoice field: {labels[0]}")
    return value


def _validate_date(value: str, field_name: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"Invalid {field_name}: {value}. Use YYYY-MM-DD."
        ) from exc


def _amount(value: str) -> str:

    match = re.search(r"(\d[\d,]*(?:\.\d{1,2})?)", value)
    if not match:
        raise ValueError(f"Invalid invoice amount: {value}")
    try:
        amount = float(match.group(1).replace(",", ""))
    except ValueError as exc:
        raise ValueError(f"Invalid invoice amount: {value}") from exc
    if amount <= 0:
        raise ValueError("Invoice amount must be greater than zero.")
    return f"{amount:.2f}"


def _safe_part(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-")[:45] or "invoice"


def process_invoice_upload(
    filename: str,
    data: bytes,
    output_root: str | Path = "Files extraction",
) -> dict:
    """Process one invoice, write its own report and append one log entry."""
    try:
        if not filename or not filename.strip():
            raise ValueError("Uploaded document must have a filename.")
        if not data:
            raise ValueError("Uploaded document is empty.")

        text, source_kind = extract_text(filename, data)
        if not text.strip():
            raise ValueError("No selectable text was extracted. Scanned PDFs require OCR.")

        customer = _field(text, ("Customer Name", "Customer", "Bill To"))
        invoice_number = _field(
            text, ("Invoice Number", "Invoice No.", "Invoice No", "Invoice #")
        )
        invoice_date = _field(text, ("Invoice Date", "Date"))
        due_date = _field(text, ("Due Date", "Payment Due Date"))
        parsed_invoice_date = _validate_date(invoice_date, "invoice date")
        parsed_due_date = _validate_date(due_date, "due date")
        if parsed_due_date < parsed_invoice_date:
            raise ValueError("Due date cannot be earlier than invoice date.")

        raw_amount = _field(
            text, ("Total Amount", "Total Due", "Amount Due", "Grand Total", "Total")
        )
        amount = _amount(raw_amount)

        customer_id = _field(
            text, ("Customer ID", "Client ID", "Account Number"), required=False
        )
        email = _field(
            text, ("Billing Email", "Customer Email", "Email"), required=False
        )
        currency = (
            "INR" if re.search(r"(?i)(₹|\bINR\b|\bRs\.?)", text)
            else "Unspecified"
        )

        report = f"""# Billing Extraction Report — {customer}

## Customer details
- Customer: {customer}
- Customer ID: {customer_id or "Not supplied"}
- Billing email: {email or "Not supplied"}

## Invoice details
- Invoice number: {invoice_number}
- Invoice date: {invoice_date}
- Due date: {due_date}
- Total due: {amount}
- Currency: {currency}

## Source document
- Filename: {filename}
- Extracted format: {source_kind}

## Validation
- Customer name: PASS
- Invoice number: PASS
- Invoice date: PASS
- Due date: PASS
- Positive numeric total: PASS

All required invoice fields were extracted and validated.
"""

        output = Path(output_root)
        output.mkdir(parents=True, exist_ok=True)
        report_name = (
            f"{_safe_part(customer)}-{_safe_part(invoice_number)}-billing-report.md"
        )
        path = output / report_name

        # Never overwrite a previous customer's report.
        if path.exists():
            raise FileExistsError(
                f"Report already exists for invoice {invoice_number}: {path}"
            )

        path.write_text(report, encoding="utf-8")

        log_event(
            "SUCCESS",
            f"Invoice processed individually | Customer: {customer} | "
            f"Invoice: {invoice_number} | Amount: {currency} {amount} | "
            f"Source: {filename} | Report: {path.as_posix()}",
        )

        return {
            "customer": customer,
            "customer_id": customer_id,
            "email": email,
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "due_date": due_date,
            "amount": amount,
            "currency": currency,
            "filename": report_name,
            "source": filename,
            "markdown": report,
            "path": str(path),
        }

    except Exception as exc:
        log_event(
            "ERROR",
            f"Individual invoice processing failed | File: {filename or 'Unknown'} | "
            f"{type(exc).__name__}: {exc}",
        )
        raise

def process_invoice_batch(
    uploads,
    output_root: str | Path = "Files extraction",
) -> dict:
    """Process invoices independently and classify previously processed invoices."""
    results = []
    already_processed = []
    errors = []
    seen = set()

    for item in uploads:
        filename = "Unknown"
        try:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError("Each upload must contain a filename and file bytes.")

            filename, data = item

            if not isinstance(filename, str) or not filename.strip():
                raise ValueError("Uploaded document must have a filename.")

            text, _ = extract_text(filename, data)
            if not text.strip():
                raise ValueError("No selectable text was extracted. Scanned PDFs require OCR.")

            customer = _field(text, ("Customer Name", "Customer", "Bill To"))
            invoice_number = _field(
                text, ("Invoice Number", "Invoice No.", "Invoice No", "Invoice #")
            )

            duplicate_key = (
                customer.casefold().strip(),
                invoice_number.casefold().strip(),
            )

            if duplicate_key in seen:
                already_processed.append({
                    "filename": filename,
                    "customer": customer,
                    "invoice_number": invoice_number,
                    "reason": "Duplicate customer and invoice number in this batch.",
                })
                continue

            try:
                result = process_invoice_upload(filename, data, output_root)
                results.append(result)
                seen.add(duplicate_key)
            except FileExistsError as exc:
                already_processed.append({
                    "filename": filename,
                    "customer": customer,
                    "invoice_number": invoice_number,
                    "reason": str(exc),
                })

        except Exception as exc:
            errors.append({
                "filename": filename,
                "error": f"{type(exc).__name__}: {exc}",
            })

    log_event(
        "SUCCESS" if not errors else "WARNING",
        f"Invoice batch finished | Successful: {len(results)} | "
        f"Already processed: {len(already_processed)} | Failed: {len(errors)}",
    )

    return {
        "results": results,
        "already_processed": already_processed,
        "errors": errors,
    }

def invoices_to_csv(results: list[dict]) -> str:
    """Return structured invoice results as UTF-8-compatible CSV text."""
    import csv
    from io import StringIO

    columns = [
        "customer", "customer_id", "email", "invoice_number",
        "invoice_date", "due_date", "amount", "currency", "source",
    ]
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for result in results:
        writer.writerow({key: result.get(key, "") for key in columns})
    return output.getvalue()
