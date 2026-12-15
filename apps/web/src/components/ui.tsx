import React from "react";

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

export function Card({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      style={{
        backgroundColor: "var(--surface-card)",
        borderColor: "var(--border-subtle)",
      }}
      className={cn(
        "rounded-2xl border p-5 shadow-sm backdrop-blur-md transition-colors duration-200",
        className
      )}
    >
      {children}
    </section>
  );
}

export function Button({
  children,
  onClick,
  variant = "primary",
  type = "button",
  className,
  ariaLabel,
  disabled,
}: {
  children: React.ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "danger";
  type?: "button" | "submit";
  className?: string;
  ariaLabel?: string;
  disabled?: boolean;
}) {
  const styles = {
    primary: "text-white shadow-sm hover:opacity-95 focus-visible:ring-emerald-500",
    secondary:
      "border border-slate-300/80 bg-white/80 text-slate-900 hover:bg-slate-100 dark:border-slate-700/80 dark:bg-slate-800/80 dark:text-slate-100 dark:hover:bg-slate-700",
    danger: "bg-rose-600 text-white shadow-sm hover:bg-rose-700 focus-visible:ring-rose-500",
  }[variant];

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      aria-label={ariaLabel}
      style={variant === "primary" ? { backgroundColor: "var(--accent-primary)" } : undefined}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-all duration-150 active:scale-[0.98] focus:outline-none focus-visible:ring-2 disabled:opacity-50",
        styles,
        className
      )}
    >
      {children}
    </button>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: "neutral" | "success" | "warn" | "danger";
}) {
  const toneClass = {
    neutral:
      "border border-slate-200/80 bg-slate-100/90 text-slate-800 dark:border-slate-700/80 dark:bg-slate-800/80 dark:text-slate-200",
    success:
      "border border-emerald-200/90 bg-emerald-50 text-emerald-900 dark:border-emerald-800/60 dark:bg-emerald-950/70 dark:text-emerald-200",
    warn: "border border-amber-200/90 bg-amber-50 text-amber-900 dark:border-amber-800/60 dark:bg-amber-950/70 dark:text-amber-200",
    danger:
      "border border-rose-200/90 bg-rose-50 text-rose-900 dark:border-rose-800/60 dark:bg-rose-950/70 dark:text-rose-200",
  }[tone];

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold",
        toneClass
      )}
    >
      {children}
    </span>
  );
}
