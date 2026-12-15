"use client";

import React, { useEffect, useRef, useState } from "react";
import { cn } from "@/components/ui";

/**
 * React Bits / 21st.dev inspired pointer-reactive radial spotlight container.
 */
export function SpotlightCard({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const cardRef = useRef<HTMLElement | null>(null);
  const [coords, setCoords] = useState({ x: 0, y: 0, active: false });

  function handleMove(e: React.PointerEvent<HTMLElement>) {
    if (!cardRef.current) return;
    const rect = cardRef.current.getBoundingClientRect();
    setCoords({ x: e.clientX - rect.left, y: e.clientY - rect.top, active: true });
  }

  return (
    <section
      ref={cardRef}
      onPointerMove={handleMove}
      onPointerLeave={() => setCoords((prev) => ({ ...prev, active: false }))}
      style={{
        backgroundColor: "var(--surface-card)",
        borderColor: "var(--border-subtle)",
      }}
      className={cn(
        "relative overflow-hidden rounded-2xl border p-5 shadow-sm backdrop-blur-md transition-[border-color,box-shadow] duration-300 hover:shadow-md",
        className
      )}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-300"
        style={{
          opacity: coords.active ? 1 : 0,
          background: `radial-gradient(360px circle at ${coords.x}px ${coords.y}px, var(--spotlight-color), transparent 70%)`,
        }}
      />
      <div className="relative z-10">{children}</div>
    </section>
  );
}

/**
 * React Bits inspired organic aurora gradient glow for header/hero chrome.
 */
export function AuroraBackdrop() {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 top-0 -z-10 h-80 overflow-hidden">
      <div className="aurora-glow mx-auto h-72 max-w-6xl rounded-full bg-gradient-to-r from-emerald-400/20 via-sky-400/15 to-amber-300/20 blur-3xl dark:from-emerald-500/15 dark:via-cyan-500/10 dark:to-rose-500/15" />
    </div>
  );
}

/**
 * Smooth requestAnimationFrame telemetry counter inspired by 21st.dev NumberTicker.
 */
export function CountUpNumber({
  value,
  decimals = 1,
  prefix = "",
  suffix = "",
  className,
}: {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  className?: string;
}) {
  const [display, setDisplay] = useState(value);
  const prevRef = useRef(value);

  useEffect(() => {
    const startVal = prevRef.current;
    const endVal = value;
    if (startVal === endVal) return;

    const duration = 260;
    const startTime = performance.now();
    let frameId = 0;

    const step = (now: number) => {
      const elapsed = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - elapsed, 3);
      setDisplay(startVal + (endVal - startVal) * eased);
      if (elapsed < 1) {
        frameId = requestAnimationFrame(step);
      } else {
        prevRef.current = endVal;
      }
    };
    frameId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameId);
  }, [value]);

  return (
    <span className={cn("font-mono tabular-nums", className)}>
      {prefix}
      {display.toFixed(decimals)}
      {suffix}
    </span>
  );
}

/**
 * 21st.dev floating pill dock navigation with keyboard support & tactile contrast.
 */
export function SegmentedDock<T extends string>({
  items,
  activeId,
  onSelect,
  ariaLabel,
}: {
  items: ReadonlyArray<{ id: T; label: string; icon?: React.ReactNode }>;
  activeId: T;
  onSelect: (id: T) => void;
  ariaLabel: string;
}) {
  return (
    <nav
      role="tablist"
      aria-label={ariaLabel}
      style={{
        backgroundColor: "var(--surface-muted)",
        borderColor: "var(--border-subtle)",
      }}
      className="inline-flex max-w-full items-center gap-1 overflow-x-auto rounded-2xl border p-1 shadow-inner"
    >
      {items.map((item) => {
        const active = item.id === activeId;
        return (
          <button
            key={item.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onSelect(item.id)}
            style={active ? { backgroundColor: "var(--accent-primary)" } : undefined}
            className={cn(
              "inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition-all duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 sm:text-sm",
              active
                ? "text-white shadow-sm"
                : "text-slate-700 hover:bg-white/60 dark:text-slate-300 dark:hover:bg-slate-800/70"
            )}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
}
