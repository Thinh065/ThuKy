"use client";

import { useRef, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Download, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { downloadDocumentExport } from "@/lib/api";
import type { DocumentDetail, ReconcileCheck } from "@/lib/types";
import { getSourceQuote, unwrapLeaf } from "@/lib/types";
import { CountUpVnd } from "./count-up";

interface FieldSpec {
  path: string[];
  label: string;
  mono?: boolean;
  pii?: boolean;
  numeric?: boolean;
}

interface SectionSpec {
  title: string;
  fields: FieldSpec[];
}

const INVOICE_SECTIONS: SectionSpec[] = [
  {
    title: "Định danh hóa đơn",
    fields: [
      { path: ["series"], label: "Ký hiệu", mono: true },
      { path: ["number"], label: "Số hóa đơn", mono: true },
      { path: ["issue_date"], label: "Ngày phát hành", mono: true },
      { path: ["payment_method"], label: "Thanh toán", mono: true },
    ],
  },
  {
    title: "Đơn vị bán hàng",
    fields: [
      { path: ["seller", "company"], label: "Tên đơn vị" },
      { path: ["seller", "tax_code"], label: "Mã số thuế", mono: true, pii: true },
      { path: ["seller", "phone"], label: "Điện thoại", mono: true, pii: true },
      { path: ["seller", "email"], label: "Email", mono: true, pii: true },
      { path: ["seller", "bank_account"], label: "Số tài khoản", mono: true, pii: true },
      { path: ["seller", "address"], label: "Địa chỉ", pii: true },
    ],
  },
  {
    title: "Người mua và ký xác nhận",
    fields: [
      { path: ["buyer_name"], label: "Người mua hàng", pii: true },
      { path: ["buyer", "company"], label: "Đơn vị mua" },
      { path: ["buyer", "tax_code"], label: "MST bên mua", mono: true, pii: true },
      { path: ["buyer", "address"], label: "Địa chỉ mua", pii: true },
      { path: ["seller_signer"], label: "Người bán ký", pii: true },
    ],
  },
];

const CONTRACT_SECTIONS: SectionSpec[] = [
  {
    title: "Thông tin hợp đồng",
    fields: [
      { path: ["contract_number"], label: "Số hợp đồng", mono: true },
      { path: ["contract_type"], label: "Loại hợp đồng", mono: true },
      { path: ["sign_date"], label: "Ngày ký", mono: true },
      { path: ["start_date"], label: "Ngày bắt đầu", mono: true },
      { path: ["end_date"], label: "Ngày kết thúc", mono: true },
      { path: ["payment_days"], label: "Hạn thanh toán (ngày)", mono: true, numeric: true },
      { path: ["penalty_rate"], label: "Phạt vi phạm (%)", mono: true, numeric: true },
      { path: ["subject"], label: "Nội dung" },
    ],
  },
  {
    title: "Bên A (Bên mua / Sử dụng)",
    fields: [
      { path: ["party_a", "company"], label: "Tên đơn vị" },
      { path: ["party_a", "tax_code"], label: "Mã số thuế", mono: true, pii: true },
      { path: ["party_a", "representative"], label: "Người đại diện", pii: true },
      { path: ["party_a", "id_number"], label: "Số CCCD", mono: true, pii: true },
      { path: ["party_a", "phone"], label: "Điện thoại", mono: true, pii: true },
      { path: ["party_a", "bank_account"], label: "Số tài khoản", mono: true, pii: true },
    ],
  },
  {
    title: "Bên B (Bên bán / Cung cấp)",
    fields: [
      { path: ["party_b", "company"], label: "Tên đơn vị" },
      { path: ["party_b", "tax_code"], label: "Mã số thuế", mono: true, pii: true },
      { path: ["party_b", "representative"], label: "Người đại diện", pii: true },
      { path: ["party_b", "id_number"], label: "Số CCCD", mono: true, pii: true },
      { path: ["party_b", "phone"], label: "Điện thoại", mono: true, pii: true },
      { path: ["party_b", "bank_account"], label: "Số tài khoản", mono: true, pii: true },
    ],
  },
];

function readPath(obj: Record<string, unknown>, path: string[]): unknown {
  let cur: unknown = obj;
  for (const key of path) {
    if (!cur || typeof cur !== "object") return undefined;
    cur = (cur as Record<string, unknown>)[key];
  }
  return cur;
}

function writePath(
  obj: Record<string, unknown>,
  path: string[],
  nextVal: string | number,
): Record<string, unknown> {
  const clone = structuredClone(obj);
  let cur: Record<string, unknown> = clone;
  for (let i = 0; i < path.length - 1; i++) {
    const k = path[i];
    if (!cur[k] || typeof cur[k] !== "object") cur[k] = {};
    cur = cur[k] as Record<string, unknown>;
  }
  const leafKey = path[path.length - 1];
  const existing = cur[leafKey];
  if (existing && typeof existing === "object" && "value" in existing) {
    cur[leafKey] = { ...(existing as Record<string, unknown>), value: nextVal };
  } else {
    cur[leafKey] = { value: nextVal, source_quote: "" };
  }
  return clone;
}

function norm(s: string): string {
  return s.replace(/\s+/g, " ").trim().toLowerCase();
}

interface ExtractionInspectorProps {
  doc: DocumentDetail;
  piiMasked: boolean;
  activeQuote: string;
  saving: boolean;
  onFocusQuote: (quote: string) => void;
  onUpdateFields: (fields: Record<string, unknown>) => void;
  onApprove: () => void;
  onNext: () => void;
}

export function ExtractionInspector({
  doc,
  piiMasked,
  activeQuote,
  saving,
  onFocusQuote,
  onUpdateFields,
  onApprove,
  onNext,
}: ExtractionInspectorProps) {
  const [exporting, setExporting] = useState<"docx" | "csv" | "json" | null>(null);
  const bodyRef = useRef<HTMLDivElement | null>(null);

  const sections = doc.doc_type === "invoice" ? INVOICE_SECTIONS : CONTRACT_SECTIONS;
  const sourceFields = piiMasked ? doc.masked_fields : doc.fields;

  const checkByPath = new Map<string, ReconcileCheck>();
  for (const c of doc.checks) {
    if (c.field_path) checkByPath.set(c.field_path, c);
  }

  const items = Array.isArray(doc.fields.items)
    ? (doc.fields.items as Array<Record<string, unknown>>)
    : [];

  // Phím Enter xác nhận trường hiện tại và nhảy tới ô nhập kế tiếp (DESIGN.md §5)
  const handleEnterAdvance = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter" || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    const container = bodyRef.current;
    if (!container) return;
    const inputs = Array.from(
      container.querySelectorAll<HTMLInputElement>("input:not([readonly]):not(:disabled)"),
    );
    const idx = inputs.indexOf(e.currentTarget);
    if (idx >= 0 && idx + 1 < inputs.length) {
      inputs[idx + 1].focus();
      inputs[idx + 1].select();
    }
  };

  const handleExport = async (format: "docx" | "csv" | "json") => {
    setExporting(format);
    try {
      await downloadDocumentExport(doc.doc_id, format, piiMasked);
      toast.success(
        `Đã xuất ${doc.doc_id}${piiMasked ? "-masked" : ""}.${format}`,
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xuất tệp thất bại");
    } finally {
      setExporting(null);
    }
  };

  const handleItemChange = (
    idx: number,
    key: "description" | "unit" | "quantity" | "unit_price",
    raw: string,
  ) => {
    const clone = structuredClone(doc.fields);
    const list = (clone.items as Array<Record<string, unknown>>) ?? [];
    const row = list[idx];
    if (!row) return;
    const setLeaf = (k: string, v: string | number) => {
      const old = row[k];
      row[k] =
        old && typeof old === "object" && "value" in old
          ? { ...(old as Record<string, unknown>), value: v }
          : { value: v, source_quote: "" };
    };
    if (key === "quantity" || key === "unit_price") {
      setLeaf(key, Math.max(0, Number(raw) || 0));
      const qty = Number(unwrapLeaf(row.quantity) ?? 0);
      const price = Number(unwrapLeaf(row.unit_price) ?? 0);
      setLeaf("amount", qty * price);
    } else {
      setLeaf(key, raw);
    }
    onUpdateFields(clone);
  };

  const handleAddItem = () => {
    const clone = structuredClone(doc.fields);
    const list = Array.isArray(clone.items)
      ? (clone.items as Array<Record<string, unknown>>)
      : [];
    list.push({
      description: { value: "Mặt hàng mới", source_quote: "" },
      unit: { value: "Cái", source_quote: "" },
      quantity: { value: 1, source_quote: "" },
      unit_price: { value: 0, source_quote: "" },
      amount: { value: 0, source_quote: "" },
    });
    clone.items = list;
    onUpdateFields(clone);
  };

  const handleDeleteItem = (idx: number) => {
    const clone = structuredClone(doc.fields);
    const list = Array.isArray(clone.items)
      ? (clone.items as Array<Record<string, unknown>>)
      : [];
    list.splice(idx, 1);
    clone.items = list;
    onUpdateFields(clone);
  };

  const handleSyncTotals = () => {
    const clone = structuredClone(doc.fields);
    const list = (clone.items as Array<Record<string, unknown>>) ?? [];
    const subtotal = list.reduce((s, r) => s + Number(unwrapLeaf(r.amount) ?? 0), 0);
    const vatRate = Number(unwrapLeaf(clone.vat_rate) ?? 0);
    const vatAmount = Math.round((subtotal * vatRate) / 100);
    const total = subtotal + vatAmount;
    const setRoot = (k: string, v: number) => {
      const old = clone[k];
      clone[k] =
        old && typeof old === "object" && "value" in old
          ? { ...(old as Record<string, unknown>), value: v }
          : { value: v, source_quote: "tính lại theo bảng" };
    };
    setRoot("subtotal", subtotal);
    setRoot("vat_amount", vatAmount);
    setRoot("total", total);
    onUpdateFields(clone);
  };

  const errors = doc.checks.filter((c) => c.severity === "error");
  const warnings = doc.checks.filter((c) => c.severity === "warning");
  const activeNorm = norm(activeQuote);

  return (
    <section
      aria-label="Bảng trích xuất và đối soát trường"
      className="h-full bg-app flex flex-col overflow-hidden"
    >
      <div className="px-4 py-2.5 border-b border-hairline flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0 text-xs">
          <h2 className="font-semibold text-sm text-ink truncate">
            {doc.doc_type === "invoice" ? "Hóa đơn GTGT" : "Hợp đồng thương mại"}
          </h2>
          <span className="inline-flex items-center gap-1.5 text-xs text-secondary shrink-0">
            <span
              className="w-1.5 h-1.5 rounded-full shrink-0"
              style={{
                backgroundColor:
                  doc.status === "approved"
                    ? "var(--status-ok)"
                    : errors.length > 0 || doc.status === "needs_review"
                      ? "var(--status-err)"
                      : "var(--pii-border)",
              }}
              aria-hidden="true"
            />
            <span
              style={
                errors.length > 0 || doc.status === "needs_review"
                  ? { color: "var(--status-err)", fontWeight: 500 }
                  : undefined
              }
            >
              {doc.status === "approved"
                ? "Đã duyệt"
                : saving
                  ? "Đang lưu..."
                  : errors.length > 0 || doc.status === "needs_review"
                    ? "Cần kiểm"
                    : "Chờ duyệt"}
            </span>
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-xs shrink-0">
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("docx")}
            className="pressable h-7 px-2.5 rounded border border-hairline hover:bg-subtle inline-flex items-center gap-1 text-ink disabled:opacity-50"
            title={piiMasked ? "Xuất Word bản đã che PII" : "Xuất phiếu Word (.docx)"}
          >
            <Download className="w-3.5 h-3.5 text-secondary" aria-hidden="true" />
            <span>{exporting === "docx" ? "..." : "Word"}</span>
          </button>
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("csv")}
            className="pressable h-7 px-2.5 rounded border border-hairline hover:bg-subtle inline-flex items-center text-ink disabled:opacity-50"
            title="Xuất bảng Excel (.csv UTF-8 BOM)"
          >
            {exporting === "csv" ? "..." : "CSV"}
          </button>
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("json")}
            className="pressable h-7 px-2.5 rounded border border-hairline hover:bg-subtle inline-flex items-center font-mono text-secondary hover:text-ink disabled:opacity-50"
            title="Xuất JSON cấu trúc"
          >
            {exporting === "json" ? "..." : "JSON"}
          </button>
        </div>
      </div>

      <div ref={bodyRef} className="flex-1 overflow-y-auto px-4 py-3.5 space-y-5">
        {sections.map((sec) => (
          <div key={sec.title}>
            <h3 className="text-[13px] font-medium text-secondary mb-1.5">{sec.title}</h3>
            <div className="rounded-md border border-hairline bg-surface px-3 py-1">
              {sec.fields.map((field) => {
                const pathStr = field.path.join(".");
                const inputId = `field-${doc.doc_id}-${pathStr.replace(/\./g, "-")}`;
                const node = readPath(sourceFields, field.path);
                const rawVal = unwrapLeaf<string | number | null>(node);
                const displayVal = rawVal === null || rawVal === undefined ? "" : String(rawVal);
                const quote = getSourceQuote(node);
                const check = checkByPath.get(pathStr);

                const isHighlighted =
                  Boolean(activeNorm) &&
                  Boolean(quote) &&
                  (norm(quote).includes(activeNorm) || activeNorm.includes(norm(quote)));

                let dotColor = "var(--status-ok)";
                let dotTitle = "Trường đạt đối soát";
                if (check?.severity === "error") {
                  dotColor = "var(--status-err)";
                  dotTitle = check.detail;
                } else if (check?.severity === "warning") {
                  dotColor = "var(--pii-border)";
                  dotTitle = check.detail;
                } else if (field.pii) {
                  dotColor = "var(--pii-border)";
                  dotTitle = "Trường định danh PII được bảo vệ cục bộ";
                }

                const lockedByMask = piiMasked && field.pii;

                return (
                  <div
                    key={pathStr}
                    className={`grid grid-cols-[minmax(124px,34%)_minmax(0,1fr)] items-center gap-2 py-1 border-b border-hairline last:border-b-0 rounded transition-colors ${
                      isHighlighted ? "bg-accent/10 -mx-2 px-2" : ""
                    }`}
                  >
                    <label
                      htmlFor={inputId}
                      title={dotTitle}
                      className="text-[13px] text-secondary flex items-center gap-2 min-w-0"
                    >
                      <span
                        className="w-1.5 h-1.5 rounded-full shrink-0"
                        style={{ backgroundColor: dotColor }}
                        aria-hidden="true"
                      />
                      <span className="truncate">{field.label}</span>
                    </label>
                    <div className="min-w-0">
                      <input
                        id={inputId}
                        type={field.numeric && !lockedByMask ? "number" : "text"}
                        value={displayVal}
                        title={displayVal || undefined}
                        readOnly={Boolean(lockedByMask)}
                        aria-invalid={check?.severity === "error" ? true : undefined}
                        onFocus={() => quote && onFocusQuote(quote)}
                        onKeyDown={handleEnterAdvance}
                        onChange={(e) => {
                          const v = field.numeric ? Number(e.target.value) || 0 : e.target.value;
                          onUpdateFields(writePath(doc.fields, field.path, v));
                        }}
                        className={`w-full bg-transparent border border-transparent hover:border-hairline focus:border-accent focus:bg-app rounded px-2 py-1 text-sm text-ink outline-none transition-colors ${
                          field.mono || lockedByMask ? "font-mono tabular-nums" : ""
                        }`}
                        style={
                          lockedByMask ? { color: "var(--pii-fg)", fontWeight: 600 } : undefined
                        }
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))}

        {doc.doc_type === "invoice" && (
          <div>
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <h3 className="text-[13px] font-medium text-secondary">
                Bảng hàng hóa (sửa trực tiếp)
              </h3>
              <div className="flex items-center gap-2 text-xs shrink-0">
                <span className="font-mono tabular-nums text-muted">
                  VAT {String(unwrapLeaf(doc.fields.vat_rate) ?? 0)}%
                </span>
                <button
                  type="button"
                  onClick={handleAddItem}
                  className="pressable h-7 px-2.5 rounded border border-hairline bg-surface hover:bg-subtle inline-flex items-center gap-1 text-ink"
                >
                  <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Thêm dòng</span>
                </button>
              </div>
            </div>
            <div className="rounded-md border border-hairline bg-surface px-2.5 py-1 overflow-x-auto">
              <table className="w-full min-w-[420px] border-collapse text-[13px]">
                <thead className="text-secondary text-xs">
                  <tr>
                    <th className="py-2 text-left font-medium">Mặt hàng</th>
                    <th className="py-2 text-right font-medium w-16">SL</th>
                    <th className="py-2 text-right font-medium w-28">Đơn giá</th>
                    <th className="py-2 text-right font-medium w-28">Thành tiền</th>
                    <th className="py-2 w-8" aria-label="Thao tác" />
                  </tr>
                </thead>
                <tbody>
                  {items.length === 0 ? (
                    <tr className="border-t border-hairline">
                      <td colSpan={5} className="py-4 text-center text-xs text-muted">
                        Chưa có dòng hàng hóa — bấm &ldquo;Thêm dòng&rdquo; để bổ sung.
                      </td>
                    </tr>
                  ) : (
                    items.map((row, idx) => {
                      const desc = String(unwrapLeaf(row.description) ?? "");
                      const qty = Number(unwrapLeaf(row.quantity) ?? 0);
                      const price = Number(unwrapLeaf(row.unit_price) ?? 0);
                      const amt = Number(unwrapLeaf(row.amount) ?? 0);
                      const q = getSourceQuote(row.description);
                      return (
                        <tr
                          key={idx}
                          onClick={() => q && onFocusQuote(q)}
                          className="border-t border-hairline group"
                        >
                          <td className="py-1 pr-1">
                            <input
                              type="text"
                              aria-label={`Tên mặt hàng dòng ${idx + 1}`}
                              value={desc}
                              onKeyDown={handleEnterAdvance}
                              onChange={(e) => handleItemChange(idx, "description", e.target.value)}
                              className="w-full bg-transparent border border-transparent hover:border-hairline focus:border-accent rounded px-1.5 py-1 text-[13px] text-ink outline-none"
                            />
                          </td>
                          <td className="py-1">
                            <input
                              type="number"
                              min={0}
                              aria-label={`Số lượng dòng ${idx + 1}`}
                              value={qty}
                              onKeyDown={handleEnterAdvance}
                              onChange={(e) => handleItemChange(idx, "quantity", e.target.value)}
                              className="w-full bg-transparent border border-transparent hover:border-hairline focus:border-accent rounded px-1.5 py-1 text-right font-mono tabular-nums text-[13px] outline-none"
                            />
                          </td>
                          <td className="py-1">
                            <input
                              type="number"
                              step={1000}
                              aria-label={`Đơn giá dòng ${idx + 1}`}
                              value={price}
                              onKeyDown={handleEnterAdvance}
                              onChange={(e) => handleItemChange(idx, "unit_price", e.target.value)}
                              className="w-full bg-transparent border border-transparent hover:border-hairline focus:border-accent rounded px-1.5 py-1 text-right font-mono tabular-nums text-[13px] outline-none"
                            />
                          </td>
                          <td className="py-1 text-right font-mono tabular-nums text-ink pr-1">
                            {amt.toLocaleString("vi-VN")}
                          </td>
                          <td className="py-1 text-right">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleDeleteItem(idx);
                              }}
                              aria-label={`Xóa dòng hàng ${idx + 1}`}
                              className="pressable opacity-0 group-hover:opacity-100 focus-visible:opacity-100 p-1 rounded hover:bg-subtle text-secondary hover:text-ink transition-opacity"
                              title="Xóa dòng"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Sticky Reconciliation Footer */}
      <footer className="border-t border-hairline bg-surface px-4 py-3 space-y-2.5 shrink-0">
        {errors.length > 0 ? (
          <div
            role="alert"
            className="px-3 py-2 rounded-md border text-xs flex items-center justify-between gap-2"
            style={{
              borderColor: "var(--status-err)",
              background: "color-mix(in srgb, var(--status-err) 8%, transparent)",
              color: "var(--status-err)",
            }}
          >
            <span className="flex items-center gap-2 min-w-0">
              <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span className="truncate" title={`${errors[0].label}: ${errors[0].detail}`}>
                <strong>{errors[0].label}:</strong> {errors[0].detail}
              </span>
            </span>
            {doc.doc_type === "invoice" && (
              <button
                type="button"
                onClick={handleSyncTotals}
                className="pressable underline font-semibold shrink-0 hover:opacity-80"
              >
                Khớp theo bảng
              </button>
            )}
          </div>
        ) : warnings.length > 0 ? (
          <div
            role="status"
            className="px-3 py-2 rounded-md border text-xs flex items-center gap-2"
            style={{
              borderColor: "var(--pii-border)",
              background: "var(--pii-bg)",
              color: "var(--pii-fg)",
            }}
          >
            <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span className="min-w-0 truncate" title={`${warnings[0].label}: ${warnings[0].detail}`}>
              <strong>{warnings[0].label}:</strong> {warnings[0].detail}
            </span>
          </div>
        ) : (
          <div
            role="status"
            className="text-xs flex items-center gap-1.5"
            style={{ color: "var(--status-ok)" }}
          >
            <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate">
              {doc.checks[0]?.label ?? "Đối soát đạt"} · PII Vault ({doc.vault.length} mục)
            </span>
          </div>
        )}

        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-xs text-secondary">
              {doc.doc_type === "invoice" ? "Tổng tiền thanh toán" : "Tổng giá trị hợp đồng"}
            </div>
            <CountUpVnd value={doc.total_amount} className="text-base font-semibold text-ink" />
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={onNext}
              className="pressable h-9 px-3 rounded-md border border-hairline hover:bg-subtle text-xs font-medium text-ink flex items-center gap-1.5"
            >
              <span>Kế tiếp</span>
              <kbd className="kbd">J</kbd>
            </button>
            <button
              type="button"
              onClick={onApprove}
              disabled={saving}
              className="pressable h-9 px-3.5 rounded-md bg-accent hover:bg-accent-hover text-accent-fg text-xs font-semibold flex items-center gap-2 disabled:opacity-60"
            >
              <span>Duyệt &amp; tiếp</span>
              <span className="opacity-80 font-mono text-xs hidden sm:inline">Ctrl+↵</span>
            </button>
          </div>
        </div>
      </footer>
    </section>
  );
}
