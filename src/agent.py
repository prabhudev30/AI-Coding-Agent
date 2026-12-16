from __future__ import annotations
from pathlib import Path
import re

from src.extractors import extract_text, is_code_file
from src.ai import explain_with_ai
from src.logging_utils import log_event

def safe_stem(filename: str) -> str:
    stem = Path(filename).stem.lower()
    stem = re.sub(r"[^a-z0-9_-]+", "-", stem).strip("-")
    return stem[:70] or "extracted-file"

def process_upload(filename: str, data: bytes, mode: str = "Auto-detect", use_ai: bool = True) -> dict:
    text, source_kind = extract_text(filename, data)
    code = is_code_file(filename) if mode == "Auto-detect" else mode == "Extract source code"
    kind = "code" if code else "document"
    title = f"# Extraction: {filename}\n\n"
    if kind == "code":
        language = Path(filename).suffix.lstrip(".") or "text"
        body = f"## Source code\n\n```{language}\n{text}\n```\n"
        ai_heading = "## AI explanation\n\n"
    else:
        body = f"## Extracted content\n\n{text}\n"
        ai_heading = "## AI summary and field extraction\n\n"
    ai_result = None
    if use_ai:
        try:
            ai_result = explain_with_ai(filename, text, kind)
        except Exception as exc:
            log_event("WARNING", f"AI analysis failed for {filename}: {type(exc).__name__}: {exc}")
    if ai_result:
        body += "\n" + ai_heading + ai_result + "\n"
    elif use_ai:
        body += "\n## AI analysis status\n\nAI analysis was not available. Raw extraction is included; configure GROQ_API_KEY to enable AI explanations and summaries.\n"
    markdown = title + f"> Source type: {source_kind}  \n> Extraction type: {kind}\n\n" + body
    out_name = f"{safe_stem(filename)}-extracted.md"
    Path("extracted").mkdir(exist_ok=True)
    Path("extracted", out_name).write_text(markdown, encoding="utf-8")
    log_event("SUCCESS", f"Extracted {filename} as {out_name} ({kind})")
    return {"filename": out_name, "markdown": markdown, "kind": kind}
