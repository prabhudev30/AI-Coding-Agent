from pathlib import Path

from src.billing_uploads import (
    invoices_to_csv,
    process_invoice_batch,
)


def make_invoice(customer, number, amount="1250.00"):
    return (
        f"Customer: {customer}\n"
        f"Invoice Number: {number}\n"
        "Invoice Date: 2026-12-01\n"
        "Due Date: 2026-12-31\n"
        f"Total Due: INR {amount}\n"
    ).encode("utf-8")


def test_batch_processes_valid_invoices_and_keeps_failures_separate(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    uploads = [
        ("one.txt", make_invoice("Alpha", "INV-101")),
        ("invalid.txt", b"not a valid invoice"),
        ("two.txt", make_invoice("Beta", "INV-102", "2500.00")),
    ]

    outcome = process_invoice_batch(uploads, tmp_path / "reports")

    assert len(outcome["results"]) == 2
    assert len(outcome["errors"]) == 1
    assert outcome["errors"][0]["filename"] == "invalid.txt"
    assert len(list((tmp_path / "reports").glob("*.md"))) == 2
    assert {r["invoice_number"] for r in outcome["results"]} == {
        "INV-101", "INV-102"
    }


def test_batch_does_not_overwrite_existing_invoice_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "reports"
    first = process_invoice_batch(
        [("one.txt", make_invoice("Alpha", "INV-101"))], output
    )
    original_report = Path(first["results"][0]["path"]).read_text(encoding="utf-8")

    second = process_invoice_batch(
        [("again.txt", make_invoice("Alpha", "INV-101"))], output
    )

    assert len(second["results"]) == 0
    assert len(second["already_processed"]) == 1
    assert second["errors"] == []
    assert Path(first["results"][0]["path"]).read_text(encoding="utf-8") == original_report
    assert len(list(output.glob("*.md"))) == 1


def test_csv_contains_structured_invoice_rows():
    csv_text = invoices_to_csv([
        {
            "customer": "Alpha",
            "customer_id": "C-1",
            "email": "alpha@example.com",
            "invoice_number": "INV-101",
            "invoice_date": "2026-12-01",
            "due_date": "2026-12-31",
            "amount": "1250.00",
            "currency": "INR",
            "source": "one.txt",
        }
    ])

    assert "customer,customer_id,email,invoice_number" in csv_text
    assert "Alpha,C-1,alpha@example.com,INV-101" in csv_text
    assert "1250.00,INR,one.txt" in csv_text
