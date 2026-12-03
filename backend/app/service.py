from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .extraction import ExtractionError, extract_purchase_order
from .models import Approval, Document, PurchaseOrder, ValidationResult
from .pdf import PDFProcessingError, extract_pdf_text
from .schemas import PurchaseOrderData
from .validation import validate_purchase_order


async def process_document(session: Session, document: Document) -> None:
    document.status = "processing"
    document.error_message = None
    session.commit()

    try:
        text = extract_pdf_text(Path(document.storage_path))
        extracted = await extract_purchase_order(text)
    except (PDFProcessingError, ExtractionError) as error:
        document.status = "failed"
        document.error_message = str(error)
        session.commit()
        raise

    extraction_data = extracted.model_dump(mode="json")
    purchase_order = session.scalar(
        select(PurchaseOrder).where(PurchaseOrder.document_id == document.id)
    )
    if purchase_order is None:
        purchase_order = PurchaseOrder(
            document_id=document.id,
            original_extraction=extraction_data,
            corrected_data=extraction_data,
        )
        session.add(purchase_order)
    else:
        purchase_order.original_extraction = extraction_data
        purchase_order.corrected_data = extraction_data

    report = validate_purchase_order(session, extracted, document.id)
    session.add(ValidationResult(document_id=document.id, result=report))
    document.status = "processed"
    document.error_message = None
    session.commit()


def save_corrected_purchase_order(
    session: Session,
    document: Document,
    purchase_order_data: PurchaseOrderData,
) -> None:
    purchase_order = session.scalar(
        select(PurchaseOrder).where(PurchaseOrder.document_id == document.id)
    )
    if purchase_order is None:
        raise ValueError("Process the PDF before editing its purchase order")

    corrected_data = purchase_order_data.model_dump(mode="json")
    purchase_order.corrected_data = corrected_data
    report = validate_purchase_order(session, purchase_order_data, document.id)
    session.add(ValidationResult(document_id=document.id, result=report))
    latest_approval = session.scalar(
        select(Approval)
        .where(Approval.document_id == document.id)
        .order_by(Approval.created_at.desc(), Approval.id.desc())
        .limit(1)
    )
    if latest_approval and latest_approval.decision != "pending":
        session.add(Approval(document_id=document.id, decision="pending"))
    session.commit()
