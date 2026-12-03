from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_code: str | None = None
    description: str | None = None
    quantity: float | None = None
    unit: str | None = None
    unit_price: float | None = None
    tax_rate: float | None = None
    line_total: float | None = None


class PurchaseOrderData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    po_number: str | None = None
    po_date: date | None = None
    delivery_date: date | None = None
    currency: str | None = None
    supplier_name: str | None = None
    supplier_address: str | None = None
    supplier_gstin: str | None = None
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: float | None = None
    tax_total: float | None = None
    grand_total: float | None = None


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    reason: str | None = Field(default=None, max_length=2000)


class DocumentDetail(BaseModel):
    id: str
    filename: str
    status: str
    error_message: str | None
    created_at: datetime
    po_number: str | None
    validation_status: str | None
    validation_issues: list[dict]
    approval_status: str
    pdf_url: str
    purchase_order_id: int | None
    original_extraction: dict | None
    purchase_order: dict | None
    validation: dict | None
    approval: str | None
    approval_reason: str | None


class ValidationIssue(BaseModel):
    code: str
    severity: Literal["PASS", "WARNING", "ERROR"]
    message: str
    field: str | None = None


class ValidationReport(BaseModel):
    status: Literal["PASS", "WARNING", "ERROR"]
    issues: list[ValidationIssue]
