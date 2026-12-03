# Purchase Order Processing POC

A self-contained proof of concept for extracting purchase order data from PDFs,
validating it against business rules and SQLite reference data, and supporting
human review and approval.

## Repository layout

```text
backend/    FastAPI service
frontend/   Next.js + TypeScript application
sample_data/
  purchase_orders/
  expected_results/
```

The application is intentionally local-first: SQLite and uploaded documents are
stored on the local filesystem. Authentication, cloud infrastructure, OCR, and
background job processing are out of scope for this POC.

## Prerequisites

- Node.js 20.9+
- Python 3.11+
- An LLM API key for actual document extraction (provider configuration will be
  added with the extraction implementation)

## Start the frontend

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>.

## Start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API health endpoint is available at <http://localhost:8000/health>, with
interactive API documentation at <http://localhost:8000/docs>.

## Project status

This is the initial scaffold. PDF processing, database models and seeding,
extraction, validation, review, approval, export, and evaluation are subsequent
implementation milestones.
