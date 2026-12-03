import json

import httpx
from pydantic import ValidationError

from .config import OLLAMA_API_KEY, OLLAMA_BASE_URL, OLLAMA_MODEL
from .schemas import PurchaseOrderData


class ExtractionError(ValueError):
    pass


async def extract_purchase_order(document_text: str) -> PurchaseOrderData:
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": PurchaseOrderData.model_json_schema(),
        "messages": [
            {
                "role": "system",
                "content": (
                    "Extract purchase order data from the supplied document. "
                    "Return only JSON matching the supplied schema and use its exact "
                    "property names. At the top level, use po_number (never "
                    "purchase_order_number), supplier_name (never supplier), "
                    "supplier_address, supplier_gstin, po_date, delivery_date, "
                    "currency, line_items, subtotal, tax_total, and grand_total. "
                    "For each line item use item_code, description, quantity, unit, "
                    "unit_price, tax_rate, and line_total. Use null for missing values; "
                    "do not infer or invent values. Keep line items in document order. "
                    "Amounts are before tax unless the document explicitly says otherwise. "
                    "Normalize dates to YYYY-MM-DD and currency to its ISO code when stated."
                ),
            },
            {"role": "user", "content": document_text},
        ],
        "options": {"temperature": 0},
    }
    headers = (
        {"Authorization": f"Bearer {OLLAMA_API_KEY}"}
        if OLLAMA_API_KEY
        else {}
    )

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(120.0, connect=5.0)
        ) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            body = response.json()
    except httpx.RequestError as error:
        raise ExtractionError(
            f"Could not reach the configured Ollama endpoint at {OLLAMA_BASE_URL}."
        ) from error
    except httpx.HTTPStatusError as error:
        raise ExtractionError(
            f"Ollama returned HTTP {error.response.status_code}. Check the endpoint, API key, and configured model."
        ) from error
    except json.JSONDecodeError as error:
        raise ExtractionError("Ollama returned an invalid response") from error

    if not isinstance(body, dict):
        raise ExtractionError("Ollama returned an unexpected response shape")
    message = body.get("message")
    if not isinstance(message, dict):
        raise ExtractionError("Ollama response did not contain a message")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ExtractionError("Ollama returned no structured purchase-order content")

    try:
        return PurchaseOrderData.model_validate_json(content)
    except (ValidationError, json.JSONDecodeError) as error:
        raise ExtractionError(f"Ollama output did not match the purchase-order schema: {error}") from error
