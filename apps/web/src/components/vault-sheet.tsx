"use client";

import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Copy, History, ShieldCheck, X } from "lucide-react";
import { toast } from "sonner";
import type { AuditLogEntry, VaultEntry } from "@/lib/types";

interface VaultSheetProps {
  open: boolean;
  entries: VaultEntry[];
  auditLogs: AuditLogEntry[];
  onClose: () => void;
}

/** Ngăn kéo 2 tab (PII Vault cục bộ + Audit Log) tuân thủ Emil Kowalski drawer curve & reduced motion. */
export function VaultSheet({ open, entries, auditLogs, onClose }: VaultSheetProps) {
  const [tab, setTab] = useState<"vault" | "audit">("vault");
  const reduceMotion = useReducedMotion();

  const copyVal = (value: string, label: string) => {
    void navigator.clipboard.writeText(value);
    toast.success(`Đã sao chép ${label}`);
  };

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16, ease: "easeOut" }}
            onClick={onClose}
            aria-hidden="true"
            className="fixed inset-0 z-40 bg-black/25"
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="vault-sheet-title"
            initial={reduceMotion ? { opacity: 0 } : { transform: "translateX(100%)" }}
            animate={reduceMotion ? { opacity: 1 } : { transform: "translateX(0%)" }}
            exit={reduceMotion ? { opacity: 0 } : { transform: "translateX(100%)" }}
            transition={{ duration: reduceMotion ? 0.15 : 0.24, ease: [0.32, 0.72, 0, 1] }}
            className="fixed top-0 right-0 bottom-0 z-50 w-full max-w-[440px] bg-surface border-l border-hairline flex flex-col shadow-xl"
          >
            <div className="h-12 px-4 border-b border-hairline flex items-center justify-between gap-2 shrink-0">
              <h2 id="vault-sheet-title" className="sr-only">
                Kho ánh xạ PII Vault và nhật ký thao tác
              </h2>
              <div
                role="tablist"
                aria-label="Chế độ xem kho bảo mật"
                className="flex items-center gap-1 bg-subtle p-0.5 rounded-md border border-hairline text-xs"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "vault"}
                  onClick={() => setTab("vault")}
                  className={`pressable px-2.5 py-1 rounded flex items-center gap-1.5 ${
                    tab === "vault"
                      ? "bg-surface text-ink font-medium border border-hairline"
                      : "text-secondary hover:text-ink border border-transparent"
                  }`}
                >
                  <ShieldCheck
                    className="w-3.5 h-3.5 shrink-0"
                    style={{ color: "var(--pii-border)" }}
                    aria-hidden="true"
                  />
                  <span>PII Vault ({entries.length})</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "audit"}
                  onClick={() => setTab("audit")}
                  className={`pressable px-2.5 py-1 rounded flex items-center gap-1.5 ${
                    tab === "audit"
                      ? "bg-surface text-ink font-medium border border-hairline"
                      : "text-secondary hover:text-ink border border-transparent"
                  }`}
                >
                  <History className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>Nhật ký ({auditLogs.length})</span>
                </button>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="pressable w-8 h-8 rounded-md hover:bg-subtle flex items-center justify-center text-secondary hover:text-ink"
                aria-label="Đóng ngăn kéo PII Vault"
                title="Đóng (Esc)"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {tab === "vault" ? (
              <>
                <div className="px-4 py-2.5 border-b border-hairline bg-subtle text-xs text-secondary leading-relaxed">
                  Toàn bộ định danh dưới đây được thay thành token trước khi vào bộ trích xuất /
                  Cloud LLM. Khi bật <code className="font-mono text-ink">THUKY_VAULT_SECRET</code>,
                  dữ liệu được mã hóa Encrypt-then-MAC tại SQLite/Supabase.
                </div>
                <div className="flex-1 overflow-y-auto divide-y divide-hairline px-4">
                  {entries.length === 0 ? (
                    <div className="py-10 text-center text-xs text-muted">
                      Không phát hiện dữ liệu định danh cá nhân trong hồ sơ này.
                    </div>
                  ) : (
                    entries.map((entry) => (
                      <div
                        key={entry.token}
                        className="py-2.5 flex items-start justify-between gap-3 text-xs group"
                      >
                        <span
                          className="font-mono font-semibold px-1.5 py-0.5 rounded shrink-0"
                          style={{
                            background: "var(--pii-bg)",
                            color: "var(--pii-fg)",
                            border: "1px solid var(--pii-border)",
                          }}
                        >
                          {entry.token}
                        </span>
                        <div className="flex items-start gap-2 min-w-0">
                          <span className="font-mono text-ink text-right [overflow-wrap:anywhere]">
                            {entry.value}
                          </span>
                          <button
                            type="button"
                            onClick={() => copyVal(entry.value, entry.token)}
                            className="pressable opacity-0 group-hover:opacity-100 focus-visible:opacity-100 p-1 rounded hover:bg-subtle text-secondary hover:text-ink transition-opacity shrink-0"
                            aria-label={`Sao chép giá trị của ${entry.token}`}
                            title="Sao chép giá trị"
                          >
                            <Copy className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </>
            ) : (
              <>
                <div className="px-4 py-2.5 border-b border-hairline bg-subtle text-xs text-secondary">
                  Nhật ký thao tác trên hồ sơ (tuyệt đối không lưu PII thô vào lịch sử).
                </div>
                <div className="flex-1 overflow-y-auto divide-y divide-hairline px-4">
                  {auditLogs.length === 0 ? (
                    <div className="py-10 text-center text-xs text-muted">
                      Chưa có sự kiện nào được ghi nhận.
                    </div>
                  ) : (
                    auditLogs.map((log, i) => (
                      <div key={`${log.timestamp}-${i}`} className="py-2.5 space-y-1 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-ink">{log.action}</span>
                          <span className="font-mono text-xs text-muted tabular-nums shrink-0">
                            {new Date(log.timestamp).toLocaleString("vi-VN")}
                          </span>
                        </div>
                        <div className="text-secondary [overflow-wrap:anywhere]">{log.detail}</div>
                      </div>
                    ))
                  )}
                </div>
              </>
            )}
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
