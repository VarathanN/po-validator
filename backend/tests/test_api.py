from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_session
from app.main import app
from app.models import Document, Product, PurchaseOrder, Supplier


@pytest.fixture
def api_client(tmp_path: Path):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    test_sessions = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    sample_pdf = tmp_path / "order.pdf"
    pdf = pymupdf.open()
    pdf.new_page().insert_text((50, 50), "Example purchase order")
    pdf.save(sample_pdf)
    pdf.close()

    with test_sessions() as session:
        session.add(Supplier(name="Example Supplier"))
        session.add(
            Product(
                code="ITEM-1",
                description="Example item",
                unit_price=10,
                currency="USD",
            )
        )
        session.add(
            Document(
                id="test-document",
                original_filename="order.pdf",
                storage_path=str(sample_pdf),
                status="processed",
            )
        )
        session.add(
            PurchaseOrder(
                document_id="test-document",
                original_extraction={"po_number": "PO-123"},
                corrected_data={"po_number": "PO-123"},
            )
        )
        session.commit()

    def override_session():
        with test_sessions() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def valid_purchase_order() -> dict:
    return {
        "po_number": "PO-123",
        "po_date": "2026-01-15",
        "delivery_date": None,
        "currency": "USD",
        "supplier_name": "Example Supplier",
        "supplier_address": None,
        "supplier_gstin": None,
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


def test_review_correction_approval_and_exports(api_client: TestClient):
    updated = api_client.put(
        "/api/documents/test-document/purchase-order",
        json=valid_purchase_order(),
    )

    assert updated.status_code == 200
    assert updated.json()["validation"]["status"] == "PASS"
    assert updated.json()["original_extraction"] == {"po_number": "PO-123"}

    approved = api_client.post(
        "/api/documents/test-document/decision",
        json={"decision": "approved"},
    )
    assert approved.status_code == 200

    corrected = valid_purchase_order()
    corrected["supplier_address"] = "Updated address"
    updated_again = api_client.put(
        "/api/documents/test-document/purchase-order",
        json=corrected,
    )
    assert updated_again.status_code == 200
    assert updated_again.json()["approval_status"] == "pending"
    assert api_client.get("/api/exports/approved.json").json() == []

    approved_again = api_client.post(
        "/api/documents/test-document/decision",
        json={"decision": "approved"},
    )
    assert approved_again.status_code == 200

    csv_export = api_client.get("/api/exports/approved.csv")
    assert csv_export.status_code == 200
    assert "PO-123" in csv_export.text

    json_export = api_client.get("/api/exports/approved.json")
    assert json_export.status_code == 200
    assert json_export.json()[0]["purchase_order"]["po_number"] == "PO-123"


def test_original_pdf_is_served_inline(api_client: TestClient):
    response = api_client.get("/api/documents/test-document/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")


def test_database_browser_returns_table_rows_without_storage_paths(
    api_client: TestClient,
):
    response = api_client.get("/api/database")

    assert response.status_code == 200
    tables = response.json()
    assert {
        "documents",
        "purchase_orders",
        "validation_results",
        "suppliers",
        "products",
        "approvals",
    } == set(tables)
    assert tables["documents"][0]["original_filename"] == "order.pdf"
    assert tables["purchase_orders"][0]["document"] == "order.pdf"
    assert "storage_path" not in tables["documents"][0]


def test_approval_is_blocked_when_validation_has_errors(api_client: TestClient):
    invalid_order = valid_purchase_order()
    invalid_order["line_items"][0]["item_code"] = "UNKNOWN"

    updated = api_client.put(
        "/api/documents/test-document/purchase-order",
        json=invalid_order,
    )
    assert updated.status_code == 200
    assert updated.json()["validation"]["status"] == "ERROR"

    approved = api_client.post(
        "/api/documents/test-document/decision",
        json={"decision": "approved"},
    )
    assert approved.status_code == 409
