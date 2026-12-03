# AI Purchase Order Processing — Self-Contained POC Implementation Plan

## 1. Objective

Build a minimal, self-contained Proof of Concept for an AI-powered Purchase Order Processing Platform.

The POC must demonstrate that the system can:

1. Read purchase order PDFs with different layouts.
2. Extract structured information using an LLM.
3. Validate extracted information against business rules and seeded database data.
4. Allow a human to review and correct extracted information.
5. Approve and export processed purchase orders.

**Important:** This is a disposable POC, not a production application. Prioritize simplicity, clean implementation and a working end-to-end demonstration.

Claude should independently source or generate sample PDFs, prepare test data, populate the database and run the complete workflow.

## 2. Technology Stack

Keep the stack minimal:

- Frontend: Next.js + TypeScript
- Backend: Python + FastAPI
- Database: SQLite
- PDF parsing: PyMuPDF
- AI extraction: LLM API supporting structured JSON output
- ORM: SQLAlchemy
- File storage: Local filesystem

Avoid Redis, Celery, Docker orchestration, cloud storage, authentication, microservices and other unnecessary infrastructure.

## 3. Self-Contained Test Dataset

This is an important part of the POC. Do not wait for the user to provide sample documents.

### 3.1 Obtain sample purchase orders

Claude must independently prepare 5–8 sample purchase order PDFs.

Approach:

1. Look for publicly available sample purchase order PDFs that can be used for testing.
2. If suitable documents cannot be found, generate realistic sample purchase order PDFs with different layouts.
3. Ensure the samples represent different suppliers and document structures.
4. Include variation in line items, tax information, dates, currencies and optional fields.

The dataset should contain a mixture of:
- Normal purchase orders with complete information.
- Purchase orders with optional fields missing.
- Purchase orders with multiple line items.
- Purchase orders with different tax and pricing structures.
- At least one document containing a business-data discrepancy, such as an unknown item code or price mismatch.

Do not artificially modify all documents to produce successful validation results.

### 3.2 Expected ground-truth data

For every sample PDF, prepare an independently verified expected JSON file.

The expected data must be based on inspecting the actual PDF, not on the LLM extraction result.

Example:

```json
{
  "document": "sample_po_01.pdf",
  "expected": {
    "po_number": "PO-1001",
    "supplier_name": "ABC Industries",
    "po_date": "2026-11-20",
    "line_items": [
      {
        "item_code": "ITEM-001",
        "quantity": 100,
        "unit_price": 500,
        "line_total": 50000
      }
    ],
    "subtotal": 50000,
    "tax_total": 9000,
    "grand_total": 59000
  }
}
```

Values above are illustrative. Use the actual values found in the selected documents.

Store these expected outputs separately from the application's extraction results.

### 3.3 Seed database test data

Create a simple repeatable database seeding script.

Populate the SQLite database with:
- Supplier records.
- Product/item master records.
- Agreed unit prices for sample products, where applicable.
- Sample document records.
- Any minimal reference data required for validation.

The supplier and product records should be derived from the prepared test dataset.

Include a few deliberate discrepancies to test validation, such as an unknown product code or a price that differs from the seeded reference price.

The application must use actual database queries to perform these checks.

### 3.4 Dataset structure

Use a simple structure:

```text
sample_data/
    purchase_orders/
        sample_po_01.pdf
        sample_po_02.pdf
        sample_po_03.pdf

    expected_results/
        sample_po_01.json
        sample_po_02.json
        sample_po_03.json

    seed_data.py
    seed_database.py
```

Provide a single repeatable command or script to initialize the database and import the test data.

## 4. Core Application Workflow

### Step 1: PDF Upload

- Allow PDF uploads through the frontend.
- Store uploaded files locally.
- Register documents in SQLite.
- Maintain basic processing status.

### Step 2: PDF Text Extraction

- Extract text using PyMuPDF.
- Preserve page boundaries.
- Handle empty or unreadable PDFs.
- For the initial POC, focus on digital PDFs. OCR is optional and should not delay the core implementation.

### Step 3: AI-Based Extraction

Send the extracted document content to an LLM.

Define a reusable Pydantic schema for the expected purchase order structure.

Extract:

**Purchase order information**
- PO number
- PO date
- Delivery date
- Currency

**Supplier information**
- Supplier name
- Address
- GSTIN, if available

**Line items**
- Item code, if available
- Description
- Quantity
- Unit
- Unit price
- Tax rate
- Line total

**Financial information**
- Subtotal
- Tax total
- Grand total

Requirements:

- Use structured JSON output.
- Represent missing information as null.
- Never invent missing values.
- Preserve the original extraction result.
- Handle malformed responses and LLM API failures.

The extraction logic must be generic and must not contain sample-specific conditions.

### Step 4: Validation Engine

Implement a separate Python validation module.

Validation must work on any purchase order conforming to the schema, not on specific sample document names or PO numbers.

Implement:

**Business validations**
- Mandatory fields.
- Line-item arithmetic.
- Subtotal calculation.
- Tax calculation.
- Grand-total verification.
- Duplicate PO number detection.

**Database validations**
- Supplier existence.
- Product/item code existence.
- Unit-price comparison against seeded reference prices, where available.

Classify validation results as:

- PASS
- WARNING
- ERROR

Use deterministic Python logic and actual database queries.

Do not use the LLM to calculate totals or make validation decisions.

Keep validation rules independent of the sample dataset.

### Step 5: Persistence

Use SQLite with a minimal schema:

- `documents`
- `purchase_orders`
- `validation_results`
- `suppliers`
- `products`
- `approvals`

Store line items as JSON if that simplifies the implementation.

Maintain separate copies of:
- Original AI extraction.
- Human-corrected purchase order data.
- Validation results.

### Step 6: Human Review Interface

Build only two main screens.

**Document listing**
- Uploaded documents.
- Processing status.
- Validation status.
- Pending approvals.

**PO review**
- Original PDF.
- Extracted purchase order fields.
- Editable line items.
- Validation errors and warnings.
- Approve/reject actions.

Allow users to edit extracted information and rerun validation.

### Step 7: Approval and Export

- Allow approval when blocking errors are resolved.
- Allow rejection with an optional reason.
- Record decision and timestamp.
- Export approved purchase orders as JSON and CSV.

## 5. Automated POC Evaluation

The POC must include a way to demonstrate whether extraction and validation actually work.

Implement a simple evaluation script that processes all sample PDFs through the same application pipeline.

For every document:

1. Read the original PDF.
2. Run PDF text extraction.
3. Call the actual LLM extraction implementation.
4. Store the extracted result in the database.
5. Run the actual validation engine.
6. Compare extracted fields against the independently prepared expected JSON.
7. Report the results.

Measure:

**Extraction accuracy**
- PO number accuracy.
- Supplier identification accuracy.
- Date accuracy.
- Line-item field accuracy.
- Financial field accuracy.

**Validation effectiveness**
- Correctly identified arithmetic errors.
- Missing fields.
- Unknown products.
- Price mismatches.
- Duplicate purchase orders.

Generate a simple terminal report showing:

- Documents processed.
- Successful extractions.
- Field-level accuracy.
- Validation errors and warnings.
- Failed processing attempts.

Do not use expected JSON files to populate application records or bypass the LLM.

Expected data is exclusively for evaluation.

Do not hardcode sample-specific expected outputs, PO numbers, supplier names or special-case validation logic into the application.

## 6. POC Acceptance Criteria

The POC is complete when:

- Sample PDFs are available in the repository.
- A seed script initializes the database with reference data.
- The application can process PDFs using the actual extraction pipeline.
- Extracted information is persisted.
- Validation uses generic business rules and database lookups.
- Incorrect and missing information is identified.
- Extraction results can be compared against ground truth.
- A reviewer can correct extracted information.
- Approval and rejection work.
- Approved POs can be exported.
- The entire demonstration can be reproduced from a clean database.

## 7. Out of Scope

Do not implement:

- Authentication or role-based access control.
- Multi-tenancy.
- Email ingestion.
- Production OCR infrastructure.
- Background job queues.
- Cloud storage.
- ERP integrations.
- Advanced analytics.
- Complex audit systems.
- Kubernetes or microservices.
- Production deployment infrastructure.

## 8. Implementation Instructions for Claude

Act as a senior engineer implementing this POC.

### Before coding

1. Review the complete requirements.
2. Propose a minimal project structure.
3. Identify the database models and API endpoints.
4. Decide how sample PDFs and expected results will be generated or sourced.
5. Define the extraction schema and generic validation rules.
6. Identify the LLM API configuration required.
7. Present a short implementation sequence.

### During implementation

- Work incrementally.
- Prioritize a working end-to-end workflow.
- Keep code readable and modular without unnecessary abstractions.
- Use the actual LLM for document extraction.
- Use actual database records for master-data validation.
- Keep expected test results independent of application processing.
- Never introduce sample-specific extraction or validation logic.
- Test each phase before proceeding.
- Do not silently substitute mock responses for actual LLM calls.
- If an API key or external dependency is unavailable, explain the limitation and provide a clearly separated test mechanism.

### Suggested milestones

1. Sample dataset preparation and database initialization.
2. PDF extraction and LLM integration.
3. Generic validation engine.
4. Database persistence and API.
5. Minimal frontend and review workflow.
6. Approval and export.
7. Automated evaluation and final demonstration.

## 9. Final Deliverable

A self-contained POC that can be started locally with minimal setup.

The demonstration should be:

1. Initialize the database and import sample data.
2. Open the application.
3. Process the prepared sample purchase orders.
4. Review extracted information and validation results.
5. Correct an identified discrepancy.
6. Approve a purchase order.
7. Export the approved result.
8. Run the evaluation script and inspect extraction accuracy.

**The central objective is to prove that a generic AI-powered document extraction pipeline, combined with deterministic business validation and human review, can meaningfully automate purchase order processing.

Build only what is necessary to prove this.**