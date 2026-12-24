"use client";

import { Command } from "cmdk";
import { FileText, RotateCw, Shield, Vault } from "lucide-react";
import type { DocumentSummary } from "@/lib/types";
import { formatVnd } from "@/lib/types";

interface CommandPaletteProps {
  open: boolean;
  docs: DocumentSummary[];
  piiMasked: boolean;
  onClose: () => void;
  onSelectDoc: (docId: string) => void;
  onTogglePii: () => void;
  onOpenVault: () => void;
  onRotate: () => void;
}

/** Command Palette (Ctrl+K) — mở tức thì không animation theo nguyên tắc Emil Kowalski / Raycast. */
export function CommandPalette({
  open,
  docs,
  piiMasked,
  onClose,
  onSelectDoc,
  onTogglePii,
  onOpenVault,
  onRotate,
}: CommandPaletteProps) {
  if (!open) return null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 bg-black/30 flex items-start justify-center pt-20 px-4"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Tìm nhanh và lệnh điều khiển ThưKý"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[520px] rounded-lg border border-hairline bg-surface shadow-xl overflow-hidden"
      >
        <Command label="Lệnh nhanh ThưKý">
          <div className="px-3.5 py-2.5 border-b border-hairline flex items-center gap-2">
            <Command.Input
              autoFocus
              placeholder="Tìm số hồ sơ, tên đối tác hoặc thao tác..."
              className="w-full bg-transparent text-sm text-ink placeholder:text-muted outline-none"
            />
            <kbd className="kbd">Esc</kbd>
          </div>
          <Command.List className="max-h-72 overflow-y-auto p-1.5 text-xs">
            <Command.Empty className="py-6 text-center text-secondary">
              Không tìm thấy kết quả phù hợp.
            </Command.Empty>
            <Command.Group heading="Hồ sơ trong hàng đợi" className="px-1.5 py-1 text-secondary">
              {docs.map((doc) => (
                <Command.Item
                  key={doc.doc_id}
                  value={`${doc.doc_id} ${doc.partner} ${doc.filename}`}
                  onSelect={() => {
                    onSelectDoc(doc.doc_id);
                    onClose();
                  }}
                  className="flex items-center justify-between gap-2 px-2.5 py-2 rounded-md cursor-pointer text-ink aria-selected:bg-subtle"
                >
                  <span className="flex items-center gap-2 min-w-0">
                    <FileText className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
                    <span className="font-mono font-medium shrink-0">{doc.doc_id}</span>
                    <span className="text-secondary truncate">{doc.partner}</span>
                  </span>
                  <span className="font-mono tabular-nums text-secondary shrink-0">
                    {formatVnd(doc.total_amount)}
                  </span>
                </Command.Item>
              ))}
            </Command.Group>
            <Command.Group heading="Thao tác nhanh" className="px-1.5 py-1 mt-1 text-secondary">
              <Command.Item
                onSelect={() => {
                  onTogglePii();
                  onClose();
                }}
                className="flex items-center justify-between px-2.5 py-2 rounded-md cursor-pointer text-ink aria-selected:bg-subtle"
              >
                <span className="flex items-center gap-2">
                  <Shield className="w-3.5 h-3.5 text-secondary" aria-hidden="true" />
                  <span>{piiMasked ? "Tắt che PII (xem bản gốc)" : "Bật che PII gửi LLM"}</span>
                </span>
                <kbd className="kbd">M</kbd>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onOpenVault();
                  onClose();
                }}
                className="flex items-center justify-between px-2.5 py-2 rounded-md cursor-pointer text-ink aria-selected:bg-subtle"
              >
                <span className="flex items-center gap-2">
                  <Vault className="w-3.5 h-3.5 text-secondary" aria-hidden="true" />
                  <span>Mở bảng ánh xạ PII Vault</span>
                </span>
                <kbd className="kbd">V</kbd>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onRotate();
                  onClose();
                }}
                className="flex items-center justify-between px-2.5 py-2 rounded-md cursor-pointer text-ink aria-selected:bg-subtle"
              >
                <span className="flex items-center gap-2">
                  <RotateCw className="w-3.5 h-3.5 text-secondary" aria-hidden="true" />
                  <span>Xoay trang chứng từ 90°</span>
                </span>
                <kbd className="kbd">R</kbd>
              </Command.Item>
            </Command.Group>
          </Command.List>
        </Command>
      </div>
    </div>
  );
}
