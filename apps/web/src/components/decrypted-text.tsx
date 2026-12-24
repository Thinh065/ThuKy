"use client";

import { useEffect, useRef, useState } from "react";

const CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789[]_#";

interface DecryptedTextProps {
  text: string;
  animateOnChange?: boolean;
  className?: string;
  style?: React.CSSProperties;
  title?: string;
}

/**
 * Hiệu ứng giải mã/che PII gọn ~210ms (lấy cảm hứng React Bits Free `DecryptedText`),
 * tự tôn trọng `prefers-reduced-motion` và không chặn thao tác bàn phím.
 */
export function DecryptedText({
  text,
  animateOnChange = true,
  className,
  style,
  title,
}: DecryptedTextProps) {
  const [shown, setShown] = useState(text);
  const prevRef = useRef(text);

  useEffect(() => {
    if (!animateOnChange || prevRef.current === text) {
      prevRef.current = text;
      setShown(text);
      return;
    }
    prevRef.current = text;

    if (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      setShown(text);
      return;
    }

    let rafId = 0;
    const duration = 210;
    const start = performance.now();

    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const locked = Math.floor(progress * text.length);
      let out = text.slice(0, locked);
      for (let i = locked; i < text.length; i++) {
        const ch = text[i];
        out += ch === " " ? " " : CHARS[Math.floor(Math.random() * CHARS.length)];
      }
      setShown(out);
      if (progress < 1) {
        rafId = requestAnimationFrame(step);
      } else {
        setShown(text);
      }
    };

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [text, animateOnChange]);

  return (
    <span className={className} style={style} title={title}>
      {shown}
    </span>
  );
}
