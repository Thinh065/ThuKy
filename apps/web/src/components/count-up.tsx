"use client";

import { useEffect, useRef, useState } from "react";
import { formatVnd } from "@/lib/types";

interface CountUpVndProps {
  value: number;
  className?: string;
}

/** Bộ đếm số tiền VND mượt (lấy cảm hứng React Bits Free `CountUp`), chuẩn `tabular-nums`. */
export function CountUpVnd({ value, className }: CountUpVndProps) {
  const [display, setDisplay] = useState(value);
  const fromRef = useRef(value);

  useEffect(() => {
    const startVal = fromRef.current;
    if (startVal === value) return;
    fromRef.current = value;

    if (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      setDisplay(value);
      return;
    }

    let rafId = 0;
    const duration = 220;
    const start = performance.now();

    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(Math.round(startVal + (value - startVal) * eased));
      if (t < 1) rafId = requestAnimationFrame(tick);
      else setDisplay(value);
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [value]);

  return <span className={`font-mono tabular-nums ${className ?? ""}`}>{formatVnd(display)}</span>;
}
