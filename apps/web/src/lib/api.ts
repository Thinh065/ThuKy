import type { DocumentDetail, DocumentSummary, SystemStatus } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
const API_TOKEN = process.env.NEXT_PUBLIC_API_TOKEN || "";

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const base: Record<string, string> = { ...(extra ?? {}) };
  if (API_TOKEN) base["x-api-key"] = API_TOKEN;
  return base;
}

async function parseError(res: Response): Promise<string> {
  const raw = await res.text().catch(() => res.statusText);
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    if (typeof parsed.detail === "string" && parsed.detail.trim()) {
      return parsed.detail;
    }
  } catch {
    // plain text fallback
  }
  return raw || `HTTP ${res.status}`;
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  return (await res.json()) as T;
}

export async function getSystemStatus(): Promise<SystemStatus> {
  const res = await fetch(`${API_BASE}/api/config/status`, {
    cache: "no-store",
    headers: authHeaders(),
  });
  return parseJson<SystemStatus>(res);
}

export async function listDocuments(): Promise<DocumentSummary[]> {
  const res = await fetch(`${API_BASE}/api/documents`, {
    cache: "no-store",
    headers: authHeaders(),
  });
  return parseJson<DocumentSummary[]>(res);
}

export async function getDocument(docId: string): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    cache: "no-store",
    headers: authHeaders(),
  });
  return parseJson<DocumentDetail>(res);
}

export async function uploadDocumentFile(file: File): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE}/api/documents/upload`, {
    method: "POST",
    headers: authHeaders({
      "x-filename": encodeURIComponent(file.name),
      "content-type": file.type || "application/pdf",
    }),
    body: file,
  });
  return parseJson<DocumentDetail>(res);
}

export async function uploadRawText(filename: string, rawText: string): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE}/api/documents/upload`, {
    method: "POST",
    headers: authHeaders({ "content-type": "application/json" }),
    body: JSON.stringify({ filename, raw_text: rawText }),
  });
  return parseJson<DocumentDetail>(res);
}

export async function patchDocumentFields(
  docId: string,
  fields: Record<string, unknown>,
): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    method: "PATCH",
    headers: authHeaders({ "content-type": "application/json" }),
    body: JSON.stringify({ fields }),
  });
  return parseJson<DocumentDetail>(res);
}

export async function approveDocument(docId: string): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}/approve`, {
    method: "POST",
    headers: authHeaders(),
  });
  return parseJson<DocumentDetail>(res);
}

export async function deleteDocument(docId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  await parseJson<{ deleted: boolean }>(res);
}

export async function fetchDocumentFileBlobUrl(
  docId: string,
  signal?: AbortSignal,
): Promise<{ url: string; contentType: string }> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}/file`, {
    cache: "no-store",
    headers: authHeaders(),
    signal,
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  const contentType = res.headers.get("content-type") || "application/octet-stream";
  const blob = await res.blob();
  return { url: URL.createObjectURL(blob), contentType };
}

export async function downloadDocumentExport(
  docId: string,
  format: "docx" | "csv" | "json",
  masked = false,
): Promise<void> {
  const qs = masked ? "?masked=true" : "";
  const res = await fetch(
    `${API_BASE}/api/documents/${encodeURIComponent(docId)}/export/${format}${qs}`,
    {
      cache: "no-store",
      headers: authHeaders(),
    },
  );
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  const blob = await res.blob();
  const suffix = masked ? "-masked" : "";
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${docId}${suffix}.${format}`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
