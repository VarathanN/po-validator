"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { ChangeEvent } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type LineItem = {
  item_code: string | null;
  description: string | null;
  quantity: number | null;
  unit: string | null;
  unit_price: number | null;
  tax_rate: number | null;
  line_total: number | null;
};

type PurchaseOrder = {
  po_number: string | null;
  po_date: string | null;
  delivery_date: string | null;
  currency: string | null;
  supplier_name: string | null;
  supplier_address: string | null;
  supplier_gstin: string | null;
  line_items: LineItem[];
  subtotal: number | null;
  tax_total: number | null;
  grand_total: number | null;
};

type ValidationIssue = {
  code: string;
  severity: "PASS" | "WARNING" | "ERROR";
  message: string;
  field: string | null;
};

type DocumentSummary = {
  id: string;
  filename: string;
  status: string;
  error_message: string | null;
  created_at: string;
  po_number: string | null;
  validation_status: string | null;
  validation_issues: ValidationIssue[];
  approval_status: string;
};

type DocumentDetail = DocumentSummary & {
  pdf_url: string;
  purchase_order_id: number | null;
  original_extraction: PurchaseOrder | null;
  purchase_order: PurchaseOrder | null;
  validation: { status: string; issues: ValidationIssue[] } | null;
  approval: string | null;
  approval_reason: string | null;
};

type DatabaseTableKey =
  | "documents"
  | "purchase_orders"
  | "validation_results"
  | "suppliers"
  | "products"
  | "approvals";

type DatabaseRow = Record<string, unknown>;
type DatabaseSnapshot = Record<DatabaseTableKey, DatabaseRow[]>;

const DATABASE_TABLES: {
  key: DatabaseTableKey;
  label: string;
  columns: { key: string; label: string }[];
}[] = [
  {
    key: "documents",
    label: "Documents",
    columns: [
      { key: "id", label: "ID" },
      { key: "original_filename", label: "File name" },
      { key: "status", label: "Status" },
      { key: "error_message", label: "Error" },
      { key: "created_at", label: "Created" },
    ],
  },
  {
    key: "purchase_orders",
    label: "Purchase orders",
    columns: [
      { key: "id", label: "ID" },
      { key: "document_id", label: "Document ID" },
      { key: "document", label: "Document" },
      { key: "original_extraction", label: "Original extraction" },
      { key: "corrected_data", label: "Corrected data" },
    ],
  },
  {
    key: "validation_results",
    label: "Validations",
    columns: [
      { key: "id", label: "ID" },
      { key: "document_id", label: "Document ID" },
      { key: "document", label: "Document" },
      { key: "result", label: "Result" },
      { key: "created_at", label: "Created" },
    ],
  },
  {
    key: "suppliers",
    label: "Suppliers",
    columns: [
      { key: "id", label: "ID" },
      { key: "name", label: "Name" },
      { key: "address", label: "Address" },
      { key: "gstin", label: "GSTIN" },
    ],
  },
  {
    key: "products",
    label: "Products",
    columns: [
      { key: "code", label: "Code" },
      { key: "description", label: "Description" },
      { key: "unit_price", label: "Unit price" },
      { key: "currency", label: "Currency" },
    ],
  },
  {
    key: "approvals",
    label: "Approvals",
    columns: [
      { key: "id", label: "ID" },
      { key: "document_id", label: "Document ID" },
      { key: "document", label: "Document" },
      { key: "decision", label: "Decision" },
      { key: "reason", label: "Reason" },
      { key: "created_at", label: "Created" },
    ],
  },
];

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, init);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail ?? message;
    } catch {
      // Keep the HTTP status when the server response is not JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

function displayValue(value: string | number | null | undefined) {
  return value === null || value === undefined || value === "" ? "" : String(value);
}

function StatusBadge({ value }: { value: string | null }) {
  const status = (value ?? "pending").toLowerCase();
  return <span className={`badge badge-${status}`}>{value ?? "Pending"}</span>;
}

function DatabaseCell({ value }: { value: unknown }) {
  if (value === null || value === undefined || value === "") {
    return <span className="database-null">—</span>;
  }
  if (typeof value === "object") {
    return (
      <details className="database-json">
        <summary>View JSON</summary>
        <pre>{JSON.stringify(value, null, 2)}</pre>
      </details>
    );
  }
  return String(value);
}

function DatabaseBrowser({
  data,
  activeTable,
  loading,
  onSelectTable,
  onRefresh,
}: {
  data: DatabaseSnapshot | null;
  activeTable: DatabaseTableKey;
  loading: boolean;
  onSelectTable: (table: DatabaseTableKey) => void;
  onRefresh: () => void;
}) {
  const tableConfig = DATABASE_TABLES.find((table) => table.key === activeTable)!;
  const rows = data?.[activeTable] ?? [];

  return (
    <section className="database-panel">
      <div className="database-heading">
        <div>
          <p className="eyebrow">SQLITE CONTENTS</p>
          <h2>Database tables</h2>
          <p>Read-only view of the records currently stored by the app.</p>
        </div>
        <button className="button button-secondary" type="button" disabled={loading} onClick={onRefresh}>
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </div>
      <div className="database-tabs" role="tablist" aria-label="Database tables">
        {DATABASE_TABLES.map((table) => (
          <button
            type="button"
            role="tab"
            aria-selected={activeTable === table.key}
            className={`database-tab ${activeTable === table.key ? "active" : ""}`}
            key={table.key}
            onClick={() => onSelectTable(table.key)}
          >
            {table.label}
            <span>{data?.[table.key].length ?? "—"}</span>
          </button>
        ))}
      </div>
      <div className="database-table-heading">
        <div>
          <h3>{tableConfig.label}</h3>
          <span>{rows.length} {rows.length === 1 ? "row" : "rows"}</span>
        </div>
        <span className="read-only-label">Read only</span>
      </div>
      {loading && !data ? (
        <div className="database-empty">Loading database records…</div>
      ) : rows.length === 0 ? (
        <div className="database-empty">This table has no records yet.</div>
      ) : (
        <div className="database-grid-scroll">
          <table className="database-grid">
            <thead>
              <tr>
                {tableConfig.columns.map((column) => (
                  <th key={column.key}>{column.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => (
                <tr key={String(row.id ?? row.code ?? index)}>
                  {tableConfig.columns.map((column) => (
                    <td key={column.key}>
                      <DatabaseCell value={row[column.key]} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function Home() {
  const [view, setView] = useState<"review" | "database">("review");
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [database, setDatabase] = useState<DatabaseSnapshot | null>(null);
  const [activeTable, setActiveTable] = useState<DatabaseTableKey>("documents");
  const [databaseLoading, setDatabaseLoading] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [order, setOrder] = useState<PurchaseOrder | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refreshDocuments = useCallback(async () => {
    const result = await request<DocumentSummary[]>("/api/documents");
    setDocuments(result);
  }, []);

  const refreshDatabase = useCallback(async () => {
    setDatabaseLoading(true);
    try {
      const result = await request<DatabaseSnapshot>("/api/database");
      setDatabase(result);
    } finally {
      setDatabaseLoading(false);
    }
  }, []);

  const refreshDetail = useCallback(async (id: string) => {
    const result = await request<DocumentDetail>(`/api/documents/${id}`);
    setDetail(result);
    setOrder(result.purchase_order);
  }, []);

  useEffect(() => {
    refreshDocuments().catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Could not load documents");
    });
  }, [refreshDocuments]);

  useEffect(() => {
    if (view === "database") {
      refreshDatabase().catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : "Could not load database");
      });
    }
  }, [view, refreshDatabase]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      setOrder(null);
      return;
    }
    refreshDetail(selectedId).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Could not load document");
    });
  }, [selectedId, refreshDetail]);

  const pendingCount = useMemo(
    () => documents.filter((document) => document.approval_status === "pending").length,
    [documents],
  );

  async function runAction(action: () => Promise<void>, successMessage: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      if (selectedId) await refreshDetail(selectedId);
      await refreshDocuments();
      setNotice(successMessage);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The action failed");
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    await runAction(async () => {
      const form = new FormData();
      form.append("file", file);
      const uploaded = await request<DocumentDetail>("/api/documents", {
        method: "POST",
        body: form,
      });
      await refreshDocuments();
      setSelectedId(uploaded.id);
      setDetail(uploaded);
      setOrder(uploaded.purchase_order);
    }, "PDF uploaded. Run extraction to begin review.");
  }

  function updateOrder<K extends keyof PurchaseOrder>(
    key: K,
    value: PurchaseOrder[K],
  ) {
    setOrder((current) => (current ? { ...current, [key]: value } : current));
  }

  function updateLineItem<K extends keyof LineItem>(
    index: number,
    key: K,
    value: LineItem[K],
  ) {
    setOrder((current) => {
      if (!current) return current;
      const lineItems = current.line_items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [key]: value } : item,
      );
      return { ...current, line_items: lineItems };
    });
  }

  function numericValue(value: string): number | null {
    if (!value.trim()) return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }

  const canApprove =
    !!order &&
    !!detail?.validation &&
    JSON.stringify(order) === JSON.stringify(detail.purchase_order) &&
    !detail.validation.issues.some((issue) => issue.severity === "ERROR");

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="/">
          <span className="brand-mark">PO</span>
          <span>Procure<span className="brand-light">Flow</span></span>
        </a>
        <div className="topbar-right">
          <span className="local-indicator"><i /> Local workspace</span>
          <div className="view-switch" aria-label="Application view">
            <button
              type="button"
              className={view === "review" ? "active" : ""}
              onClick={() => setView("review")}
            >
              Review
            </button>
            <button
              type="button"
              className={view === "database" ? "active" : ""}
              onClick={() => {
                setError("");
                setView("database");
              }}
            >
              Database
            </button>
          </div>
          <a className="export-link" href={`${API_URL}/api/exports/approved.csv`}>
            Export approved CSV
          </a>
          <a className="export-link" href={`${API_URL}/api/exports/approved.json`}>
            JSON
          </a>
        </div>
      </header>

      <section className="page-heading">
        <div>
          <p className="eyebrow">
            {view === "review" ? "PURCHASE ORDER WORKSPACE" : "DATABASE BROWSER"}
          </p>
          <h1>{view === "review" ? "Document review" : "Current database"}</h1>
          <p className="subheading">
            {view === "review"
              ? "Extract, validate, and review purchase orders before approval."
              : "Browse the current documents, extracted data, and reference tables."}
          </p>
        </div>
        {view === "review" && (
          <label className={`upload-button ${busy ? "disabled" : ""}`}>
            <span>＋</span> Upload purchase order
            <input
              type="file"
              accept="application/pdf,.pdf"
              disabled={busy}
              onChange={uploadFile}
            />
          </label>
        )}
      </section>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {notice && <div className="alert alert-success" role="status">{notice}</div>}

      {view === "database" ? (
        <DatabaseBrowser
          data={database}
          activeTable={activeTable}
          loading={databaseLoading}
          onSelectTable={setActiveTable}
          onRefresh={() => {
            setError("");
            refreshDatabase().catch((reason: unknown) => {
              setError(reason instanceof Error ? reason.message : "Could not refresh database");
            });
          }}
        />
      ) : (
      <section className="workspace">
        <aside className="document-panel">
          <div className="panel-heading">
            <div>
              <h2>Documents</h2>
              <p>{documents.length} total · {pendingCount} pending review</p>
            </div>
            <button
              className="icon-button"
              type="button"
              aria-label="Refresh documents"
              onClick={() => refreshDocuments().catch((reason: unknown) =>
                setError(reason instanceof Error ? reason.message : "Refresh failed"))}
            >
              ↻
            </button>
          </div>
          <div className="document-list">
            {documents.length === 0 && (
              <div className="empty-list">
                <span className="empty-icon">▤</span>
                <strong>No documents yet</strong>
                <span>Upload a PDF to get started.</span>
              </div>
            )}
            {documents.map((document) => (
              <button
                type="button"
                key={document.id}
                className={`document-card ${selectedId === document.id ? "selected" : ""}`}
                onClick={() => {
                  setError("");
                  setNotice("");
                  setSelectedId(document.id);
                }}
              >
                <span className="pdf-icon">PDF</span>
                <span className="document-card-content">
                  <strong>{document.po_number || document.filename}</strong>
                  <span className="document-filename">{document.filename}</span>
                  <span className="document-badges">
                    <StatusBadge value={document.status} />
                    <StatusBadge value={document.validation_status} />
                  </span>
                </span>
                <span className="card-chevron">›</span>
              </button>
            ))}
          </div>
        </aside>

        <section className="review-panel">
          {!detail && (
            <div className="review-empty">
              <div className="empty-icon large">▤</div>
              <h2>Select a document to review</h2>
              <p>Choose a purchase order from the list or upload a PDF.</p>
            </div>
          )}

          {detail && (
            <>
              <div className="review-heading">
                <div>
                  <p className="eyebrow">DOCUMENT REVIEW</p>
                  <h2>{detail.purchase_order?.po_number || detail.filename}</h2>
                  <p>{detail.filename}</p>
                </div>
                <div className="review-heading-actions">
                  {detail.status !== "processed" && (
                    <button
                      className="button button-primary"
                      disabled={busy}
                      onClick={() =>
                        runAction(async () => {
                          await request(`/api/documents/${detail.id}/process`, {
                            method: "POST",
                          });
                        }, "Extraction and validation complete.")
                      }
                    >
                      {busy ? "Processing…" : "Run extraction"}
                    </button>
                  )}
                  {detail.status === "processed" && (
                    <span className="processed-label"><i /> Processed</span>
                  )}
                </div>
              </div>

              {detail.error_message && (
                <div className="alert alert-error">{detail.error_message}</div>
              )}

              <div className="review-content">
                <div className="pdf-viewer">
                  <div className="section-title">
                    <h3>Original PDF</h3>
                    <a href={`${API_URL}${detail.pdf_url}`} target="_blank" rel="noreferrer">
                      Open ↗
                    </a>
                  </div>
                  <iframe
                    title={`PDF preview: ${detail.filename}`}
                    src={`${API_URL}${detail.pdf_url}`}
                  />
                </div>

                <div className="editor">
                  {!order && (
                    <div className="editor-empty">
                      <h3>Extraction not run</h3>
                      <p>Run extraction to populate purchase-order fields.</p>
                      <span>
                        Requires Ollama running with <code>qwen2.5:3b</code>.
                      </span>
                    </div>
                  )}

                  {order && (
                    <>
                      <div className="section-title editor-title">
                        <div>
                          <h3>Purchase order details</h3>
                          <p>Review and correct extracted values.</p>
                        </div>
                        <StatusBadge value={detail.validation?.status ?? null} />
                      </div>

                      <div className="field-grid">
                        <label>
                          PO number
                          <input
                            value={displayValue(order.po_number)}
                            onChange={(event) => updateOrder("po_number", event.target.value || null)}
                          />
                        </label>
                        <label>
                          PO date
                          <input
                            type="date"
                            value={displayValue(order.po_date)}
                            onChange={(event) => updateOrder("po_date", event.target.value || null)}
                          />
                        </label>
                        <label>
                          Delivery date
                          <input
                            type="date"
                            value={displayValue(order.delivery_date)}
                            onChange={(event) => updateOrder("delivery_date", event.target.value || null)}
                          />
                        </label>
                        <label>
                          Currency
                          <input
                            value={displayValue(order.currency)}
                            onChange={(event) => updateOrder("currency", event.target.value || null)}
                          />
                        </label>
                        <label>
                          Supplier
                          <input
                            value={displayValue(order.supplier_name)}
                            onChange={(event) => updateOrder("supplier_name", event.target.value || null)}
                          />
                        </label>
                        <label>
                          GSTIN
                          <input
                            value={displayValue(order.supplier_gstin)}
                            onChange={(event) => updateOrder("supplier_gstin", event.target.value || null)}
                          />
                        </label>
                        <label className="full-width">
                          Supplier address
                          <input
                            value={displayValue(order.supplier_address)}
                            onChange={(event) => updateOrder("supplier_address", event.target.value || null)}
                          />
                        </label>
                      </div>

                      <div className="section-title line-title">
                        <h3>Line items <span>{order.line_items.length}</span></h3>
                        <button
                          className="text-button"
                          type="button"
                          onClick={() => updateOrder("line_items", [
                            ...order.line_items,
                            {
                              item_code: null,
                              description: "",
                              quantity: null,
                              unit: null,
                              unit_price: null,
                              tax_rate: null,
                              line_total: null,
                            },
                          ])}
                        >
                          + Add line
                        </button>
                      </div>
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>Item code</th>
                              <th>Description</th>
                              <th>Qty</th>
                              <th>Unit</th>
                              <th>Price</th>
                              <th>Tax %</th>
                              <th>Total</th>
                              <th />
                            </tr>
                          </thead>
                          <tbody>
                            {order.line_items.map((item, index) => (
                              <tr key={`${index}-${item.item_code}`}>
                                <td><input aria-label="Item code" value={displayValue(item.item_code)} onChange={(event) => updateLineItem(index, "item_code", event.target.value || null)} /></td>
                                <td><input aria-label="Description" value={displayValue(item.description)} onChange={(event) => updateLineItem(index, "description", event.target.value || null)} /></td>
                                <td><input aria-label="Quantity" type="number" step="any" value={displayValue(item.quantity)} onChange={(event) => updateLineItem(index, "quantity", numericValue(event.target.value))} /></td>
                                <td><input aria-label="Unit" value={displayValue(item.unit)} onChange={(event) => updateLineItem(index, "unit", event.target.value || null)} /></td>
                                <td><input aria-label="Unit price" type="number" step="any" value={displayValue(item.unit_price)} onChange={(event) => updateLineItem(index, "unit_price", numericValue(event.target.value))} /></td>
                                <td><input aria-label="Tax rate" type="number" step="any" value={displayValue(item.tax_rate)} onChange={(event) => updateLineItem(index, "tax_rate", numericValue(event.target.value))} /></td>
                                <td><input aria-label="Line total" type="number" step="any" value={displayValue(item.line_total)} onChange={(event) => updateLineItem(index, "line_total", numericValue(event.target.value))} /></td>
                                <td>
                                  <button
                                    className="remove-line"
                                    type="button"
                                    aria-label="Remove line item"
                                    onClick={() => updateOrder("line_items", order.line_items.filter((_, itemIndex) => itemIndex !== index))}
                                  >
                                    ×
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      <div className="totals-grid">
                        {(["subtotal", "tax_total", "grand_total"] as const).map((field) => (
                          <label key={field}>
                            {field.replaceAll("_", " ")}
                            <input
                              type="number"
                              step="any"
                              value={displayValue(order[field])}
                              onChange={(event) => updateOrder(field, numericValue(event.target.value))}
                            />
                          </label>
                        ))}
                      </div>

                      {detail.validation && (
                        <section className="validation-section">
                          <div className="section-title">
                            <h3>Validation results</h3>
                            <StatusBadge value={detail.validation.status} />
                          </div>
                          {detail.validation.issues.length === 0 ? (
                            <p className="all-clear">All checks passed.</p>
                          ) : (
                            <ul className="issue-list">
                              {detail.validation.issues.map((issue, index) => (
                                <li className={`issue issue-${issue.severity.toLowerCase()}`} key={`${issue.code}-${index}`}>
                                  <span className="issue-mark">{issue.severity === "ERROR" ? "!" : "·"}</span>
                                  <span>
                                    <strong>{issue.code.replaceAll("_", " ")}</strong>
                                    <span>{issue.message}</span>
                                  </span>
                                </li>
                              ))}
                            </ul>
                          )}
                        </section>
                      )}

                      <div className="action-bar">
                        <span>
                          {detail.approval
                            ? `Decision: ${detail.approval}`
                            : "Changes are revalidated when saved."}
                        </span>
                        <div>
                          <button
                            className="button button-secondary"
                            disabled={busy || detail.status !== "processed"}
                            onClick={() =>
                              runAction(async () => {
                                await request(`/api/documents/${detail.id}/purchase-order`, {
                                  method: "PUT",
                                  headers: { "Content-Type": "application/json" },
                                  body: JSON.stringify(order),
                                });
                              }, "Changes saved and validation rerun.")
                            }
                          >
                            Save & validate
                          </button>
                          <button
                            className="button button-reject"
                            disabled={busy || !detail.purchase_order}
                            onClick={() => {
                              const reason = window.prompt("Optional rejection reason:") ?? "";
                              runAction(async () => {
                                await request(`/api/documents/${detail.id}/decision`, {
                                  method: "POST",
                                  headers: { "Content-Type": "application/json" },
                                  body: JSON.stringify({ decision: "rejected", reason: reason || null }),
                                });
                              }, "Purchase order rejected.");
                            }}
                          >
                            Reject
                          </button>
                          <button
                            className="button button-primary"
                            disabled={busy || !canApprove}
                            title={!canApprove ? "Resolve blocking errors before approval" : ""}
                            onClick={() =>
                              runAction(async () => {
                                await request(`/api/documents/${detail.id}/decision`, {
                                  method: "POST",
                                  headers: { "Content-Type": "application/json" },
                                  body: JSON.stringify({ decision: "approved" }),
                                });
                              }, "Purchase order approved.")
                            }
                          >
                            Approve
                          </button>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </div>
            </>
          )}
        </section>
      </section>
      )}
    </main>
  );
}
