from pathlib import Path

import pymupdf


class PDFProcessingError(ValueError):
    pass


def extract_pdf_text(path: Path) -> str:
    try:
        with pymupdf.open(path) as document:
            if document.is_encrypted:
                raise PDFProcessingError("Password-protected PDFs are not supported")
            pages = []
            for index, page in enumerate(document, start=1):
                page_text = page.get_text().strip()
                if page_text:
                    pages.append(f"[Page {index}]\n{page_text}")
    except (pymupdf.FileDataError, OSError) as error:
        raise PDFProcessingError("The PDF could not be opened or read") from error

    text = "\n\n".join(pages).strip()
    if not text:
        raise PDFProcessingError(
            "No selectable text was found in the PDF; scanned documents need OCR"
        )
    return text
