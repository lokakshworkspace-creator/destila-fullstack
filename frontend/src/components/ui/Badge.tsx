import type { ReactNode } from "react";

type BadgeVariant = "neutral" | "success" | "warning" | "danger" | "info";

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  danger: "bg-rose-50 text-rose-700 border-rose-200",
  info: "bg-sky-50 text-sky-700 border-sky-200",
};

export function Badge({
  children,
  variant = "neutral",
  className = "",
}: {
  children: ReactNode;
  variant?: BadgeVariant;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}

export function severityToVariant(severity: string): BadgeVariant {
  switch (severity) {
    case "Critical":
      return "danger";
    case "Warning":
      return "warning";
    case "Watch":
      return "info";
    default:
      return "neutral";
  }
}

export function statusToVariant(status: string): BadgeVariant {
  switch (status) {
    case "Resolved":
      return "success";
    case "In Progress":
      return "info";
    case "Dismissed":
      return "neutral";
    case "Open":
    default:
      return "warning";
  }
}

export function prsToVariant(prs: number): BadgeVariant {
  if (prs >= 80) return "success";
  if (prs >= 50) return "warning";
  return "danger";
}
