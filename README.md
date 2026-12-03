# Purchase Order Processing POC

A local proof of concept for extracting purchase-order data from PDFs, checking
it against deterministic rules and SQLite reference data, and supporting human
review, correction, approval, rejection, and export.

## Stack and scope

- Next.js + TypeScript frontend
- FastAPI + SQLAlchemy backend
- SQLite database and local PDF storage
- PyMuPDF text extraction (digital PDFs; OCR is not included)
- Ollama structured extraction, default model `qwen2.5:3b`

The sample PDFs are generated locally and include missing data, an unknown item,
a reference-price mismatch, a duplicate PO number, and an arithmetic error.
Ground-truth JSON files are kept separately for evaluation. This POC has no
authentication, cloud file storage, or background workers. Extraction calls the
configured Ollama-compatible endpoint, which can be remote or local.

## Prerequisites

- Python 3.11+
- Node.js 20.9+
- An Ollama-compatible API endpoint; local [Ollama](https://ollama.com/download)
  is optional if you use the configured remote endpoint

## Initialize the database and sample PDFs

From the repository root, in PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python ..\sample_data\generate_samples.py
python seed_database.py
```

If PowerShell cannot find `python` after installing it, restart the terminal or
VS Code and try again. The default Ollama-compatible endpoint is configured in
`backend/.env.example`. Copy it to `backend/.env.local`, then set `API_KEY`
there. The `.env.local` file is ignored by Git; do not commit or share the key.
Set `OLLAMA_BASE_URL` or `OLLAMA_MODEL` in that file to override the defaults.
Only if you switch to local Ollama, start it and run
`ollama pull qwen2.5:3b`.

## Start the application

Start the backend from `backend/`:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

In another terminal, start the frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>. API documentation is at
<http://localhost:8000/docs>. SQLite is stored in `backend/data/` and uploaded
PDFs in `backend/storage/uploads/`.

## Demonstrate the workflow

1. Select one of the seeded PDFs or upload another digital PDF.
2. Run extraction; Ollama returns structured data which is saved as the
   original extraction and the initial editable purchase order.
3. Review validation results, correct the PO or line items, then save to rerun
   validation.
4. Approve once blocking errors are resolved, or reject with an optional reason.
5. Download approved JSON or CSV from the top navigation.

The evaluation calls the same PDF, Ollama, persistence, and validation pipeline
as the application; it never uses expected JSON to populate PO records:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python evaluate_samples.py
```

Evaluation resets only the seeded sample documents' prior application
extractions/decisions before processing them again. It reports extraction
field-level accuracy, expected validation flags, validation findings, and
failed attempts. Ollama must be running and the configured model pulled first.

## Tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest
```

For the request lifecycle, real-document testing, reference-data changes, and
local-model/privacy options, see the [application guide](docs/APP_GUIDE.md).
