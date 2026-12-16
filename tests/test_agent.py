from src.agent import process_upload

def test_code_file_becomes_markdown(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = process_upload("hello.py", b"print('hello')", use_ai=False)
    assert result["filename"] == "hello-extracted.md"
    assert "```py" in result["markdown"]
    assert "print('hello')" in result["markdown"]

def test_text_document_becomes_markdown(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = process_upload("invoice.txt", b"Invoice INV-1\nTotal: 100", use_ai=False)
    assert "Invoice INV-1" in result["markdown"]
    assert "Total: 100" in result["markdown"]
