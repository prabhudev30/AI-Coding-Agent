from __future__ import annotations

import email
from email import policy
from io import BytesIO
from pathlib import Path
from typing import Any

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".json", ".yaml",
    ".yml", ".sql", ".java", ".c", ".cpp", ".h", ".hpp", ".go", ".rs",
    ".php", ".rb", ".sh", ".bat", ".ps1", ".xml", ".toml", ".ini"
}
TEXT_EXTENSIONS = CODE_EXTENSIONS | {".txt", ".md"}

def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    ext = Path(filename).suffix.lower()
    if ext in TEXT_EXTENSIONS:
        return data.decode("utf-8-sig", errors="replace"), "text"
    if ext == ".eml":
        msg = email.message_from_bytes(data, policy=policy.default)
        body_parts = []
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    try:
                        body_parts.append(part.get_content())
                    except Exception:
                        pass
        else:
            try:
                body_parts.append(msg.get_content())
            except Exception:
                body_parts.append(data.decode("utf-8", errors="replace"))
        headers = [
            f"From: {msg.get('From', '')}",
            f"To: {msg.get('To', '')}",
            f"Date: {msg.get('Date', '')}",
            f"Subject: {msg.get('Subject', '')}",
        ]
        return "\n".join(headers) + "\n\n" + "\n\n".join(str(x) for x in body_parts), "email"
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("Install pypdf to extract PDF files.") from exc
        reader = PdfReader(BytesIO(data))
        pages = []
        for i, page in enumerate(reader.pages, start=1):
            pages.append(f"## Page {i}\n\n{page.extract_text() or '[No selectable text found on this page.]'}")
        return "\n\n".join(pages), "pdf"
    if ext == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("Install python-docx to extract DOCX files.") from exc
        doc = Document(BytesIO(data))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        for table_index, table in enumerate(doc.tables, start=1):
            paragraphs.append(f"\nTable {table_index}:")
            for row in table.rows:
                paragraphs.append(" | ".join(cell.text for cell in row.cells))
        return "\n\n".join(paragraphs), "docx"
    raise ValueError(f"Unsupported file type: {ext or '[no extension]'}")

def is_code_file(filename: str) -> bool:
    return Path(filename).suffix.lower() in CODE_EXTENSIONS
