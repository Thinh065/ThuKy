"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Contrast, FileText, Image as ImageIcon, Minus, Plus, RotateCw } from "lucide-react";
import { fetchDocumentFileBlobUrl } from "@/lib/api";
import type { DocumentDetail, VaultEntry } from "@/lib/types";
import { DecryptedText } from "./decrypted-text";

const TOKEN_SPLIT_RE = /(\[(?:TEN|CCCD|SDT|MST|STK|EMAIL|DIACHI)_\d+\])/g;

interface DocumentStageProps {
  doc: DocumentDetail;
  piiMasked: boolean;
  activeQuote: string;
  rotation: number;
  onRotate: () => void;
  onOpenVault: () => void;
  onSelectLineQuote?: (lineText: string) => void;
}

function normalizeForMatch(s: string): string {
  return s.replace(/\s+/g, " ").trim().toLowerCase();
}

export function DocumentStage({
  doc,
  piiMasked,
  activeQuote,
  rotation,
  onRotate,
  onOpenVault,
  onSelectLineQuote,
}: DocumentStageProps) {
  const [zoom, setZoom] = useState(100);
  const [highContrast, setHighContrast] = useState(false);
  const [showOriginalFile, setShowOriginalFile] = useState(false);
  const [filePreview, setFilePreview] = useState<{ url: string; contentType: string } | null>(null);
  const [fileLoading, setFileLoading] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const activeLineRef = useRef<HTMLDivElement | null>(null);

  const vaultMap = useMemo(() => {
    const map = new Map<string, VaultEntry>();
    for (const entry of doc.vault) map.set(entry.token, entry);
    return map;
  }, [doc.vault]);

  const lines = useMemo(
    () => doc.masked_text.split(/\r?\n/).filter((ln) => ln.trim().length > 0),
    [doc.masked_text],
  );

  const rawLines = useMemo(
    () => doc.raw_text.split(/\r?\n/).filter((ln) => ln.trim().length > 0),
    [doc.raw_text],
  );

  // Tìm dòng khớp với `source_quote` (khớp cả khi bản gốc hay bản đã che PII).
  const activeLineIndex = useMemo(() => {
    const needle = normalizeForMatch(activeQuote);
    if (!needle) return -1;
    for (let i = 0; i < lines.length; i++) {
      const mNorm = normalizeForMatch(lines[i]);
      const rNorm = normalizeForMatch(rawLines[i] ?? "");
      if (
        mNorm.includes(needle) ||
        needle.includes(mNorm) ||
        (rNorm && (rNorm.includes(needle) || needle.includes(rNorm)))
      ) {
        return i;
      }
    }
    return -1;
  }, [activeQuote, lines, rawLines]);

  useEffect(() => {
    if (activeLineRef.current) {
      const reduced =
        typeof window !== "undefined" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      activeLineRef.current.scrollIntoView({
        behavior: reduced ? "auto" : "smooth",
        block: "center",
      });
    }
  }, [activeLineIndex, doc.doc_id]);

  useEffect(() => {
    setShowOriginalFile(false);
    setFileError(null);
  }, [doc.doc_id]);

  // Nạp tệp gốc qua fetch + header X-API-Key (không truyền token lên URL query string)
  useEffect(() => {
    if (!showOriginalFile || !doc.has_file) {
      setFilePreview((prev) => {
        if (prev) URL.revokeObjectURL(prev.url);
        return null;
      });
      return;
    }

    const controller = new AbortController();
    let activeUrl: string | null = null;
    setFileLoading(true);
    setFileError(null);

    void fetchDocumentFileBlobUrl(doc.doc_id, controller.signal)
      .then((res) => {
        activeUrl = res.url;
        setFilePreview(res);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setFileError(err instanceof Error ? err.message : "Không tải được tệp gốc.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setFileLoading(false);
      });

    return () => {
      controller.abort();
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [showOriginalFile, doc.doc_id, doc.has_file]);

  const isImageFile =
    doc.is_scan ||
    /\.(jpg|jpeg|png|webp|tif|tiff)$/i.test(doc.filename) ||
    Boolean(filePreview?.contentType.startsWith("image/"));

  return (
    <main aria-label="Bản thể hiện chứng từ" className="desk-grid relative h-full flex flex-col overflow-hidden">
      {piiMasked && (
        <div
          role="status"
          className="px-4 py-2 border-b text-xs flex items-center justify-between gap-2 shrink-0"
          style={{ background: "var(--pii-bg)", borderColor: "var(--pii-border)" }}
        >
          <span className="min-w-0 truncate" style={{ color: "var(--pii-fg)" }}>
            <strong>Chế độ che PII đang bật:</strong> CCCD, MST, STK, SĐT, họ tên đã thay thành{" "}
            <code className="font-mono">[KIND_n]</code> — an toàn gửi LLM &amp; chia sẻ màn hình.
          </span>
          <button
            type="button"
            onClick={onOpenVault}
            className="pressable font-mono underline shrink-0 font-medium"
            style={{ color: "var(--pii-fg)" }}
          >
            Xem Vault
          </button>
        </div>
      )}

      {showOriginalFile && doc.has_file ? (
        fileLoading ? (
          <div className="flex-1 flex items-center justify-center p-6">
            <div className="w-full max-w-[560px] space-y-3 rounded-md border border-hairline bg-surface p-6">
              <div className="h-4 w-1/3 rounded bg-subtle animate-pulse" />
              <div className="h-64 w-full rounded bg-subtle animate-pulse" />
            </div>
          </div>
        ) : fileError ? (
          <div className="flex-1 flex items-center justify-center p-6">
            <div className="max-w-sm rounded-md border border-hairline bg-surface p-4 text-xs space-y-2">
              <div className="font-medium text-ink">Không mở được tệp gốc</div>
              <p className="text-secondary">{fileError}</p>
              <button
                type="button"
                onClick={() => setShowOriginalFile(false)}
                className="pressable h-8 px-3 rounded-md border border-hairline hover:bg-subtle text-ink"
              >
                Quay lại bản đối chiếu
              </button>
            </div>
          </div>
        ) : filePreview && isImageFile ? (
          <div className="flex-1 overflow-auto p-6 pb-20 flex justify-center items-start">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={filePreview.url}
              alt={doc.filename}
              style={{
                transform: `scale(${zoom / 100}) rotate(${rotation}deg)`,
                transformOrigin: "center top",
                filter: highContrast ? "contrast(1.3) grayscale(1)" : undefined,
              }}
              className="max-w-[660px] w-full rounded-md border border-hairline bg-surface shadow-[0_1px_3px_rgba(0,0,0,0.08)] transition-transform duration-200"
            />
          </div>
        ) : filePreview && filePreview.contentType === "application/pdf" ? (
          <iframe
            src={filePreview.url}
            title={doc.filename}
            className="flex-1 w-full bg-surface border-0"
          />
        ) : (
          <div className="flex-1 flex items-center justify-center p-6 text-xs text-secondary">
            Tệp văn bản thuần — xem trực tiếp ở chế độ bản đối chiếu.
          </div>
        )
      ) : (
        <div className="flex-1 overflow-auto p-4 sm:p-5 pb-24 flex justify-center items-start">
          <article
            style={{
              transform: `scale(${zoom / 100}) rotate(${rotation}deg)`,
              transformOrigin: "center top",
              filter: highContrast ? "contrast(1.22)" : undefined,
            }}
            className="w-full max-w-[660px] rounded-md bg-surface border border-hairline shadow-[0_1px_3px_rgba(0,0,0,0.08)] p-5 sm:p-6 text-[13px] leading-[1.58] transition-transform duration-200 select-text"
          >
            <div className="flex items-center justify-between gap-3 pb-2.5 mb-2.5 border-b border-hairline text-xs font-mono text-muted">
              <span className="truncate min-w-0" title={doc.filename}>
                {doc.filename}
              </span>
              <span className="shrink-0 tabular-nums">
                {doc.is_scan ? "OCR cục bộ" : "Lớp chữ PDF"} · {doc.vault.length} PII
              </span>
            </div>
            <div className="space-y-0.5">
              {lines.map((line, idx) => {
                const isActive = idx === activeLineIndex;
                const upper = line.toUpperCase();
                const isTitle =
                  idx <= 3 && (upper.includes("HÓA ĐƠN") || upper.includes("HỢP ĐỒNG"));
                const isSectionHeading =
                  upper.startsWith("BÊN A") ||
                  upper.startsWith("BÊN B") ||
                  line.startsWith("Điều ") ||
                  line.startsWith("Đơn vị bán hàng:");
                const isRightTotal =
                  line.startsWith("Cộng tiền hàng:") ||
                  line.startsWith("Thuế suất GTGT:") ||
                  line.startsWith("Tổng tiền thanh toán:");
                const parts = line.split(TOKEN_SPLIT_RE);

                return (
                  <div
                    key={`${doc.doc_id}-${idx}`}
                    ref={isActive ? activeLineRef : undefined}
                    onClick={() => onSelectLineQuote?.(rawLines[idx] ?? line)}
                    className={`rounded px-1.5 py-0.5 -mx-1.5 border-[1.5px] transition-colors cursor-pointer [overflow-wrap:anywhere] ${
                      isActive
                        ? "border-accent bg-accent/10"
                        : "border-transparent hover:bg-subtle/60"
                    } ${isTitle ? "text-center font-semibold text-[15px] py-1" : ""} ${
                      isSectionHeading ? "font-semibold pt-2" : ""
                    } ${isRightTotal ? "text-right font-mono tabular-nums" : ""}`}
                  >
                    {parts.map((seg, pIdx) => {
                      const entry = vaultMap.get(seg);
                      if (!entry) return <span key={pIdx}>{seg}</span>;
                      const shown = piiMasked ? entry.token : entry.value;
                      return (
                        <DecryptedText
                          key={`${pIdx}-${entry.token}`}
                          text={shown}
                          title={`${entry.kind} ↔ ${entry.token}`}
                          className={
                            piiMasked
                              ? "inline-block font-mono text-xs font-semibold px-1 rounded mx-0.5"
                              : "inline-block border-b border-dashed px-0.5"
                          }
                          style={
                            piiMasked
                              ? {
                                  background: "var(--pii-bg)",
                                  color: "var(--pii-fg)",
                                  border: "1px solid var(--pii-border)",
                                }
                              : { borderColor: "var(--pii-border)" }
                          }
                        />
                      );
                    })}
                  </div>
                );
              })}
            </div>
          </article>
        </div>
      )}

      {/* Floating bottom pill toolbar */}
      <div
        role="toolbar"
        aria-label="Công cụ hiển thị chứng từ"
        className="absolute bottom-4 left-1/2 -translate-x-1/2 max-w-[calc(100%-24px)] flex items-center gap-1 px-2 py-1 rounded-full border border-hairline bg-surface shadow-[0_2px_8px_rgba(0,0,0,0.08)] text-xs"
      >
        <button
          type="button"
          onClick={() => setZoom((z) => Math.max(70, z - 10))}
          className="pressable w-7 h-7 rounded-full hover:bg-subtle flex items-center justify-center text-secondary hover:text-ink shrink-0"
          aria-label="Thu nhỏ chứng từ"
          title="Thu nhỏ"
        >
          <Minus className="w-3.5 h-3.5" />
        </button>
        <span className="w-11 text-center font-mono tabular-nums text-secondary shrink-0">
          {zoom}%
        </span>
        <button
          type="button"
          onClick={() => setZoom((z) => Math.min(140, z + 10))}
          className="pressable w-7 h-7 rounded-full hover:bg-subtle flex items-center justify-center text-secondary hover:text-ink shrink-0"
          aria-label="Phóng to chứng từ"
          title="Phóng to"
        >
          <Plus className="w-3.5 h-3.5" />
        </button>
        <span className="w-px h-4 bg-hairline mx-1 shrink-0" aria-hidden="true" />
        <button
          type="button"
          onClick={onRotate}
          className="pressable h-7 px-2.5 rounded-full hover:bg-subtle flex items-center gap-1.5 text-ink shrink-0"
          aria-label={`Xoay chứng từ 90 độ, hiện tại ${rotation} độ`}
          title="Xoay 90° (R)"
        >
          <RotateCw className="w-3.5 h-3.5 text-secondary" />
          <span className="font-mono tabular-nums text-secondary">{rotation}°</span>
        </button>
        <button
          type="button"
          aria-pressed={highContrast}
          onClick={() => setHighContrast((v) => !v)}
          className={`pressable h-7 px-2.5 rounded-full hover:bg-subtle flex items-center gap-1.5 shrink-0 ${
            highContrast ? "text-accent font-medium" : "text-ink"
          }`}
          aria-label="Bật hoặc tắt tăng tương phản ảnh scan"
          title="Tăng tương phản ảnh scan"
        >
          <Contrast className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Tương phản</span>
        </button>
        {doc.has_file && (
          <>
            <span className="w-px h-4 bg-hairline mx-1 shrink-0" aria-hidden="true" />
            <button
              type="button"
              aria-pressed={showOriginalFile}
              onClick={() => setShowOriginalFile((v) => !v)}
              className={`pressable h-7 px-2.5 rounded-full hover:bg-subtle flex items-center gap-1.5 shrink-0 ${
                showOriginalFile ? "text-accent font-medium" : "text-ink"
              }`}
              aria-label={
                showOriginalFile ? "Quay lại bản đối chiếu" : "Xem tệp chứng từ gốc"
              }
            >
              {isImageFile ? (
                <ImageIcon className="w-3.5 h-3.5" />
              ) : (
                <FileText className="w-3.5 h-3.5" />
              )}
              <span>
                {showOriginalFile ? "Bản đối chiếu" : isImageFile ? "Ảnh gốc" : "PDF gốc"}
              </span>
            </button>
          </>
        )}
      </div>
    </main>
  );
}
