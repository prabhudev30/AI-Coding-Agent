from __future__ import annotations

import streamlit as st
from pathlib import Path
from src.agent import process_upload
from src.ai import ask_anything
from src.billing import generate_sample_reports
from src.billing_uploads import process_invoice_upload
from src.logging_utils import log_event

st.set_page_config(page_title="AI Coding & Document Agent", layout="wide")
st.title("AI Coding & Document Extraction Agent")
st.caption("Extract source code and business-document information into Markdown files. No CSV output.")

with st.sidebar:
    st.header("Agent settings")
    st.info("Supported: PDF, DOCX, TXT, MD, EML, PY, JS, TS, JSX, TSX, HTML, CSS, JSON, YAML, SQL, Java, C, C++, Go, Rust, PHP, Ruby, and more.")
    st.warning("Use fictional or properly authorized data. Do not upload passwords, API keys, or confidential personal information.")
    st.markdown("**AI provider:** Groq (optional)")
    st.markdown("Set `GROQ_API_KEY` in `.env` or Streamlit Secrets to enable AI summaries and explanations.")

mode = st.radio("What should the agent do?", ["Auto-detect", "Extract source code", "Extract business documents"], horizontal=True)
uploads = st.file_uploader(
    "Upload files",
    type=["pdf", "docx", "txt", "md", "eml", "py", "js", "ts", "jsx", "tsx", "html", "css", "json", "yaml", "yml", "sql", "java", "c", "cpp", "h", "hpp", "go", "rs", "php", "rb", "sh", "bat", "ps1", "xml", "toml", "ini"],
    accept_multiple_files=True,
)
include_ai = st.checkbox("Use Groq AI to explain/summarize extracted content when configured", value=True)
run = st.button("Extract to Markdown", type="primary", disabled=not uploads)

if run:
    progress = st.progress(0)
    results = []
    for index, upload in enumerate(uploads, start=1):
        try:
            result = process_upload(upload.name, upload.getvalue(), mode=mode, use_ai=include_ai)
            results.append(result)
            st.session_state.setdefault("ai_uploaded_context", {})[upload.name] = result["markdown"]
            st.success(f"Processed {upload.name} Ã¢â€ â€™ {result['filename']}")
            with st.expander(f"Preview: {result['filename']}"):
                st.markdown(result["markdown"])
        except Exception as exc:
            log_event("ERROR", f"{upload.name}: {type(exc).__name__}: {exc}")
            st.error(f"Could not process {upload.name}: {exc}")
        progress.progress(index / len(uploads))

    if results:
        st.divider()
        st.subheader("Download extracted Markdown")
        for result in results:
            st.download_button(
                label=f"Download {result['filename']}",
                data=result["markdown"].encode("utf-8"),
                file_name=result["filename"],
                mime="text/markdown",
                key=f"download-{result['filename']}",
            )
        bundle = "\n\n---\n\n".join(
            f"# {r['filename']}\n\n{r['markdown']}" for r in results
        )
        st.download_button(
            "Download combined extraction (.md)",
            data=bundle.encode("utf-8"),
            file_name="combined-extraction.md",
            mime="text/markdown",
        )
        st.info("The app creates Markdown downloads only. It does not create CSV files.")

st.divider()
if st.button("Generate five sample customer reports"):
    try:
        billing_results = generate_sample_reports()
        st.success(f"Generated {len(billing_results)} customer Markdown reports.")
        for item in billing_results:
            st.download_button(
                label=f"Download {item['customer']} report",
                data=item["markdown"].encode("utf-8"),
                file_name=item["filename"],
                mime="text/markdown",
                key=f"billing-{item['customer_id']}",
            )
    except Exception as exc:
        log_event("ERROR", f"Billing batch failed: {type(exc).__name__}: {exc}")
        st.error(f"Billing extraction failed: {exc}")


st.divider()

st.divider()
st.header("Process customer invoices individually")
st.caption(
    "Upload ONE invoice at a time. Each valid invoice gets its own Markdown "
    "report and an individual entry in Logs.md. Upload the next customer invoice "
    "after processing the previous one. PDF, DOCX and TXT are supported. "
    "Scanned PDFs without selectable text require OCR."
)

invoice_upload = st.file_uploader(
    "Choose one customer invoice",
    type=["pdf", "docx", "txt"],
    accept_multiple_files=False,
    key="individual_invoice_upload",
)

process_invoice = st.button(
    "Process this invoice",
    type="primary",
    disabled=invoice_upload is None,
    key="process_individual_invoice",
)

if process_invoice and invoice_upload is not None:
    try:
        invoice_result = process_invoice_upload(
            invoice_upload.name,
            invoice_upload.getvalue(),
        )
        st.session_state.setdefault("ai_uploaded_context", {})[
            invoice_result["source"]
        ] = invoice_result["markdown"]

        st.success(
            f"Successfully processed {invoice_result['customer']} — "
            f"Invoice {invoice_result['invoice_number']}. "
            "Individual report saved and Logs.md updated."
        )
        with st.expander(
            f"{invoice_result['customer']} — {invoice_result['invoice_number']}",
            expanded=True,
        ):
            st.markdown(invoice_result["markdown"])

        st.download_button(
            "Download this customer's report",
            data=invoice_result["markdown"].encode("utf-8"),
            file_name=invoice_result["filename"],
            mime="text/markdown",
            key=f"individual-invoice-download-{invoice_result['invoice_number']}",
        )
    except Exception as exc:
        st.error(f"Invoice processing failed: {exc}")
        st.info("The failed upload has been recorded individually in Logs.md.")
st.header("AI Ask Anything")
st.caption("Chat with AI generally or ask questions grounded in your project files.")

chat_mode = st.radio(
    "Choose AI mode",
    ["General", "Project-aware"],
    horizontal=True,
    key="ai_chat_mode",
)

def build_ai_project_context() -> str:
    sections = []
    uploaded = st.session_state.get("ai_uploaded_context", {})
    for name, content in uploaded.items():
        sections.append(f"UPLOADED / EXTRACTED: {name}\n{content}")

    candidate_files = []
    for base in [Path("sample_data"), Path("Files extraction"), Path("extracted")]:
        if base.exists():
            candidate_files.extend(
                path for path in base.rglob("*")
                if path.is_file() and path.suffix.lower() in {".md", ".txt", ".py", ".json", ".yaml", ".yml"}
            )
    candidate_files.extend([Path("README.md"), Path("app.py")])
    source_dir = Path("src")
    if source_dir.exists():
        candidate_files.extend(source_dir.glob("*.py"))

    seen = set()
    total = sum(len(section) for section in sections)
    for path in candidate_files:
        if path in seen or not path.exists():
            continue
        seen.add(path)
        try:
            content = path.read_text(encoding="utf-8")[:1800]
        except (OSError, UnicodeError):
            continue
        section = f"PROJECT FILE: {path.as_posix()}\n{content}"
        if total + len(section) > 7000:
            break
        sections.append(section)
        total += len(section)

    return "\n\n---\n\n".join(sections)[:7000]


if "ai_chat_histories" not in st.session_state:
    st.session_state["ai_chat_histories"] = {"General": [], "Project-aware": []}

chat_history = st.session_state["ai_chat_histories"][chat_mode]
for message in chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input(
    "Ask a general question..." if chat_mode == "General"
    else "Ask about your uploaded files or project...",
    key=f"ai_chat_input_{chat_mode}",
)

if prompt:
    chat_history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                project_context = build_ai_project_context() if chat_mode == "Project-aware" else ""
                answer = ask_anything(
                    prompt,
                    mode=chat_mode,
                    context=project_context,
                    history=chat_history[:-1],
                )
                st.markdown(answer)
                chat_history.append({"role": "assistant", "content": answer})
                log_event("SUCCESS", f"AI chat response completed ({chat_mode})")
            except Exception as exc:
                st.error(f"AI request failed: {exc}")
                log_event("ERROR", f"AI chat failed: {type(exc).__name__}: {exc}")

st.caption("AI responses can be inaccurate. Verify important information against the original files.")

st.subheader("Five-person sample billing dataset")
st.caption("Fictional sample people. Each person's invoice and email use matching customer, invoice, amount, and due-date details.")
sample_dir = Path("sample_data")
for path in sorted(sample_dir.glob("cust-*/")):
    st.markdown(f"- **{path.name}**")
    for doc in sorted(path.glob("*.md")):
        st.markdown(f"  - `{doc.relative_to(sample_dir)}`")

st.subheader("Extraction activity")
log_path = Path("Logs.md")
if log_path.exists():
    st.markdown(log_path.read_text(encoding="utf-8"))
else:
    st.caption("No activity logged yet.")
