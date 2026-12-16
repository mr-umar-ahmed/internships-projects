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
      className={cn(
        "rounded-2xl border border-black/[0.08] bg-white p-5 shadow-[0_6px_24px_rgba(17,19,21,0.04)]",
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
  variant?: "primary" | "secondary" | "danger" | "ghost";
  type?: "button" | "submit";
  className?: string;
  ariaLabel?: string;
  disabled?: boolean;
}) {
  const styles = {
    primary: "bg-[#111315] text-white hover:bg-[#272A30] focus-visible:ring-[#111315]",
    secondary:
      "border border-black/15 bg-white text-[#111315] hover:bg-[#F5F6F8] focus-visible:ring-slate-500",
    danger: "bg-[#E5484D] text-white hover:bg-[#CD2B31] focus-visible:ring-rose-500",
    ghost: "text-[#5C626E] hover:bg-black/5 hover:text-[#111315]",
  }[variant];

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      aria-label={ariaLabel}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-full px-4 py-2 text-sm font-semibold transition duration-150 focus:outline-none focus-visible:ring-2 disabled:opacity-50",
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
  tone?: "neutral" | "success" | "warn" | "danger" | "blue";
}) {
  const toneClass = {
    neutral: "bg-[#F3F4F6] text-[#374151] border border-black/5",
    success: "bg-[#DBF3E4] text-[#14532D] border border-[#9CE2B5]",
    warn: "bg-[#FEF3C7] text-[#78350F] border border-[#FDE68A]",
    danger: "bg-[#FFE5E5] text-[#881337] border border-[#FECACA]",
    blue: "bg-[#E2ECFF] text-[#1E3A8A] border border-[#BDD2FF]",
  }[tone];

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold",
        toneClass
      )}
    >
      {children}
    </span>
  );
}
