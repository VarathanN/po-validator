from fastapi import FastAPI

app = FastAPI(
    title="Purchase Order Processing API",
    description="Local API for the purchase order processing proof of concept.",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
