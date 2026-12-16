# AI Coding & Document Extraction Agent

A Python and Streamlit application that extracts source code and business documents into Markdown reports. Groq AI is optional.

## Features

- Extract source code and business documents into Markdown.
- Supports PDF, DOCX, TXT, Markdown, EML and common source-code formats.
- Process customer invoices individually, one invoice at a time.
- Validate customer name, invoice number, invoice date, due date and positive invoice total.
- Generate a separate Markdown billing report for each valid invoice.
- Append individual success and failure events to `Logs.md`.
- Refuse to overwrite an existing invoice report.
- Optional Groq-powered explanations and summaries.
- Fictional five-customer sample billing dataset.
- No CSV output and no execution of uploaded source code.

## Requirements

- Python 3.11 or newer.
- Windows, macOS or Linux.
- Groq API key only if optional AI features are required.

## Run locally on Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL displayed by Streamlit.

## Configure optional Groq AI

Copy `.env.example` to `.env` and add your own private Groq API key, or configure `GROQ_API_KEY` in Streamlit Community Cloud Secrets.

Never commit `.env`, real API keys or Streamlit secrets to GitHub.

## Individual invoice workflow

1. Open the dedicated individual invoice section.
2. Upload one PDF, DOCX or TXT invoice.
3. Process that invoice.
4. Review the extracted customer and invoice details and validation results.
5. Download or inspect its Markdown report.
6. Upload the next invoice only after processing finishes.

Each successful invoice receives its own report under `Files extraction/` and an individual entry in `Logs.md`. Existing reports are not overwritten. Scanned PDFs may require OCR.

## Sample data

The `sample_data/` directory contains five fictional customer folders. Each includes a sample invoice and billing email. These records are examples, not real customer information.

## Tests

Run the project tests:

```powershell
python -m pytest -q .\tests
```

Compile-check the Python application:

```powershell
python -m compileall -q app.py src tests
```

## Streamlit Community Cloud deployment

1. Publish the reviewed project files to a GitHub repository.
2. Create a Streamlit Community Cloud app linked to that repository.
3. Set the entry point to `app.py`.
4. Add `GROQ_API_KEY` under the app's Secrets settings if optional AI functionality is required.
5. Deploy and test the application.

Do not put real credentials in the repository.

## Limitations and security

- Scanned PDFs may not contain selectable text and may need OCR.
- Embedded images are not interpreted as invoice text.
- AI responses can be inaccurate and should be reviewed.
- Uploaded documents are untrusted input.
- The application does not execute uploaded source code.
- Use fictional or properly authorized data. Do not upload confidential information.

## Live Demo

[Open AI Coding & Document Extraction Agent](https://ai-coding-agent-bc4pwsnyiwimg48kf4rtu2.streamlit.app/)

## Invoice Processing Evidence

### Successful Invoice Processing

![Successful Invoice Processing](./fb8ca7e3-6024-4cd1-88e1-d2bfecf7eca4.jpg)

### Extraction Logs

![Extraction Logs](./57f8a0fd-7e28-43a5-8551-efb25c36c5f6.jpg)

### Generated Invoice Report

[View Meera Iyer Invoice Report](./Meera-Iyer-INV-2026-2004-billing-report.md)## Live Demo

[Open AI Coding & Document Extraction Agent](https://ai-coding-agent-bc4pwsnyiwimg48kf4rtu2.streamlit.app/)

## Invoice Processing Evidence

### Successful Invoice Processing

![Successful Invoice Processing](./fb8ca7e3-6024-4cd1-88e1-d2bfecf7eca4.jpg)

### Extraction Logs

![Extraction Logs](./57f8a0fd-7e28-43a5-8551-efb25c36c5f6.jpg)

### Generated Invoice Report

[View Meera Iyer Invoice Report](./Meera-Iyer-INV-2026-2004-billing-report.md)
