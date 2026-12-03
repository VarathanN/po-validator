from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "purchase_orders"

SAMPLES = {
    "sample_po_01.pdf": [
        "MERIDIAN OFFICE SUPPLY",
        "PURCHASE ORDER",
        "PO Number: PO-2026-001",
        "PO Date: 2026-10-12",
        "Delivery Date: 2026-10-20",
        "Currency: INR",
        "Supplier Address: 18 Market Road, Pune, Maharashtra",
        "GSTIN: 27AABCM1234C1Z5",
        "",
        "ITEMS",
        "Code | Description | Qty | Unit | Unit Price | Tax % | Line Total",
        "PPR-A4 | A4 copier paper, 500-sheet ream | 20 | ream | 125.00 | 18 | 2500.00",
        "PEN-BLUE | Blue ballpoint pen | 100 | each | 8.00 | 12 | 800.00",
        "Subtotal: INR 3300.00",
        "Tax Total: INR 546.00",
        "Grand Total: INR 3846.00",
    ],
    "sample_po_02.pdf": [
        "APEX INDUSTRIAL COMPONENTS",
        "Order Confirmation",
        "Order reference ........ PO-2026-002",
        "Order date .............. 2026-10-15",
        "Currency ................ INR",
        "",
        "Ship to: 42 Factory Lane, Nashik",
        "",
        "ITEM / DESCRIPTION             QUANTITY   PRICE      TAX   AMOUNT",
        "BOLT-M8  Hex bolt, M8 x 40 mm       50    12.50     18%   625.00",
        "",
        "Net amount: INR 625.00",
        "GST: INR 112.50",
        "Amount payable: INR 737.50",
    ],
    "sample_po_03.pdf": [
        "NORTHSTAR PACKAGING CO.",
        "SUPPLY ORDER",
        "Reference: PO-2026-003",
        "Requested delivery: 2026-11-08",
        "Bill to / supplier: Northstar Packaging Co.",
        "Currency: INR",
        "",
        "Product code: BOX-L",
        "Product description: Large corrugated shipping box",
        "Order quantity: 30 boxes",
        "Price per box: INR 40.00",
        "GST rate: 5%",
        "Line value before tax: INR 1200.00",
        "",
        "Merchandise total: INR 1200.00",
        "Tax amount: INR 60.00",
        "Total due: INR 1260.00",
    ],
    "sample_po_04.pdf": [
        "MERIDIAN OFFICE SUPPLY",
        "PURCHASE ORDER",
        "PO Number: PO-2026-004",
        "PO Date: 2026-10-25",
        "Delivery Date: 2026-11-03",
        "Currency: INR",
        "Supplier Address: 18 Market Road, Pune, Maharashtra",
        "GSTIN: 27AABCM1234C1Z5",
        "",
        "Item Code: PPR-A4",
        "Description: A4 copier paper, 500-sheet ream",
        "Quantity: 10 ream",
        "Unit Price: INR 135.00",
        "Tax Rate: 18%",
        "Line Total: INR 1350.00",
        "Subtotal: INR 1350.00",
        "Tax Total: INR 243.00",
        "Grand Total: INR 1593.00",
    ],
    "sample_po_05.pdf": [
        "APEX INDUSTRIAL COMPONENTS",
        "PURCHASE ORDER",
        "PO Number: PO-2026-005",
        "PO Date: 2026-10-27",
        "Currency: INR",
        "",
        "Description                         Code      Qty     Unit Price   GST    Total",
        "Replacement filter cartridge       FILTER-X9   3        100.00     18%   300.00",
        "",
        "Subtotal INR 300.00",
        "GST INR 54.00",
        "Total INR 354.00",
    ],
    "sample_po_06.pdf": [
        "ZENITH HARDWARE",
        "ORDER FORM",
        "Order No: PO-2026-001",
        "Issued: 2026-11-05",
        "Currency: INR",
        "Supplier address: 7 Foundry Street, Mumbai",
        "",
        "1) WRENCH-10 - Adjustable wrench, 10 inch",
        "   Quantity ordered: 8 each",
        "   Rate per unit: INR 99.00",
        "   GST: 18 percent",
        "   Extended amount: INR 792.00",
        "",
        "Before tax: INR 792.00",
        "Tax: INR 142.56",
        "Order total: INR 934.56",
    ],
    "sample_po_07.pdf": [
        "APEX INDUSTRIAL COMPONENTS",
        "PURCHASE ORDER",
        "PO Number: PO-2026-007",
        "PO Date: 2026-11-12",
        "Currency: INR",
        "",
        "Code: MOTOR-1",
        "Description: 1 HP electric motor",
        "Quantity: 10 each",
        "Unit price: INR 500.00",
        "GST rate: 18%",
        "Line total: INR 5100.00",
        "",
        "Subtotal: INR 5100.00",
        "Tax total: INR 918.00",
        "Grand total: INR 6018.00",
    ],
}


def create_pdf(filename: str, lines: list[str], index: int) -> None:
    document = pymupdf.open()
    page = document.new_page(width=595, height=842)
    if index % 2:
        page.insert_text((52, 48), lines[0], fontsize=14, fontname="helv")
        page.insert_text((52, 78), lines[1], fontsize=18, fontname="hebo")
        y = 112
    else:
        page.insert_text((52, 48), lines[1], fontsize=18, fontname="hebo")
        page.insert_text((52, 76), lines[0], fontsize=14, fontname="helv")
        y = 112

    for line in lines[2:]:
        if y > 790:
            page = document.new_page(width=595, height=842)
            y = 48
        page.insert_text((52, y), line, fontsize=10, fontname="helv")
        y += 20

    OUTPUT.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT / filename)
    document.close()


def main() -> None:
    for index, (filename, lines) in enumerate(SAMPLES.items()):
        create_pdf(filename, lines, index)
    print(f"Generated {len(SAMPLES)} sample purchase orders in {OUTPUT}")


if __name__ == "__main__":
    main()
