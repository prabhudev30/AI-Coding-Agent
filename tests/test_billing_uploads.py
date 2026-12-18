from pathlib import Path

import pytest

from src.billing_uploads import process_invoice_upload, process_invoice_batch


def invoice(customer, number, amount="1250.00"):
    return (
        f"Customer: {customer}\n"
        f"Invoice Number: {number}\n"
        "Invoice Date: 2026-12-01\n"
        "Due Date: 2026-12-31\n"
        f"Total Due: INR {amount}\n"
    ).encode("utf-8")


def test_five_customers_processed_one_at_a_time_and_accumulated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "Files extraction"

    results = []
    for i in range(1, 6):
        result = process_invoice_upload(
            f"customer-{i}.txt",
            invoice(f"Customer {i}", f"INV-{i:04d}"),
            output,
        )
        results.append(result)

    assert len(results) == 5
    assert len(list(output.glob("*.md"))) == 5
    assert len({item["invoice_number"] for item in results}) == 5

    logs = (tmp_path / "Logs.md").read_text(encoding="utf-8")
    for i in range(1, 6):
        assert f"Customer {i}" in logs
        assert f"INV-{i:04d}" in logs

    assert logs.count("| SUCCESS |") == 5


def test_each_upload_creates_its_own_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "reports"

    first = process_invoice_upload("one.txt", invoice("Alpha", "INV-1"), output)
    second = process_invoice_upload("two.txt", invoice("Beta", "INV-2"), output)

    assert Path(first["path"]).is_file()
    assert Path(second["path"]).is_file()
    assert first["path"] != second["path"]
    assert len(list(output.glob("*.md"))) == 2


def test_invalid_invoice_logs_failure_without_removing_previous_report(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "reports"

    first = process_invoice_upload("one.txt", invoice("Alpha", "INV-1"), output)

    with pytest.raises(ValueError, match="Invoice Number"):
        process_invoice_upload(
            "bad.txt",
            b"Customer: Missing Number\nInvoice Date: 2026-12-01\n",
            output,
        )

    assert Path(first["path"]).is_file()
    logs = (tmp_path / "Logs.md").read_text(encoding="utf-8")
    assert "Alpha" in logs
    assert "bad.txt" in logs
    assert logs.count("| SUCCESS |") == 1
    assert logs.count("| ERROR |") == 1


def test_rejects_zero_invoice_total_and_logs_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ValueError, match="greater than zero"):
        process_invoice_upload(
            "zero.txt", invoice("Zero Customer", "INV-0", "0.00"),
            tmp_path / "reports",
        )

    logs = (tmp_path / "Logs.md").read_text(encoding="utf-8")
    assert "| ERROR |" in logs


def test_duplicate_invoice_cannot_overwrite_existing_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "reports"

    first = process_invoice_upload("one.txt", invoice("Alpha", "INV-1"), output)

    with pytest.raises(FileExistsError, match="already exists"):
        process_invoice_upload("again.txt", invoice("Alpha", "INV-1"), output)

    assert Path(first["path"]).is_file()
    assert len(list(output.glob("*.md"))) == 1
    logs = (tmp_path / "Logs.md").read_text(encoding="utf-8")
    assert logs.count("| SUCCESS |") == 1
    assert logs.count("| ERROR |") == 1


def test_batch_classifies_existing_report_without_overwriting(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "reports"
    original = process_invoice_upload(
        "original.txt", invoice("Alpha", "INV-1", "1250.00"), output
    )
    original_path = Path(original["path"])
    original_content = original_path.read_text(encoding="utf-8")

    outcome = process_invoice_batch(
        [("duplicate.txt", invoice("Alpha", "INV-1", "9999.00"))],
        output,
    )

    assert outcome["results"] == []
    assert len(outcome["already_processed"]) == 1
    assert outcome["errors"] == []
    assert original_path.read_text(encoding="utf-8") == original_content
    assert len(list(output.glob("*.md"))) == 1


def test_batch_classifies_repeated_invoice_within_same_batch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "reports"
    data = invoice("Alpha", "INV-1", "1250.00")

    outcome = process_invoice_batch(
        [("first.txt", data), ("second.txt", data)],
        output,
    )

    assert len(outcome["results"]) == 1
    assert len(outcome["already_processed"]) == 1
    assert outcome["errors"] == []
    assert len(list(output.glob("*.md"))) == 1


def test_rejects_invalid_calendar_date(tmp_path):
    data = invoice("Date Customer", "INV-DATE").replace(
        b"2026-12-01", b"2026-02-30"
    )
    with pytest.raises(ValueError, match="Invalid invoice date"):
        process_invoice_upload("bad-date.txt", data, tmp_path / "reports")


def test_rejects_due_date_before_invoice_date(tmp_path):
    data = invoice("Date Customer", "INV-ORDER").replace(
        b"2026-12-31", b"2026-11-30"
    )
    with pytest.raises(ValueError, match="earlier than invoice date"):
        process_invoice_upload("wrong-order.txt", data, tmp_path / "reports")


def test_failed_invoice_does_not_block_valid_duplicate_in_batch(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    invalid = invoice("Alpha", "INV-RETRY").replace(
        b"2026-12-01", b"2026-02-30"
    )
    valid = invoice("Alpha", "INV-RETRY")

    outcome = process_invoice_batch(
        [("invalid.txt", invalid), ("valid.txt", valid)],
        tmp_path / "reports",
    )

    assert len(outcome["errors"]) == 1
    assert len(outcome["results"]) == 1
    assert outcome["already_processed"] == []
