export type DocType = "invoice" | "contract";
export type DocStatus = "pending" | "needs_review" | "approved";
export type CheckSeverity = "ok" | "warning" | "error";

export interface LeafField<T = string | number | null> {
  value: T;
  source_quote: string;
}

export interface ReconcileCheck {
  code: string;
  label: string;
  severity: CheckSeverity;
  detail: string;
  field_path?: string | null;
}

export interface VaultEntry {
  token: string;
  kind: string;
  value: string;
}

export interface AuditLogEntry {
  timestamp: string;
  action: string;
  detail: string;
}

export interface SystemStatus {
  storage: string;
  supabase_sync: boolean;
  vault_encrypted: boolean;
  api_token_required: boolean;
  extractor_default: string;
  llm_model: string | null;
  ocr_ready: boolean;
  n8n_webhook_enabled: boolean;
  documents_count: number;
}

export interface DocumentSummary {
  doc_id: string;
  filename: string;
  doc_type: DocType;
  partner: string;
  total_amount: number;
  status: DocStatus;
  pii_count: number;
  error_count: number;
  warning_count: number;
  extractor_used: string;
  is_scan: boolean;
  created_at: string;
}

export interface DocumentDetail {
  doc_id: string;
  filename: string;
  doc_type: DocType;
  partner: string;
  total_amount: number;
  status: DocStatus;
  extractor_used: string;
  is_scan: boolean;
  has_file: boolean;
  created_at: string;
  approved_at: string | null;
  raw_text: string;
  masked_text: string;
  fields: Record<string, unknown>;
  masked_fields: Record<string, unknown>;
  vault: VaultEntry[];
  checks: ReconcileCheck[];
  audit_logs: AuditLogEntry[];
}

export function unwrapLeaf<T = unknown>(node: unknown): T {
  if (node && typeof node === "object" && "value" in node && "source_quote" in node) {
    return (node as LeafField<T>).value;
  }
  return node as T;
}

export function getSourceQuote(node: unknown): string {
  if (node && typeof node === "object" && "source_quote" in node) {
    return String((node as LeafField).source_quote ?? "");
  }
  return "";
}

export function formatVnd(amount: number): string {
  return `${Math.round(amount || 0).toLocaleString("vi-VN")} đ`;
}
