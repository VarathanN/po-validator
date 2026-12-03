import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sample_data.seed_data import PRODUCTS, SUPPLIERS

from app.database import Base, SessionLocal, engine
from app.models import Document, Product, Supplier


def seed_database() -> int:
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        for values in SUPPLIERS:
            supplier = session.scalar(
                select(Supplier).where(Supplier.name == values["name"])
            )
            if supplier is None:
                session.add(Supplier(**values))
            else:
                supplier.address = values["address"]
                supplier.gstin = values["gstin"]

        for values in PRODUCTS:
            product = session.get(Product, values["code"])
            if product is None:
                session.add(Product(**values))
            else:
                product.description = values["description"]
                product.unit_price = values["unit_price"]
                product.currency = values["currency"]

        sample_directory = ROOT / "sample_data" / "purchase_orders"
        sample_files = sorted(sample_directory.glob("*.pdf"))
        for sample_file in sample_files:
            document_id = str(uuid5(NAMESPACE_URL, f"po-validator:{sample_file.name}"))
            document = session.get(Document, document_id)
            if document is None:
                session.add(
                    Document(
                        id=document_id,
                        original_filename=sample_file.name,
                        storage_path=str(sample_file.resolve()),
                        status="uploaded",
                    )
                )
        session.commit()
        return len(sample_files)
    finally:
        session.close()


if __name__ == "__main__":
    count = seed_database()
    print(f"Seeded reference data and registered {count} sample PDFs.")
