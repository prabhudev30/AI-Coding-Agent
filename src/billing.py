from __future__ import annotations

import re
from pathlib import Path

from src.logging_utils import log_event


def _field(text: str, label: str) -> str:
    match = re.search(
        rf"(?im)^\s*-\s*{re.escape(label)}:\s*(.+?)\s*$",
        text,
    )
    if not match:
        raise ValueError(f"Missing invoice field: {label}")
    return match.group(1).strip()


def _email_field(text: str, label: str) -> str:
    match = re.search(
        rf"(?im)^\s*\*\*{re.escape(label)}:\*\*\s*(.+?)\s*$",
        text,
    )
    if not match:
        raise ValueError(f"Missing email field: {label}")
    return match.group(1).strip()


def _amount(value: str) -> str:
    match = re.search(r"[\d,]+\.\d{2}", value)
    if not match:
        raise ValueError(f"Invalid billing amount: {value}")
    return match.group(0).replace(",", "")


def generate_sample_reports(
    sample_root: str | Path = "sample_data",
    output_root: str | Path = "Files extraction",
) -> list[dict]:
    sample_root = Path(sample_root)
    output_root = Path(output_root)
    customer_dirs = sorted(p for p in sample_root.glob("cust-*") if p.is_dir())

    if len(customer_dirs) != 5:
        raise ValueError(f"Expected exactly 5 customer folders; found {len(customer_dirs)}.")

    output_root.mkdir(parents=True, exist_ok=True)
    results = []

    for folder in customer_dirs:
        email_path = folder / "billing-email.md"
        invoice_path = folder / "invoice.md"

        if not email_path.is_file() or not invoice_path.is_file():
            raise ValueError(f"Incomplete billing records in {folder.name}.")

        email_text = email_path.read_text(encoding="utf-8")
        invoice_text = invoice_path.read_text(encoding="utf-8")

        customer = _field(invoice_text, "Customer")
        customer_id = _field(invoice_text, "Customer ID")
        billing_email = _field(invoice_text, "Billing email")
        invoice_date = _field(invoice_text, "Invoice date")
        due_date = _field(invoice_text, "Due date")
        service = _field(invoice_text, "Service")
        total = _field(invoice_text, "Total due")

        invoice_match = re.search(r"(?im)^# Invoice\s+(\S+)", invoice_text)
        email_invoice_match = re.search(r"(?i)\bINV-\d{4}-\d+\b", email_text)
        email_amount_match = re.search(
            r"(?i)amount due is\s+\*\*[^0-9]*([\d,]+\.\d{2})",
            email_text,
        )
        email_due_match = re.search(
            r"(?i)due date of\s+\*\*(\d{4}-\d{2}-\d{2})",
            email_text,
        )
        email_service_match = re.search(r"(?i)for\s+\*\*([^*]+)\*\*", email_text)

        if not all((invoice_match, email_invoice_match, email_amount_match,
                    email_due_match, email_service_match)):
            raise ValueError(f"Could not validate email/invoice pair for {customer_id}.")

        invoice_id = invoice_match.group(1)
        email_to = _email_field(email_text, "To")
        email_date = _email_field(email_text, "Date")
        email_subject = _email_field(email_text, "Subject")
        sender = _email_field(email_text, "From")

        checks = {
            "invoice number": invoice_id == email_invoice_match.group(0),
            "billing email": billing_email.lower() == email_to.lower(),
            "invoice date": invoice_date == email_date,
            "due date": due_date == email_due_match.group(1),
            "service": service == email_service_match.group(1).strip(),
            "amount": _amount(total) == email_amount_match.group(1).replace(",", ""),
        }
        failed = [name for name, passed in checks.items() if not passed]
        if failed:
            raise ValueError(
                f"Email/invoice mismatch for {customer_id}: {', '.join(failed)}"
            )

        report = f"""# Billing Extraction Report — {customer}

## Customer details
- Customer: {customer}
- Customer ID: {customer_id}
- Billing email: {billing_email}

## Email details
- From: {sender}
- To: {email_to}
- Date: {email_date}
- Subject: {email_subject}

## Invoice details
- Invoice number: {invoice_id}
- Invoice date: {invoice_date}
- Due date: {due_date}
- Service: {service}
- Total due: {total}

## Source records
- Billing email: `{email_path.as_posix()}`
- Invoice: `{invoice_path.as_posix()}`

## Validation
All six email and invoice consistency checks passed.
"""

        output_file = output_root / f"{folder.name}.md"
        output_file.write_text(report, encoding="utf-8")
        log_event("SUCCESS", f"Generated {output_file.as_posix()} for {customer_id}")
        results.append({
            "customer": customer,
            "customer_id": customer_id,
            "filename": output_file.name,
            "path": str(output_file),
            "markdown": report,
        })

    log_event("SUCCESS", f"Completed five-customer billing extraction: {len(results)} reports")
    return results
