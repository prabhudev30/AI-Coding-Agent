from pathlib import Path
import shutil

import pytest

from src.billing import generate_sample_reports

SAMPLE_ROOT = Path(__file__).resolve().parents[1] / "sample_data"


def test_generates_five_individual_customer_reports(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    results = generate_sample_reports(
        sample_root=SAMPLE_ROOT,
        output_root=tmp_path / "Files extraction",
    )

    assert len(results) == 5
    assert len(list((tmp_path / "Files extraction").glob("*.md"))) == 5

    for result in results:
        report = Path(result["path"])
        assert report.is_file()
        assert "All six email and invoice consistency checks passed." in report.read_text(encoding="utf-8")

    assert (tmp_path / "Logs.md").is_file()


def test_rejects_missing_invoice_without_creating_reports(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sample_copy = tmp_path / "sample_data"
    shutil.copytree(SAMPLE_ROOT, sample_copy)

    (sample_copy / "cust-1001" / "invoice.md").unlink()

    with pytest.raises(ValueError, match="Incomplete billing records"):
        generate_sample_reports(sample_copy, tmp_path / "Files extraction")

    assert not list((tmp_path / "Files extraction").glob("*.md"))


def test_rejects_mismatched_email_amount(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sample_copy = tmp_path / "sample_data"
    shutil.copytree(SAMPLE_ROOT, sample_copy)

    email_file = sample_copy / "cust-1001" / "billing-email.md"
    content = email_file.read_text(encoding="utf-8")
    content = content.replace("4,500.00", "9,999.00")
    email_file.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match="mismatch"):
        generate_sample_reports(sample_copy, tmp_path / "Files extraction")

    assert not list((tmp_path / "Files extraction").glob("*.md"))
