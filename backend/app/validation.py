from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Product, PurchaseOrder, Supplier
from .schemas import PurchaseOrderData

TOLERANCE = Decimal("0.02")


def _decimal(value: float | int | None) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def _matches(actual: Decimal | None, expected: Decimal | None) -> bool:
    return actual is not None and expected is not None and abs(actual - expected) <= TOLERANCE


def _normalized(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def validate_purchase_order(
    session: Session,
    purchase_order: PurchaseOrderData,
    exclude_document_id: str | None = None,
) -> dict:
    issues: list[dict[str, str | None]] = []

    def add(code: str, severity: str, message: str, field: str | None = None) -> None:
        issues.append(
            {"code": code, "severity": severity, "message": message, "field": field}
        )

    for field, value in (
        ("po_number", purchase_order.po_number),
        ("po_date", purchase_order.po_date),
        ("currency", purchase_order.currency),
        ("supplier_name", purchase_order.supplier_name),
    ):
        if value is None or (isinstance(value, str) and not value.strip()):
            add(
                "missing_required_field",
                "ERROR",
                f"{field.replace('_', ' ').capitalize()} is required.",
                field,
            )

    if not purchase_order.line_items:
        add("missing_required_field", "ERROR", "At least one line item is required.", "line_items")

    if purchase_order.supplier_name:
        suppliers = session.scalars(select(Supplier)).all()
        if not any(
            _normalized(supplier.name) == _normalized(purchase_order.supplier_name)
            for supplier in suppliers
        ):
            add(
                "unknown_supplier",
                "ERROR",
                f"Supplier '{purchase_order.supplier_name}' is not in the supplier master.",
                "supplier_name",
            )

    if purchase_order.po_number:
        existing_orders = session.scalars(select(PurchaseOrder)).all()
        for existing in existing_orders:
            if existing.document_id == exclude_document_id:
                continue
            existing_number = existing.corrected_data.get("po_number")
            if _normalized(existing_number) == _normalized(purchase_order.po_number):
                add(
                    "duplicate_po_number",
                    "ERROR",
                    f"PO number {purchase_order.po_number} is already in use.",
                    "po_number",
                )
                break

    products = {
        product.code.casefold(): product
        for product in session.scalars(select(Product)).all()
    }
    all_line_totals_available = bool(purchase_order.line_items)
    all_tax_rates_available = bool(purchase_order.line_items)
    computed_subtotal = Decimal("0")
    computed_tax = Decimal("0")

    for index, item in enumerate(purchase_order.line_items):
        field_prefix = f"line_items[{index}]"
        if not item.description:
            add(
                "missing_required_field",
                "ERROR",
                f"Line item {index + 1} needs a description.",
                f"{field_prefix}.description",
            )
        if item.quantity is None or item.unit_price is None or item.line_total is None:
            all_line_totals_available = False
            add(
                "missing_required_field",
                "ERROR",
                f"Line item {index + 1} needs quantity, unit price, and line total.",
                field_prefix,
            )
        elif item.quantity <= 0 or item.unit_price < 0:
            add(
                "invalid_line_item_value",
                "ERROR",
                f"Line item {index + 1} has a non-positive quantity or negative price.",
                field_prefix,
            )
            all_line_totals_available = False
        else:
            expected_line_total = _decimal(item.quantity) * _decimal(item.unit_price)
            actual_line_total = _decimal(item.line_total)
            computed_subtotal += actual_line_total or Decimal("0")
            if not _matches(actual_line_total, expected_line_total):
                add(
                    "line_total_mismatch",
                    "ERROR",
                    f"Line item {index + 1} total does not equal quantity × unit price.",
                    f"{field_prefix}.line_total",
                )

        if item.tax_rate is None or item.line_total is None:
            all_tax_rates_available = False
        else:
            computed_tax += _decimal(item.line_total) * _decimal(item.tax_rate) / Decimal("100")

        if item.item_code:
            product = products.get(item.item_code.casefold())
            if product is None:
                add(
                    "unknown_product",
                    "ERROR",
                    f"Item code '{item.item_code}' is not in the product master.",
                    f"{field_prefix}.item_code",
                )
            elif (
                item.unit_price is not None
                and purchase_order.currency
                and product.currency.casefold() == purchase_order.currency.casefold()
                and not _matches(_decimal(item.unit_price), _decimal(product.unit_price))
            ):
                add(
                    "price_mismatch",
                    "WARNING",
                    f"Item {item.item_code} is priced at {item.unit_price}; the reference price is {product.unit_price} {product.currency}.",
                    f"{field_prefix}.unit_price",
                )

    if all_line_totals_available and purchase_order.subtotal is not None:
        if not _matches(_decimal(purchase_order.subtotal), computed_subtotal):
            add(
                "subtotal_mismatch",
                "ERROR",
                "Subtotal does not equal the sum of line totals.",
                "subtotal",
            )
    elif purchase_order.subtotal is None:
        add("missing_required_field", "ERROR", "Subtotal is required.", "subtotal")

    if all_tax_rates_available and purchase_order.tax_total is not None:
        if not _matches(_decimal(purchase_order.tax_total), computed_tax):
            add(
                "tax_total_mismatch",
                "ERROR",
                "Tax total does not match the line-item tax calculation.",
                "tax_total",
            )
    elif purchase_order.tax_total is not None:
        add(
            "tax_calculation_unavailable",
            "WARNING",
            "Tax total could not be verified because a line item is missing its tax rate.",
            "tax_total",
        )
    elif purchase_order.tax_total is None:
        add("missing_required_field", "ERROR", "Tax total is required.", "tax_total")

    if purchase_order.subtotal is None or purchase_order.tax_total is None:
        if purchase_order.grand_total is None:
            add("missing_required_field", "ERROR", "Grand total is required.", "grand_total")
    elif purchase_order.grand_total is None:
        add("missing_required_field", "ERROR", "Grand total is required.", "grand_total")
    elif not _matches(
        _decimal(purchase_order.grand_total),
        _decimal(purchase_order.subtotal) + _decimal(purchase_order.tax_total),
    ):
        add(
            "grand_total_mismatch",
            "ERROR",
            "Grand total does not equal subtotal plus tax.",
            "grand_total",
        )

    severity = (
        "ERROR"
        if any(issue["severity"] == "ERROR" for issue in issues)
        else "WARNING"
        if issues
        else "PASS"
    )
    return {"status": severity, "issues": issues}
