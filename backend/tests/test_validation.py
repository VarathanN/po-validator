from pathlib import Path

import pymupdf
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Document, Product, PurchaseOrder, Supplier
from app.pdf import PDFProcessingError, extract_pdf_text
from app.schemas import PurchaseOrderData
from app.validation import validate_purchase_order


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Supplier(name="Example Supplier"))
        db.add(
            Product(
                code="ITEM-1",
                description="Example item",
                unit_price=10,
                currency="USD",
            )
        )
        db.commit()
        yield db
    engine.dispose()


def valid_order(**changes) -> PurchaseOrderData:
    values = {
        "po_number": "PO-123",
        "po_date": "2026-01-15",
        "currency": "USD",
        "supplier_name": "Example Supplier",
        "line_items": [
            {
                "item_code": "ITEM-1",
                "description": "Example item",
                "quantity": 2,
                "unit": "each",
                "unit_price": 10,
                "tax_rate": 5,
                "line_total": 20,
            }
        ],
        "subtotal": 20,
        "tax_total": 1,
        "grand_total": 21,
    }
    values.update(changes)
    return PurchaseOrderData.model_validate(values)


def test_valid_order_passes_and_price_variance_is_a_warning(session):
    order = valid_order(
        line_items=[
            {
                "item_code": "ITEM-1",
                "description": "Example item",
                "quantity": 2,
                "unit": "each",
                "unit_price": 11,
                "tax_rate": 5,
                "line_total": 22,
            }
        ],
        subtotal=22,
        tax_total=1.1,
        grand_total=23.1,
    )

    result = validate_purchase_order(session, order)

    assert result["status"] == "WARNING"
    assert [issue["code"] for issue in result["issues"]] == ["price_mismatch"]


def test_unknown_product_and_arithmetic_errors_are_blocking(session):
    order = valid_order(
        line_items=[
            {
                "item_code": "MISSING",
                "description": "Unknown item",
                "quantity": 2,
                "unit": "each",
                "unit_price": 10,
                "tax_rate": 5,
                "line_total": 25,
            }
        ],
        subtotal=25,
        tax_total=1.25,
        grand_total=26.25,
    )

    result = validate_purchase_order(session, order)

    assert result["status"] == "ERROR"
    assert {issue["code"] for issue in result["issues"]} == {
        "unknown_product",
        "line_total_mismatch",
    }


def test_duplicate_purchase_order_number_is_detected(session):
    session.add(
        Document(
            id="existing-document",
            original_filename="existing.pdf",
            storage_path="existing.pdf",
            status="processed",
        )
    )
    session.flush()
    session.add(
        PurchaseOrder(
            document_id="existing-document",
            original_extraction={"po_number": "po-123"},
            corrected_data={"po_number": "po-123"},
        )
    )
    session.commit()

    result = validate_purchase_order(session, valid_order())

    assert "duplicate_po_number" in {issue["code"] for issue in result["issues"]}


def test_missing_required_date_is_reported(session):
    result = validate_purchase_order(session, valid_order(po_date=None))

    missing_fields = {
        issue["field"]
        for issue in result["issues"]
        if issue["code"] == "missing_required_field"
    }
    assert result["status"] == "ERROR"
    assert "po_date" in missing_fields


def test_tax_calculation_is_warned_when_a_rate_is_missing(session):
    order = valid_order(
        line_items=[
            {
                "item_code": "ITEM-1",
                "description": "Example item",
                "quantity": 2,
                "unit": "each",
                "unit_price": 10,
                "tax_rate": None,
                "line_total": 20,
            }
        ]
    )

    result = validate_purchase_order(session, order)

    assert result["status"] == "WARNING"
    assert "tax_calculation_unavailable" in {
        issue["code"] for issue in result["issues"]
    }


def test_pdf_text_extraction_preserves_page_boundaries(tmp_path: Path):
    pdf_path = tmp_path / "text.pdf"
    document = pymupdf.open()
    document.new_page().insert_text((50, 50), "First page")
    document.new_page().insert_text((50, 50), "Second page")
    document.save(pdf_path)
    document.close()

    text = extract_pdf_text(pdf_path)

    assert "[Page 1]" in text
    assert "[Page 2]" in text
    assert "Second page" in text


def test_scanned_or_empty_pdf_is_rejected(tmp_path: Path):
    pdf_path = tmp_path / "empty.pdf"
    document = pymupdf.open()
    document.new_page()
    document.save(pdf_path)
    document.close()

    with pytest.raises(PDFProcessingError, match="No selectable text"):
        extract_pdf_text(pdf_path)
