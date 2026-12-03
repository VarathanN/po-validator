# Application guide

This guide covers how a purchase order moves through the POC and what to change
when testing documents and reference data beyond the included samples.

## How processing works

1. **Upload:** The browser sends the PDF to `POST /api/documents`. FastAPI checks
   the extension and PDF signature, stores the file in
   `backend/storage/uploads/`, and creates a SQLite document row.
2. **Read PDF:** PyMuPDF extracts selectable text and labels each page. Scanned
   PDFs without selectable text are rejected; OCR is not implemented.
3. **Extract:** The backend sends the text to the configured Ollama-compatible
   `/api/chat` endpoint with the PO JSON schema. The model name and API key are
   sent by the backend, not exposed to the browser.
4. **Save and validate:** SQLite stores the original extraction separately from
   the editable purchase-order data. Python checks required fields, arithmetic,
   duplicate PO numbers, supplier/product master records, and reference prices.
5. **Human review:** The reviewer edits fields and line items in the UI. Saving
   creates a new validation result without replacing the original extraction.
6. **Decision and export:** Approval is blocked while any `ERROR` remains.
   `WARNING` results, such as a reference-price difference, are non-blocking.
   Approved POs can be downloaded as JSON or CSV.

The database is `backend/data/po_validator.db`. Uploaded PDFs are local files in
`backend/storage/uploads/`; seeded sample PDFs stay in
`sample_data/purchase_orders/`.

## Test with an actual PDF

Start the backend and frontend using the commands in the repository README.
Then either use the UI at <http://localhost:3000> or upload a PDF from
PowerShell:

```powershell
curl.exe -F "file=@C:\path\to\your-purchase-order.pdf" http://localhost:8000/api/documents
```

The response contains the document `id`. Use it for extraction and review:

```powershell
$id = "<id-from-upload-response>"
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/documents/$id/process"
Invoke-RestMethod -Uri "http://localhost:8000/api/documents/$id"
```

The first request calls the real configured model. If the endpoint is
unavailable, the model is missing, or the model output does not match the PO
schema, the API reports an error; it does not substitute sample or mock results.
The original PDF is stored locally, and the extracted result is stored in
SQLite. The PDF text is sent to the configured model endpoint for extraction.

### Ollama endpoint and model

Backend settings are read from `backend/.env.local` first, then `backend/.env`,
with process environment variables taking precedence. The local `.env.local`
file is ignored by Git. Never commit the API key.

To use the configured remote tunnel, keep `OLLAMA_BASE_URL` set to the endpoint
and `API_KEY` set in `backend/.env.local`. The extractor appends `/api/chat` and
sends the key as a Bearer token. Set `OLLAMA_MODEL` to a model available on that
Ollama server.

For private/local processing, install and run Ollama on this machine, pull a
local model, and change `backend/.env.local`:

```text
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
API_KEY=
```

Then pull the model with:

```powershell
ollama pull qwen2.5:3b
```

The current configured endpoint is a remote Cloudflare tunnel. Document text is
sent to that endpoint for extraction and may be processed or logged by the
endpoint operator. Use real or confidential purchase orders there only if you
trust the tunnel operator and are authorized to send that data; otherwise use a
local Ollama endpoint.

## Update supplier and product reference data

Edit `sample_data/seed_data.py`:

- Add or update a supplier in `SUPPLIERS` with `name`, optional `address`, and
  optional `gstin`.
- Add or update a product in `PRODUCTS` with `code`, `description`,
  `unit_price`, and `currency`.

Re-run the idempotent seed script from `backend/`:

```powershell
python seed_database.py
```

It inserts or updates listed suppliers/products and registers the generated
sample PDFs. It does not delete database rows missing from the Python seed
lists. Documents uploaded through the app do not need to be added to this seed
file. Supplier/product data is a shared master list; supplier-specific product
pricing is not modeled in this POC.

## Add or change evaluation samples

Evaluation is for the included sample corpus; it is not required for normal
uploads. To add an evaluation document:

1. Put the PDF in `sample_data/purchase_orders/`.
2. Inspect it yourself and create the matching
   `sample_data/expected_results/<same-name>.json`.
3. Add any supplier/products to `sample_data/seed_data.py`.
4. Regenerate/register samples:

   ```powershell
   python ..\sample_data\generate_samples.py
   python seed_database.py
   ```

5. Run the actual extraction and evaluation pipeline:

   ```powershell
   python evaluate_samples.py
   ```

Expected JSON is only for comparing extraction results. It is never loaded into
application PO records. Evaluation clears previous extraction, validation, and
approval results for registered sample PDFs before rerunning them; uploaded
non-sample documents are left alone.

## API endpoints

Interactive request/response schemas are available at
<http://localhost:8000/docs>. Main endpoints:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | API health |
| `GET` | `/api/documents` | List documents and statuses |
| `GET` | `/api/database` | Read-only rows for all six database tables |
| `POST` | `/api/documents` | Upload one PDF as multipart field `file` |
| `GET` | `/api/documents/{id}` | View extraction, corrected data, and validation |
| `GET` | `/api/documents/{id}/pdf` | Open the source PDF |
| `POST` | `/api/documents/{id}/process` | Extract and validate |
| `PUT` | `/api/documents/{id}/purchase-order` | Save corrected PO JSON and revalidate |
| `POST` | `/api/documents/{id}/decision` | Approve or reject |
| `GET` | `/api/exports/approved.json` | Export approved POs as JSON |
| `GET` | `/api/exports/approved.csv` | Export approved line items as CSV |
