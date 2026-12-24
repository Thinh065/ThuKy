"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import {
  Activity,
  Check,
  FilePlus2,
  Moon,
  PanelLeft,
  Search,
  Shield,
  Sun,
  Trash2,
  Vault,
  X,
} from "lucide-react";
import { toast } from "sonner";
import {
  approveDocument,
  deleteDocument,
  getDocument,
  getSystemStatus,
  listDocuments,
  patchDocumentFields,
  uploadDocumentFile,
  uploadRawText,
} from "@/lib/api";
import type { DocumentDetail, DocumentSummary, SystemStatus } from "@/lib/types";
import { formatVnd } from "@/lib/types";
import { CommandPalette } from "./command-palette";
import { DocumentStage } from "./document-stage";
import { ExtractionInspector } from "./extraction-inspector";
import { SpotlightDropzone } from "./spotlight-dropzone";
import { VaultSheet } from "./vault-sheet";

/** Biểu trưng con dấu chứng từ tối giản của ThưKý (18x18 SVG, không dùng chấm trang trí). */
function ThukyMark() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 18 18"
      fill="none"
      aria-hidden="true"
      className="shrink-0 text-accent"
    >
      <rect
        x="1.5"
        y="1.5"
        width="15"
        height="15"
        rx="3.5"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path d="M5 6H13M9 6V12.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function Workspace() {
  const reduceMotion = useReducedMotion();

  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [sysStatus, setSysStatus] = useState<SystemStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [initialLoading, setInitialLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);

  const [railExpanded, setRailExpanded] = useState(true);
  const [mobileRailOpen, setMobileRailOpen] = useState(false);
  const [mobilePane, setMobilePane] = useState<"stage" | "inspector">("inspector");
  const [filter, setFilter] = useState<"all" | "needs_review" | "approved">("all");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const [dark, setDark] = useState(false);
  const [piiMasked, setPiiMasked] = useState(false);
  const [vaultOpen, setVaultOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [pasteOpen, setPasteOpen] = useState(false);
  const [pasteTitle, setPasteTitle] = useState("dan-van-ban.txt");
  const [pasteBody, setPasteBody] = useState("");
  const [activeQuote, setActiveQuote] = useState("");
  const [rotation, setRotation] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const saved = window.localStorage.getItem("thuky-theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const isDark = saved ? saved === "dark" : prefersDark;
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);
    document.documentElement.classList.toggle("light", !isDark);
  }, []);

  const toggleTheme = () => {
    setDark((prev) => {
      const next = !prev;
      document.documentElement.classList.toggle("dark", next);
      document.documentElement.classList.toggle("light", !next);
      window.localStorage.setItem("thuky-theme", next ? "dark" : "light");
      return next;
    });
  };

  const refreshList = useCallback(
    async (selectId?: string) => {
      try {
        const [items, st] = await Promise.all([listDocuments(), getSystemStatus()]);
        setDocs(items);
        setSysStatus(st);
        setApiError(null);
        const target = selectId ?? activeId ?? items[0]?.doc_id ?? null;
        if (target && items.some((x) => x.doc_id === target)) {
          setActiveId(target);
        } else {
          setActiveId(items[0]?.doc_id ?? null);
          if (items.length === 0) setDetail(null);
        }
      } catch (err) {
        setApiError(
          err instanceof Error
            ? err.message
            : "Không kết nối được FastAPI (http://127.0.0.1:8000).",
        );
      } finally {
        setInitialLoading(false);
      }
    },
    [activeId],
  );

  useEffect(() => {
    void refreshList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!activeId) return;
    setActiveQuote("");
    setRotation(0);
    setConfirmDeleteId(null);
    let cancelled = false;
    setDetailLoading(true);
    void getDocument(activeId)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch((err) => {
        if (!cancelled) toast.error(`Lỗi tải hồ sơ: ${String(err)}`);
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeId]);

  const approvedCount = docs.filter((d) => d.status === "approved").length;
  const filteredDocs = useMemo(() => {
    if (filter === "needs_review") {
      return docs.filter((d) => d.status === "needs_review" || d.error_count > 0);
    }
    if (filter === "approved") return docs.filter((d) => d.status === "approved");
    return docs;
  }, [docs, filter]);

  const stepQueue = useCallback(
    (delta: number) => {
      const source = filteredDocs.length > 0 ? filteredDocs : docs;
      if (source.length === 0) return;
      const idx = source.findIndex((d) => d.doc_id === activeId);
      const base = idx < 0 ? 0 : idx;
      const next = (base + delta + source.length) % source.length;
      setActiveId(source[next].doc_id);
    },
    [filteredDocs, docs, activeId],
  );

  const handleUploadFiles = async (files: File[]) => {
    setUploading(true);
    let lastCreated: DocumentDetail | null = null;
    try {
      for (const file of files) {
        const created = await uploadDocumentFile(file);
        lastCreated = created;
        toast.success(`Đã nạp ${created.filename} · che ${created.vault.length} mục PII`);
      }
      if (lastCreated) {
        setDetail(lastCreated);
        setFilter("all");
        setMobileRailOpen(false);
        await refreshList(lastCreated.doc_id);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Tải tệp thất bại");
    } finally {
      setUploading(false);
    }
  };

  const handlePasteSubmit = async () => {
    if (!pasteBody.trim()) return;
    setUploading(true);
    try {
      const created = await uploadRawText(pasteTitle.trim() || "van-ban.txt", pasteBody);
      toast.success(`Đã nạp ${created.doc_id} · che ${created.vault.length} mục PII`);
      setPasteOpen(false);
      setPasteBody("");
      setDetail(created);
      setFilter("all");
      setMobileRailOpen(false);
      await refreshList(created.doc_id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể xử lý văn bản");
    } finally {
      setUploading(false);
    }
  };

  const handleRequestDelete = async (e: React.MouseEvent, docId: string) => {
    e.stopPropagation();
    if (confirmDeleteId !== docId) {
      setConfirmDeleteId(docId);
      return;
    }
    setConfirmDeleteId(null);
    try {
      await deleteDocument(docId);
      toast.info(`Đã xóa hồ sơ ${docId}`);
      await refreshList(docId === activeId ? undefined : activeId ?? undefined);
    } catch (err) {
      toast.error(`Xóa thất bại: ${String(err)}`);
    }
  };

  const handleUpdateFields = async (fields: Record<string, unknown>) => {
    if (!detail) return;
    setDetail({ ...detail, fields });
    setSaving(true);
    try {
      const updated = await patchDocumentFields(detail.doc_id, fields);
      setDetail(updated);
      setDocs((prev) =>
        prev.map((d) =>
          d.doc_id === updated.doc_id
            ? {
                ...d,
                partner: updated.partner,
                total_amount: updated.total_amount,
                status: updated.status,
                error_count: updated.checks.filter((c) => c.severity === "error").length,
                warning_count: updated.checks.filter((c) => c.severity === "warning").length,
              }
            : d,
        ),
      );
    } catch (err) {
      toast.error(`Không lưu được chỉnh sửa: ${String(err)}`);
    } finally {
      setSaving(false);
    }
  };

  const handleApprove = useCallback(async () => {
    if (!detail || saving) return;
    try {
      const approved = await approveDocument(detail.doc_id);
      setDetail(approved);
      setDocs((prev) =>
        prev.map((d) => (d.doc_id === approved.doc_id ? { ...d, status: "approved" } : d)),
      );
      toast.success(`Đã duyệt ${approved.doc_id}`);
      stepQueue(1);
    } catch (err) {
      toast.error(`Duyệt thất bại: ${String(err)}`);
    }
  }, [detail, saving, stepQueue]);

  // Global keyboard shortcuts (Rossum + Linear — instant, zero animation per Emil Kowalski)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput = target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        void handleApprove();
        return;
      }
      if (e.key === "Escape") {
        setCmdOpen(false);
        setVaultOpen(false);
        setHelpOpen(false);
        setStatusOpen(false);
        setPasteOpen(false);
        setMobileRailOpen(false);
        setConfirmDeleteId(null);
        return;
      }
      if (inInput) return;

      const k = e.key.toLowerCase();
      if (k === "j") stepQueue(1);
      else if (k === "k") stepQueue(-1);
      else if (k === "m") {
        setPiiMasked((v) => {
          toast.info(!v ? "Đã bật che PII · 0 byte nhạy cảm rời máy" : "Đã mở bản gốc cục bộ");
          return !v;
        });
      } else if (k === "v") setVaultOpen((v) => !v);
      else if (k === "r") setRotation((r) => (r + 90) % 360);
      else if (e.key === "?") setHelpOpen((v) => !v);
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleApprove, stepQueue]);

  const selectDocAndCloseMobile = (docId: string) => {
    setActiveId(docId);
    setMobileRailOpen(false);
  };

  const renderQueueItems = () => {
    if (initialLoading) {
      return (
        <div className="p-2 space-y-2">
          {[0, 1, 2].map((i) => (
            <div key={i} className="rounded-md border border-hairline bg-surface p-2.5 space-y-2">
              <div className="h-3.5 w-24 rounded bg-subtle animate-pulse" />
              <div className="h-3 w-40 rounded bg-subtle animate-pulse" />
              <div className="h-3.5 w-20 rounded bg-subtle animate-pulse" />
            </div>
          ))}
        </div>
      );
    }

    if (filteredDocs.length === 0) {
      return (
        <div className="px-3 py-8 text-center text-xs text-secondary space-y-2">
          <p>
            {docs.length === 0
              ? "Chưa có hồ sơ nào trong hàng đợi."
              : "Không có hồ sơ nào khớp bộ lọc hiện tại."}
          </p>
          {filter !== "all" && (
            <button
              type="button"
              onClick={() => setFilter("all")}
              className="pressable h-7 px-2.5 rounded border border-hairline bg-surface hover:bg-app text-ink font-medium"
            >
              Xem tất cả ({docs.length})
            </button>
          )}
        </div>
      );
    }

    return (
      <div className="flex-1 overflow-y-auto p-1.5 space-y-1">
        {filteredDocs.map((d, idx) => {
          const selected = d.doc_id === activeId;
          const armedDelete = confirmDeleteId === d.doc_id;
          const dotColor =
            d.status === "approved"
              ? "var(--status-ok)"
              : d.error_count > 0
                ? "var(--status-err)"
                : "var(--pii-border)";
          const statusLabel =
            d.status === "approved"
              ? "Đã duyệt"
              : d.error_count > 0
                ? `Có ${d.error_count} lỗi đối soát`
                : "Chờ duyệt";

          return (
            <motion.div
              key={d.doc_id}
              initial={reduceMotion ? false : { opacity: 0, transform: "translateY(4px)" }}
              animate={{ opacity: 1, transform: "translateY(0px)" }}
              transition={{
                duration: reduceMotion ? 0 : 0.16,
                delay: reduceMotion ? 0 : Math.min(idx, 5) * 0.03,
                ease: [0.23, 1, 0.32, 1],
              }}
              onClick={() => selectDocAndCloseMobile(d.doc_id)}
              role="button"
              tabIndex={0}
              aria-current={selected ? "true" : undefined}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  selectDocAndCloseMobile(d.doc_id);
                }
              }}
              className={`group w-full text-left px-2.5 py-2 rounded-md border transition-colors cursor-pointer ${
                selected
                  ? "bg-surface border-strong"
                  : "border-transparent hover:bg-app"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 min-w-0">
                  <span
                    className="w-1.5 h-1.5 rounded-full shrink-0"
                    style={{ backgroundColor: dotColor }}
                    title={statusLabel}
                    aria-label={statusLabel}
                  />
                  <span className="font-mono text-xs font-medium text-ink truncate" title={d.doc_id}>
                    {d.doc_id}
                  </span>
                </span>
                <span className="flex items-center gap-1 shrink-0">
                  {d.is_scan && (
                    <span className="text-xs font-mono text-muted" title="Hồ sơ từ ảnh scan OCR">
                      Scan
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={(e) => void handleRequestDelete(e, d.doc_id)}
                    onBlur={() => {
                      if (armedDelete) setConfirmDeleteId(null);
                    }}
                    aria-label={
                      armedDelete ? `Xác nhận xóa hồ sơ ${d.doc_id}` : `Xóa hồ sơ ${d.doc_id}`
                    }
                    title={armedDelete ? "Bấm lần nữa để xóa hẳn" : "Xóa hồ sơ"}
                    className={`pressable rounded text-xs transition-opacity flex items-center gap-1 ${
                      armedDelete
                        ? "opacity-100 px-1.5 py-0.5 bg-status-err/15 text-status-err font-medium"
                        : "opacity-0 group-hover:opacity-100 focus-visible:opacity-100 p-1 hover:bg-subtle text-secondary hover:text-ink"
                    }`}
                  >
                    {armedDelete ? (
                      <>
                        <Check className="w-3 h-3" />
                        <span>Xóa?</span>
                      </>
                    ) : (
                      <Trash2 className="w-3.5 h-3.5" />
                    )}
                  </button>
                </span>
              </div>
              <div className="text-xs text-secondary truncate mt-0.5" title={d.partner}>
                {d.partner}
              </div>
              <div className="font-mono tabular-nums text-xs font-medium text-ink mt-1">
                {formatVnd(d.total_amount)}
              </div>
            </motion.div>
          );
        })}
      </div>
    );
  };

  const renderQueueFooter = () => (
    <div className="p-2 border-t border-hairline space-y-1.5 shrink-0">
      <SpotlightDropzone busy={uploading} onUploadFiles={(f) => void handleUploadFiles(f)} />
      <button
        type="button"
        onClick={() => {
          setPasteOpen(true);
          setMobileRailOpen(false);
        }}
        className="pressable w-full h-8 rounded-md border border-hairline bg-surface hover:bg-app text-xs text-secondary hover:text-ink flex items-center justify-center gap-1.5"
      >
        <FilePlus2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Dán văn bản chứng từ</span>
      </button>
    </div>
  );

  const renderFullQueueBody = (showCloseBtn = false) => (
    <>
      <div className="px-3 py-2.5 border-b border-hairline flex items-center justify-between gap-2 shrink-0">
        <span className="text-xs font-medium text-secondary">Hàng đợi duyệt</span>
        <div className="flex items-center gap-2">
          <span className="font-mono tabular-nums text-xs text-secondary">
            {approvedCount}/{docs.length}
          </span>
          {showCloseBtn && (
            <button
              type="button"
              onClick={() => setMobileRailOpen(false)}
              aria-label="Đóng danh sách hàng đợi"
              className="pressable w-7 h-7 rounded hover:bg-app flex items-center justify-center text-secondary hover:text-ink"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
      <div className="px-2 py-1.5 border-b border-hairline flex items-center gap-1 text-xs shrink-0">
        {(
          [
            ["all", "Tất cả"],
            ["needs_review", "Cần kiểm"],
            ["approved", "Đã duyệt"],
          ] as const
        ).map(([key, label]) => (
          <button
            type="button"
            key={key}
            aria-pressed={filter === key}
            onClick={() => setFilter(key)}
            className={`pressable flex-1 py-1 rounded ${
              filter === key
                ? "bg-surface text-ink font-medium border border-hairline"
                : "text-secondary hover:text-ink border border-transparent"
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {renderQueueItems()}
      {renderQueueFooter()}
    </>
  );

  return (
    <div className="h-screen flex flex-col bg-app text-ink overflow-hidden">
      {/* Top Bar */}
      <header className="h-12 px-3 border-b border-hairline bg-app flex items-center justify-between gap-2 sm:gap-3 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <button
            type="button"
            onClick={() => {
              if (window.innerWidth < 1024) setMobileRailOpen((v) => !v);
              else setRailExpanded((v) => !v);
            }}
            aria-label="Thu gọn hoặc mở rộng hàng đợi hồ sơ"
            className="pressable w-8 h-8 rounded-md hover:bg-subtle flex items-center justify-center text-secondary hover:text-ink shrink-0"
            title="Thu gọn / mở hàng đợi"
          >
            <PanelLeft className="w-4 h-4" />
          </button>
          <ThukyMark />
          <h1 className="font-semibold text-[15px] tracking-tight text-ink shrink-0">ThưKý</h1>
          <span className="text-hairline hidden sm:inline" aria-hidden="true">
            /
          </span>
          <span
            className="font-mono text-xs text-secondary truncate hidden sm:inline"
            title={detail?.filename ?? "Chưa chọn hồ sơ"}
          >
            {detail?.filename ?? "Chưa chọn hồ sơ"}
          </span>
        </div>

        <button
          type="button"
          onClick={() => setCmdOpen(true)}
          aria-label="Mở thanh tìm kiếm nhanh (Ctrl+K)"
          className="pressable hidden lg:flex items-center justify-between gap-6 h-8 px-3 rounded-md border border-hairline bg-subtle hover:border-strong text-xs text-secondary min-w-[260px]"
        >
          <span className="flex items-center gap-1.5">
            <Search className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Tìm MST, đối tác, số HĐ...</span>
          </span>
          <span className="flex items-center gap-1">
            <kbd className="kbd">Ctrl</kbd>
            <kbd className="kbd">K</kbd>
          </span>
        </button>

        <div className="flex items-center gap-1.5 text-xs shrink-0">
          <button
            type="button"
            onClick={() => setCmdOpen(true)}
            aria-label="Tìm nhanh hồ sơ (Ctrl+K)"
            title="Tìm nhanh (Ctrl+K)"
            className="pressable lg:hidden w-8 h-8 rounded-md border border-hairline hover:bg-subtle flex items-center justify-center text-secondary hover:text-ink"
          >
            <Search className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            aria-pressed={piiMasked}
            onClick={() => setPiiMasked((v) => !v)}
            className="pressable h-8 px-2.5 rounded-md border flex items-center gap-1.5 font-medium"
            style={
              piiMasked
                ? {
                    borderColor: "var(--pii-border)",
                    background: "var(--pii-bg)",
                    color: "var(--pii-fg)",
                  }
                : { borderColor: "var(--border-hairline)" }
            }
          >
            <Shield className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>Che PII</span>
            <kbd className="kbd hidden sm:inline-flex">M</kbd>
          </button>
          <button
            type="button"
            onClick={() => setVaultOpen(true)}
            className="pressable h-8 px-2.5 rounded-md border border-hairline hover:bg-subtle flex items-center gap-1.5 text-ink"
            aria-label={`Mở PII Vault và Nhật ký, ${detail?.vault.length ?? 0} mục PII`}
            title="PII Vault & Nhật ký (V)"
          >
            <Vault className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
            <span className="hidden sm:inline">Vault</span>
            <span className="font-mono tabular-nums text-secondary">
              {detail?.vault.length ?? 0}
            </span>
            <kbd className="kbd hidden xl:inline-flex">V</kbd>
          </button>
          <button
            type="button"
            onClick={() => setStatusOpen(true)}
            aria-label="Xem trạng thái cấu hình hệ thống"
            className="pressable h-8 px-2 rounded-md border border-hairline hover:bg-subtle flex items-center gap-1.5 text-secondary hover:text-ink"
            title="Trạng thái cấu hình hệ thống (.env)"
          >
            <Activity className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span className="hidden xl:inline font-mono text-xs">
              {sysStatus?.extractor_default ?? "local"}
            </span>
          </button>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={dark ? "Chuyển sang nền giấy sáng" : "Chuyển sang nền tối"}
            className="pressable w-8 h-8 rounded-md border border-hairline hover:bg-subtle flex items-center justify-center text-secondary hover:text-ink"
            title={dark ? "Chuyển nền giấy sáng" : "Chuyển nền tối"}
          >
            {dark ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setHelpOpen(true)}
            aria-label="Mở bảng phím tắt"
            className="pressable w-8 h-8 rounded-md border border-hairline hover:bg-subtle font-mono text-secondary hover:text-ink"
            title="Phím tắt (?)"
          >
            ?
          </button>
        </div>
      </header>

      {apiError ? (
        <div className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md rounded-lg border border-hairline bg-surface p-5 space-y-3 text-xs">
            <h2 className="font-semibold text-sm text-ink">Chưa kết nối được máy chủ thuky-api</h2>
            <p className="text-secondary leading-relaxed">{apiError}</p>
            <pre className="p-2.5 rounded bg-subtle font-mono text-ink overflow-x-auto">
              uv run python -m tasks api
            </pre>
            <button
              type="button"
              onClick={() => void refreshList()}
              className="pressable h-8 px-3.5 rounded-md bg-accent hover:bg-accent-hover text-accent-fg font-semibold"
            >
              Thử kết nối lại
            </button>
          </div>
        </div>
      ) : (
        <div className="flex-1 flex min-h-0 overflow-hidden relative">
          {/* Desktop Queue Rail (collapsible 52px <-> 236px per docs/DESIGN.md §4) */}
          <aside
            aria-label="Hàng đợi hồ sơ"
            className={`hidden lg:flex flex-col border-r border-hairline bg-subtle shrink-0 ${
              railExpanded ? "w-[236px]" : "w-[52px]"
            }`}
          >
            {railExpanded ? (
              renderFullQueueBody(false)
            ) : (
              <div className="flex-1 flex flex-col items-center py-2 gap-1.5 overflow-y-auto">
                <span
                  className="font-mono tabular-nums text-xs text-secondary mb-1"
                  title={`Đã duyệt ${approvedCount}/${docs.length} hồ sơ`}
                >
                  {approvedCount}/{docs.length}
                </span>
                {filteredDocs.map((d, idx) => {
                  const selected = d.doc_id === activeId;
                  const dotColor =
                    d.status === "approved"
                      ? "var(--status-ok)"
                      : d.error_count > 0
                        ? "var(--status-err)"
                        : "var(--pii-border)";
                  return (
                    <button
                      type="button"
                      key={d.doc_id}
                      onClick={() => setActiveId(d.doc_id)}
                      aria-label={`${d.doc_id} — ${d.partner}`}
                      title={`${d.doc_id} · ${d.partner} (${formatVnd(d.total_amount)})`}
                      className={`pressable w-9 h-9 rounded-md border flex flex-col items-center justify-center gap-0.5 ${
                        selected
                          ? "bg-surface border-strong text-ink"
                          : "border-transparent hover:bg-app text-secondary"
                      }`}
                    >
                      <span
                        className="w-1.5 h-1.5 rounded-full"
                        style={{ backgroundColor: dotColor }}
                      />
                      <span className="font-mono text-xs tabular-nums">{idx + 1}</span>
                    </button>
                  );
                })}
                <div className="mt-auto pt-2 flex flex-col items-center gap-1.5">
                  <SpotlightDropzone
                    compact
                    busy={uploading}
                    onUploadFiles={(f) => void handleUploadFiles(f)}
                  />
                  <button
                    type="button"
                    onClick={() => setPasteOpen(true)}
                    aria-label="Dán văn bản chứng từ"
                    title="Dán văn bản chứng từ"
                    className="pressable w-9 h-9 rounded-md border border-hairline bg-surface hover:bg-app flex items-center justify-center text-secondary hover:text-ink"
                  >
                    <FilePlus2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            )}
          </aside>

          {/* Tablet/Mobile Slide-Over Queue Drawer (< 1024px) */}
          {mobileRailOpen && (
            <div className="fixed inset-0 z-40 lg:hidden flex">
              <div
                onClick={() => setMobileRailOpen(false)}
                aria-hidden="true"
                className="fixed inset-0 bg-black/25"
              />
              <aside
                role="dialog"
                aria-modal="true"
                aria-label="Hàng đợi hồ sơ"
                className="relative z-50 w-[280px] max-w-[85vw] h-full bg-subtle border-r border-hairline flex flex-col shadow-xl"
              >
                {renderFullQueueBody(true)}
              </aside>
            </div>
          )}

          {/* Main Review Area */}
          {initialLoading || (detailLoading && !detail) ? (
            <div className="flex-1 flex items-center justify-center p-6">
              <div className="w-full max-w-lg rounded-md border border-hairline bg-surface p-6 space-y-3">
                <div className="h-4 w-44 rounded bg-subtle animate-pulse" />
                <div className="h-3.5 w-full rounded bg-subtle animate-pulse" />
                <div className="h-3.5 w-5/6 rounded bg-subtle animate-pulse" />
                <div className="h-32 w-full rounded bg-subtle animate-pulse" />
              </div>
            </div>
          ) : detail ? (
            <>
              {/* Desktop 2-pane split (lg: >= 1024px) */}
              <div className="hidden lg:flex flex-1 min-w-0">
                <PanelGroup direction="horizontal" className="flex-1 min-w-0">
                  <Panel defaultSize={54} minSize={34}>
                    <DocumentStage
                      doc={detail}
                      piiMasked={piiMasked}
                      activeQuote={activeQuote}
                      rotation={rotation}
                      onRotate={() => setRotation((r) => (r + 90) % 360)}
                      onOpenVault={() => setVaultOpen(true)}
                      onSelectLineQuote={setActiveQuote}
                    />
                  </Panel>
                  <PanelResizeHandle
                    aria-label="Kéo thay đổi tỷ lệ vùng chứng từ và vùng đối soát"
                    className="w-[5px] bg-transparent hover:bg-accent/40 active:bg-accent transition-colors relative after:content-[''] after:absolute after:inset-y-0 after:left-[2px] after:w-px after:bg-hairline"
                  />
                  <Panel defaultSize={46} minSize={34}>
                    <ExtractionInspector
                      doc={detail}
                      piiMasked={piiMasked}
                      activeQuote={activeQuote}
                      saving={saving}
                      onFocusQuote={setActiveQuote}
                      onUpdateFields={(fields) => void handleUpdateFields(fields)}
                      onApprove={() => void handleApprove()}
                      onNext={() => stepQueue(1)}
                    />
                  </Panel>
                </PanelGroup>
              </div>

              {/* Tablet/Narrow (< 1024px) clean tab-switched view so tables & A4 never crush */}
              <div className="flex lg:hidden flex-1 flex-col min-w-0 overflow-hidden">
                <div className="px-3 py-1.5 border-b border-hairline bg-subtle flex items-center justify-between gap-2 shrink-0">
                  <div
                    role="tablist"
                    aria-label="Chuyển vùng xem chứng từ và đối soát"
                    className="inline-flex items-center gap-1 p-0.5 rounded-md border border-hairline bg-app text-xs"
                  >
                    <button
                      type="button"
                      role="tab"
                      aria-selected={mobilePane === "stage"}
                      onClick={() => setMobilePane("stage")}
                      className={`pressable px-3 py-1 rounded ${
                        mobilePane === "stage"
                          ? "bg-surface text-ink font-medium border border-hairline"
                          : "text-secondary border border-transparent"
                      }`}
                    >
                      Bản chứng từ
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={mobilePane === "inspector"}
                      onClick={() => setMobilePane("inspector")}
                      className={`pressable px-3 py-1 rounded ${
                        mobilePane === "inspector"
                          ? "bg-surface text-ink font-medium border border-hairline"
                          : "text-secondary border border-transparent"
                      }`}
                    >
                      Trích xuất &amp; Đối soát
                    </button>
                  </div>
                  <span className="font-mono text-xs text-secondary truncate">
                    {detail.doc_id}
                  </span>
                </div>
                <div className="flex-1 min-h-0 overflow-hidden">
                  {mobilePane === "stage" ? (
                    <DocumentStage
                      doc={detail}
                      piiMasked={piiMasked}
                      activeQuote={activeQuote}
                      rotation={rotation}
                      onRotate={() => setRotation((r) => (r + 90) % 360)}
                      onOpenVault={() => setVaultOpen(true)}
                      onSelectLineQuote={(q) => {
                        setActiveQuote(q);
                        setMobilePane("inspector");
                      }}
                    />
                  ) : (
                    <ExtractionInspector
                      doc={detail}
                      piiMasked={piiMasked}
                      activeQuote={activeQuote}
                      saving={saving}
                      onFocusQuote={(q) => {
                        setActiveQuote(q);
                      }}
                      onUpdateFields={(fields) => void handleUpdateFields(fields)}
                      onApprove={() => void handleApprove()}
                      onNext={() => stepQueue(1)}
                    />
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center p-6 text-xs text-secondary text-center">
              Hàng đợi trống — kéo thả tệp PDF hoặc ảnh scan vào góc trái dưới để bắt đầu.
            </div>
          )}
        </div>
      )}

      <VaultSheet
        open={vaultOpen}
        entries={detail?.vault ?? []}
        auditLogs={detail?.audit_logs ?? []}
        onClose={() => setVaultOpen(false)}
      />

      <CommandPalette
        open={cmdOpen}
        docs={docs}
        piiMasked={piiMasked}
        onClose={() => setCmdOpen(false)}
        onSelectDoc={selectDocAndCloseMobile}
        onTogglePii={() => setPiiMasked((v) => !v)}
        onOpenVault={() => setVaultOpen(true)}
        onRotate={() => setRotation((r) => (r + 90) % 360)}
      />

      {/* System Status Modal */}
      {statusOpen && sysStatus && (
        <div
          onClick={() => setStatusOpen(false)}
          className="fixed inset-0 z-50 bg-black/30 flex items-center justify-center p-4"
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="status-modal-title"
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-[440px] rounded-lg border border-hairline bg-surface p-4 space-y-3 text-xs shadow-xl"
          >
            <div className="flex items-center justify-between font-semibold text-sm text-ink">
              <h2 id="status-modal-title">Trạng thái hệ thống và tích hợp (.env)</h2>
              <kbd className="kbd">Esc</kbd>
            </div>
            <div className="divide-y divide-hairline border border-hairline rounded-md px-3">
              {[
                ["Lưu trữ", sysStatus.storage],
                ["Đồng bộ Supabase", sysStatus.supabase_sync ? "Đã bật" : "Chưa cấu hình .env"],
                [
                  "Mã hóa PII Vault",
                  sysStatus.vault_encrypted ? "Encrypt-then-MAC (v1)" : "Chưa đặt khóa .env",
                ],
                ["Bảo vệ API Token", sysStatus.api_token_required ? "Đang bật" : "Tắt (localhost)"],
                [
                  "Bộ trích xuất",
                  sysStatus.llm_model
                    ? `LLM (${sysStatus.llm_model})`
                    : sysStatus.extractor_default,
                ],
                ["OCR ảnh scan cục bộ", sysStatus.ocr_ready ? "RapidOCR sẵn sàng" : "Chưa cài"],
                ["Webhook duyệt n8n", sysStatus.n8n_webhook_enabled ? "Đã bật" : "Chưa cấu hình .env"],
              ].map(([k, v]) => (
                <div key={k} className="py-2 flex items-center justify-between gap-3">
                  <span className="text-secondary">{k}</span>
                  <span className="font-mono text-ink text-right">{v}</span>
                </div>
              ))}
            </div>
            <div className="text-xs text-secondary">
              Cấu hình chi tiết tại <code className="font-mono text-ink">.env.example</code> và{" "}
              <code className="font-mono text-ink">docs/DEPLOYMENT_CHECKLIST.md</code>.
            </div>
          </div>
        </div>
      )}

      {/* Paste Raw Text Modal */}
      {pasteOpen && (
        <div
          onClick={() => setPasteOpen(false)}
          className="fixed inset-0 z-50 bg-black/30 flex items-center justify-center p-4"
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="paste-modal-title"
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-[540px] rounded-lg border border-hairline bg-surface p-4 space-y-3 text-xs shadow-xl"
          >
            <div className="flex items-center justify-between font-semibold text-sm text-ink">
              <h2 id="paste-modal-title">Dán nhanh văn bản hóa đơn hoặc hợp đồng</h2>
              <kbd className="kbd">Esc</kbd>
            </div>
            <div className="space-y-1">
              <label htmlFor="paste-title" className="block text-xs text-secondary">
                Tên hồ sơ
              </label>
              <input
                id="paste-title"
                type="text"
                value={pasteTitle}
                onChange={(e) => setPasteTitle(e.target.value)}
                placeholder="vd: hop-dong-thang-5.txt"
                className="w-full h-9 px-2.5 rounded border border-hairline bg-app text-xs font-mono text-ink outline-none focus:border-accent"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="paste-body" className="block text-xs text-secondary">
                Nội dung chứng từ
              </label>
              <textarea
                id="paste-body"
                rows={9}
                value={pasteBody}
                onChange={(e) => setPasteBody(e.target.value)}
                placeholder="Dán nội dung chứng từ tiếng Việt vào đây — ThưKý sẽ tự che PII cục bộ và trích xuất..."
                className="w-full p-2.5 rounded border border-hairline bg-app text-xs font-mono text-ink outline-none focus:border-accent resize-y"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setPasteOpen(false)}
                className="pressable h-8 px-3 rounded border border-hairline hover:bg-subtle text-ink"
              >
                Hủy
              </button>
              <button
                type="button"
                disabled={uploading || !pasteBody.trim()}
                onClick={() => void handlePasteSubmit()}
                className="pressable h-8 px-3.5 rounded bg-accent hover:bg-accent-hover text-accent-fg font-semibold disabled:opacity-50"
              >
                {uploading ? "Đang xử lý..." : "Che PII & Trích xuất"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Shortcut Cheatsheet */}
      {helpOpen && (
        <div
          onClick={() => setHelpOpen(false)}
          className="fixed inset-0 z-50 bg-black/30 flex items-center justify-center p-4"
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="help-modal-title"
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-[400px] rounded-lg border border-hairline bg-surface p-4 space-y-2.5 text-xs shadow-xl"
          >
            <div className="flex items-center justify-between font-semibold text-sm text-ink">
              <h2 id="help-modal-title">Phím tắt bàn duyệt</h2>
              <kbd className="kbd">Esc</kbd>
            </div>
            <div className="space-y-2 pt-1 text-secondary">
              <div className="flex justify-between items-center gap-3">
                <span>Chuyển hồ sơ tiếp / trước</span>
                <span className="shrink-0">
                  <kbd className="kbd">J</kbd> <kbd className="kbd">K</kbd>
                </span>
              </div>
              <div className="flex justify-between items-center gap-3">
                <span>Xác nhận trường &amp; nhảy ô kế tiếp</span>
                <span className="shrink-0">
                  <kbd className="kbd">Tab</kbd> <kbd className="kbd">Enter</kbd>
                </span>
              </div>
              <div className="flex justify-between items-center gap-3">
                <span>Bật / tắt che PII (DecryptedText)</span>
                <kbd className="kbd">M</kbd>
              </div>
              <div className="flex justify-between items-center gap-3">
                <span>Mở PII Vault &amp; Nhật ký</span>
                <kbd className="kbd">V</kbd>
              </div>
              <div className="flex justify-between items-center gap-3">
                <span>Xoay trang scan 90°</span>
                <kbd className="kbd">R</kbd>
              </div>
              <div className="flex justify-between items-center gap-3">
                <span>Tìm nhanh / Command Palette</span>
                <span className="shrink-0">
                  <kbd className="kbd">Ctrl</kbd> <kbd className="kbd">K</kbd>
                </span>
              </div>
              <div className="flex justify-between items-center gap-3">
                <span>Duyệt &amp; mở hồ sơ kế tiếp</span>
                <span className="shrink-0">
                  <kbd className="kbd">Ctrl</kbd> <kbd className="kbd">Enter</kbd>
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
