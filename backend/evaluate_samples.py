import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import Base, SessionLocal, engine
from app.models import Approval, Document, PurchaseOrder, ValidationResult
from app.service import process_document
from seed_database import seed_database


def _equal(actual: Any, expected: Any) -> bool:
    if expected is None:
        return actual is None
    if isinstance(expected, (int, float)):
        try:
            return abs(float(actual) - expected) <= 0.01
        except (TypeError, ValueError):
            return False
    if isinstance(expected, str):
        return str(actual or "").strip().casefold() == expected.strip().casefold()
    return actual == expected


def _load_expected(filename: str) -> dict:
    path = ROOT / "sample_data" / "expected_results" / filename.replace(".pdf", ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def _compare_fields(actual: dict, expected: dict, counters: dict[str, list[int]]) -> None:
    for field in ("po_number", "supplier_name", "po_date"):
        if expected.get(field) is not None:
            counters[field][1] += 1
            counters[field][0] += int(_equal(actual.get(field), expected[field]))

    for field in ("subtotal", "tax_total", "grand_total"):
        if expected.get(field) is not None:
            counters["financial fields"][1] += 1
            counters["financial fields"][0] += int(_equal(actual.get(field), expected[field]))

    expected_items = expected.get("line_items", [])
    actual_items = actual.get("line_items", [])
    for index, expected_item in enumerate(expected_items):
        actual_item = actual_items[index] if index < len(actual_items) else {}
        for field, expected_value in expected_item.items():
            if expected_value is not None:
                counters["line-item fields"][1] += 1
                counters["line-item fields"][0] += int(
                    _equal(actual_item.get(field), expected_value)
                )
    counters["line-item fields"][1] += max(0, len(actual_items) - len(expected_items))


async def evaluate() -> int:
    Base.metadata.create_all(bind=engine)
    seeded_count = seed_database()
    session = SessionLocal()
    try:
        sample_documents = session.scalars(
            select(Document).where(
                Document.storage_path.in_(
                    [
                        str(path.resolve())
                        for path in sorted(
                            (ROOT / "sample_data" / "purchase_orders").glob("*.pdf")
                        )
                    ]
                )
            ).order_by(Document.original_filename)
        ).all()
        for document in sample_documents:
            session.execute(
                delete(Approval).where(Approval.document_id == document.id)
            )
            session.execute(
                delete(ValidationResult).where(
                    ValidationResult.document_id == document.id
                )
            )
            session.execute(
                delete(PurchaseOrder).where(
                    PurchaseOrder.document_id == document.id
                )
            )
            document.status = "uploaded"
            document.error_message = None
        session.commit()

        counters = {
            "po_number": [0, 0],
            "supplier_name": [0, 0],
            "po_date": [0, 0],
            "line-item fields": [0, 0],
            "financial fields": [0, 0],
        }
        successful = 0
        failed: list[str] = []
        issue_counts: dict[str, int] = {}
        validation_matches: dict[str, list[int]] = {}

        for document in sample_documents:
            try:
                await process_document(session, document)
            except ValueError as error:
                failed.append(f"{document.original_filename}: {error}")
                continue

            purchase_order = session.scalar(
                select(PurchaseOrder).where(
                    PurchaseOrder.document_id == document.id
                )
            )
            validation = session.scalar(
                select(ValidationResult)
                .where(ValidationResult.document_id == document.id)
                .order_by(ValidationResult.id.desc())
                .limit(1)
            )
            expected_result = _load_expected(document.original_filename)
            _compare_fields(
                purchase_order.corrected_data,
                expected_result["expected"],
                counters,
            )
            expected_flags = set(expected_result.get("expected_validation_flags", []))
            actual_flags = {
                issue["code"] for issue in validation.result.get("issues", [])
            }
            for flag in expected_flags | actual_flags:
                validation_matches.setdefault(flag, [0, 0])
                if flag in expected_flags:
                    validation_matches[flag][1] += 1
                    validation_matches[flag][0] += int(flag in actual_flags)
            for issue in validation.result.get("issues", []):
                key = f'{issue["severity"]}: {issue["code"]}'
                issue_counts[key] = issue_counts.get(key, 0) + 1
            successful += 1

        total = len(sample_documents)
        print(f"Documents processed: {successful}/{total}")
        print(f"Documents seeded: {seeded_count}")
        print("Extraction field accuracy:")
        for field, (correct, compared) in counters.items():
            percent = (100 * correct / compared) if compared else 0
            print(f"  {field}: {correct}/{compared} ({percent:.1f}%)")
        print("Validation detection (expected issue flags found):")
        if not validation_matches:
            print("  No expected validation flags were configured.")
        for flag, (found, expected_count) in sorted(validation_matches.items()):
            print(f"  {flag}: {found}/{expected_count}")
        print("Validation results:")
        for key, count in sorted(issue_counts.items()):
            print(f"  {key}: {count}")
        print("Failed processing attempts:")
        if failed:
            for message in failed:
                print(f"  {message}")
        else:
            print("  None")
        return 1 if failed else 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(evaluate()))
