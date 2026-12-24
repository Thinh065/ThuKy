"use client";

import { useRef, useState } from "react";
import { Upload } from "lucide-react";

interface SpotlightDropzoneProps {
  busy: boolean;
  compact?: boolean;
  onUploadFiles: (files: File[]) => void;
}

/** Vùng thả nhiều file PDF/ảnh scan với ánh sáng spotlight mỏng (React Bits Free `SpotlightCard`). */
export function SpotlightDropzone({
  busy,
  compact = false,
  onUploadFiles,
}: SpotlightDropzoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty("--mx", `${e.clientX - rect.left}px`);
    e.currentTarget.style.setProperty("--my", `${e.clientY - rect.top}px`);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    if (busy) return;
    const list = Array.from(e.dataTransfer.files ?? []);
    if (list.length > 0) onUploadFiles(list);
  };

  const triggerPick = () => {
    if (!busy) inputRef.current?.click();
  };

  const hiddenInput = (
    <input
      ref={inputRef}
      type="file"
      multiple
      accept=".pdf,.txt,.jpg,.jpeg,.png,.webp,.tif,.tiff"
      className="hidden"
      onChange={(e) => {
        const list = Array.from(e.target.files ?? []);
        if (list.length > 0) onUploadFiles(list);
        e.target.value = "";
      }}
    />
  );

  if (compact) {
    return (
      <>
        {hiddenInput}
        <button
          type="button"
          disabled={busy}
          onClick={triggerPick}
          aria-label="Nạp tệp PDF hoặc ảnh scan"
          title="Nạp PDF / ảnh scan"
          className="pressable w-9 h-9 rounded-md border border-dashed border-hairline hover:border-accent bg-surface flex items-center justify-center text-secondary hover:text-ink disabled:opacity-50"
        >
          <Upload className="w-4 h-4" />
        </button>
      </>
    );
  }

  return (
    <div
      role="button"
      tabIndex={busy ? -1 : 0}
      aria-label="Nạp tệp PDF hoặc ảnh scan vào hàng đợi"
      aria-disabled={busy}
      onMouseMove={handleMouseMove}
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={handleDrop}
      onClick={triggerPick}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          triggerPick();
        }
      }}
      className={`spotlight-dropzone pressable rounded-md border border-dashed p-3 text-center cursor-pointer ${
        dragOver ? "border-accent bg-surface" : "border-hairline hover:border-accent"
      } ${busy ? "opacity-60 pointer-events-none" : ""}`}
    >
      {hiddenInput}
      <div className="flex items-center justify-center gap-1.5 text-xs font-medium text-ink">
        <Upload className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
        <span>{busy ? "Đang nạp & che PII..." : "Nạp PDF / ảnh scan"}</span>
      </div>
      <div className="text-xs text-muted mt-1 leading-snug">
        {dragOver ? "Thả tệp để nạp ngay" : "Kéo thả tệp · OCR cục bộ"}
      </div>
    </div>
  );
}
