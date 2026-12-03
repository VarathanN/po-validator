from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Base, engine, get_session
from .config import UPLOAD_DIR
from .models import Approval, Document, Product, PurchaseOrder, Supplier, ValidationResult
from .schemas import DecisionInput, DocumentDetail, PurchaseOrderData
from .service import process_document, save_corrected_purchase_order


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Purchase Order Processing API",
    description="Local API for purchase-order extraction, validation, and review.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def _latest_validation(session: Session, document_id: str) -> ValidationResult | None:
    return session.scalar(
        select(ValidationResult)
        .where(ValidationResult.document_id == document_id)
        .order_by(ValidationResult.created_at.desc(), ValidationResult.id.desc())
        .limit(1)
    )


def _latest_approval(session: Session, document_id: str) -> Approval | None:
    return session.scalar(
        select(Approval)
        .where(Approval.document_id == document_id)
        .order_by(Approval.created_at.desc(), Approval.id.desc())
        .limit(1)
    )


def _detail(session: Session, document: Document) -> DocumentDetail:
    purchase_order = session.scalar(
        select(PurchaseOrder).where(PurchaseOrder.document_id == document.id)
    )
    validation = _latest_validation(session, document.id)
    approval = _latest_approval(session, document.id)
    return DocumentDetail(
        id=document.id,
        filename=document.original_filename,
        status=document.status,
        error_message=document.error_message,
        created_at=document.created_at,
        po_number=(
            purchase_order.corrected_data.get("po_number") if purchase_order else None
        ),
        validation_status=validation.result.get("status") if validation else None,
        validation_issues=validation.result.get("issues", []) if validation else [],
        approval_status=approval.decision if approval else "pending",
        pdf_url=f"/api/documents/{document.id}/pdf",
        purchase_order_id=purchase_order.id if purchase_order else None,
        original_extraction=purchase_order.original_extraction if purchase_order else None,
        purchase_order=purchase_order.corrected_data if purchase_order else None,
        validation=validation.result if validation else None,
        approval=approval.decision if approval else None,
        approval_reason=approval.reason if approval else None,
    )


def _get_document(session: Session, document_id: str) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/documents")
def list_documents(session: Session = Depends(get_session)) -> list[dict]:
    documents = session.scalars(
        select(Document).order_by(
            Document.created_at.desc(),
            Document.original_filename,
        )
    ).all()
    result = []
    for document in documents:
        purchase_order = session.scalar(
            select(PurchaseOrder).where(PurchaseOrder.document_id == document.id)
        )
        validation = _latest_validation(session, document.id)
        approval = _latest_approval(session, document.id)
        result.append(
            {
                "id": document.id,
                "filename": document.original_filename,
                "status": document.status,
                "error_message": document.error_message,
                "created_at": document.created_at,
                "po_number": (
                    purchase_order.corrected_data.get("po_number")
                    if purchase_order
                    else None
                ),
                "validation_status": (
                    validation.result.get("status") if validation else None
                ),
                "validation_issues": (
                    validation.result.get("issues", []) if validation else []
                ),
                "approval_status": approval.decision if approval else "pending",
            }
        )
    return result


@app.get("/api/database")
def browse_database(session: Session = Depends(get_session)) -> dict[str, list[dict]]:
    documents = session.scalars(
        select(Document).order_by(Document.created_at.desc(), Document.original_filename)
    ).all()
    document_names = {
        document.id: document.original_filename for document in documents
    }

    return {
        "documents": [
            {
                "id": document.id,
                "original_filename": document.original_filename,
                "status": document.status,
                "error_message": document.error_message,
                "created_at": document.created_at,
            }
            for document in documents
        ],
        "purchase_orders": [
            {
                "id": purchase_order.id,
                "document_id": purchase_order.document_id,
                "document": document_names.get(purchase_order.document_id),
                "original_extraction": purchase_order.original_extraction,
                "corrected_data": purchase_order.corrected_data,
            }
            for purchase_order in session.scalars(
                select(PurchaseOrder).order_by(PurchaseOrder.id)
            ).all()
        ],
        "validation_results": [
            {
                "id": validation.id,
                "document_id": validation.document_id,
                "document": document_names.get(validation.document_id),
                "result": validation.result,
                "created_at": validation.created_at,
            }
            for validation in session.scalars(
                select(ValidationResult).order_by(
                    ValidationResult.created_at.desc(),
                    ValidationResult.id.desc(),
                )
            ).all()
        ],
        "suppliers": [
            {
                "id": supplier.id,
                "name": supplier.name,
                "address": supplier.address,
                "gstin": supplier.gstin,
            }
            for supplier in session.scalars(select(Supplier).order_by(Supplier.name)).all()
        ],
        "products": [
            {
                "code": product.code,
                "description": product.description,
                "unit_price": product.unit_price,
                "currency": product.currency,
            }
            for product in session.scalars(select(Product).order_by(Product.code)).all()
        ],
        "approvals": [
            {
                "id": approval.id,
                "document_id": approval.document_id,
                "document": document_names.get(approval.document_id),
                "decision": approval.decision,
                "reason": approval.reason,
                "created_at": approval.created_at,
            }
            for approval in session.scalars(
                select(Approval).order_by(
                    Approval.created_at.desc(),
                    Approval.id.desc(),
                )
            ).all()
        ],
    }


@app.post("/api/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> DocumentDetail:
    filename = Path(file.filename or "purchase-order.pdf").name
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are supported")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF must be 20 MB or smaller")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded file is not a PDF")

    document_id = str(uuid4())
    stored_path = UPLOAD_DIR / f"{document_id}.pdf"
    stored_path.write_bytes(content)
    document = Document(
        id=document_id,
        original_filename=filename,
        storage_path=str(stored_path),
        status="uploaded",
    )
    session.add(document)
    session.commit()
    session.refresh(document)
    return _detail(session, document)


@app.get("/api/documents/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    session: Session = Depends(get_session),
) -> DocumentDetail:
    return _detail(session, _get_document(session, document_id))


@app.get("/api/documents/{document_id}/pdf")
def get_document_pdf(
    document_id: str,
    session: Session = Depends(get_session),
) -> FileResponse:
    document = _get_document(session, document_id)
    file_path = Path(document.storage_path)
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="PDF file is missing")
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=document.original_filename,
        content_disposition_type="inline",
    )


@app.post("/api/documents/{document_id}/process", response_model=DocumentDetail)
async def process_uploaded_document(
    document_id: str,
    session: Session = Depends(get_session),
) -> DocumentDetail:
    document = _get_document(session, document_id)
    try:
        await process_document(session, document)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return _detail(session, _get_document(session, document_id))


@app.put(
    "/api/documents/{document_id}/purchase-order",
    response_model=DocumentDetail,
)
def update_purchase_order(
    document_id: str,
    purchase_order: PurchaseOrderData,
    session: Session = Depends(get_session),
) -> DocumentDetail:
    document = _get_document(session, document_id)
    try:
        save_corrected_purchase_order(session, document, purchase_order)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return _detail(session, _get_document(session, document_id))


@app.post("/api/documents/{document_id}/decision", response_model=DocumentDetail)
def record_decision(
    document_id: str,
    decision: DecisionInput,
    session: Session = Depends(get_session),
) -> DocumentDetail:
    document = _get_document(session, document_id)
    purchase_order = session.scalar(
        select(PurchaseOrder).where(PurchaseOrder.document_id == document.id)
    )
    if purchase_order is None:
        raise HTTPException(status_code=409, detail="Process the PDF before reviewing it")

    validation = _latest_validation(session, document.id)
    issues = validation.result.get("issues", []) if validation else []
    if decision.decision == "approved" and any(
        issue.get("severity") == "ERROR" for issue in issues
    ):
        raise HTTPException(
            status_code=409,
            detail="Resolve all blocking validation errors before approving",
        )

    session.add(
        Approval(
            document_id=document.id,
            decision=decision.decision,
            reason=decision.reason,
        )
    )
    session.commit()
    return _detail(session, _get_document(session, document_id))


def _approved_purchase_orders(session: Session) -> list[tuple[Document, PurchaseOrder]]:
    documents = session.scalars(select(Document)).all()
    approved = []
    for document in documents:
        approval = _latest_approval(session, document.id)
        if approval is None or approval.decision != "approved":
            continue
        purchase_order = session.scalar(
            select(PurchaseOrder).where(PurchaseOrder.document_id == document.id)
        )
        if purchase_order:
            approved.append((document, purchase_order))
    return approved


@app.get("/api/exports/approved.json")
def export_approved_json(session: Session = Depends(get_session)) -> list[dict]:
    return [
        {
            "document": document.original_filename,
            "approved_at": _latest_approval(session, document.id).created_at,
            "purchase_order": purchase_order.corrected_data,
        }
        for document, purchase_order in _approved_purchase_orders(session)
    ]


@app.get("/api/exports/approved.csv")
def export_approved_csv(session: Session = Depends(get_session)) -> Response:
    import csv
    import io

    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "po_number",
            "po_date",
            "supplier_name",
            "currency",
            "item_code",
            "description",
            "quantity",
            "unit",
            "unit_price",
            "tax_rate",
            "line_total",
            "subtotal",
            "tax_total",
            "grand_total",
        ],
    )
    writer.writeheader()
    for _, purchase_order in _approved_purchase_orders(session):
        data = purchase_order.corrected_data
        for item in data.get("line_items", []):
            writer.writerow(
                {
                    **{key: data.get(key) for key in ("po_number", "po_date", "supplier_name", "currency", "subtotal", "tax_total", "grand_total")},
                    **item,
                }
            )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="approved-purchase-orders.csv"'},
    )
