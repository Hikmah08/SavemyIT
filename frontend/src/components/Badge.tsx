import type { ReactNode } from "react";

export type BadgeTone = "neutral" | "accent" | "success" | "warning" | "danger" | "info" | "outline";

const TONES: Record<BadgeTone, string> = {
  neutral: "bg-surface-inset text-muted border-ui-border",
  accent: "bg-accent-soft text-accent-text border-accent/25",
  success: "bg-success-soft text-success border-success/25",
  warning: "bg-warning-soft text-warning border-warning/30",
  danger: "bg-danger-soft text-danger border-danger/30",
  info: "bg-info-soft text-info border-info/25",
  outline: "bg-transparent text-muted border-ui-border",
};

const DOTS: Record<BadgeTone, string> = {
  neutral: "bg-muted",
  accent: "bg-accent",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
  outline: "bg-muted",
};

interface BadgeProps {
  children: ReactNode;
  tone?: BadgeTone;
  /** Small status dot before the label (for states such as open / closed). */
  dot?: boolean;
  icon?: ReactNode;
  size?: "sm" | "md";
  title?: string;
  className?: string;
}

/**
 * Non-interactive label for categories, statuses and metadata. Wraps long text
 * instead of overflowing, and keeps one consistent shape across the app.
 */
export function Badge({ children, tone = "neutral", dot, icon, size = "sm", title, className = "" }: BadgeProps) {
  const sizing = size === "md" ? "text-xs px-2.5 py-1 gap-1.5" : "text-[11px] px-2 py-0.5 gap-1";
  return (
    <span
      title={title}
      className={`inline-flex max-w-full items-center rounded-md border font-medium leading-snug break-words whitespace-normal align-middle ${sizing} ${TONES[tone]} ${className}`}
    >
      {dot && <span aria-hidden="true" className={`h-1.5 w-1.5 shrink-0 rounded-full ${DOTS[tone]}`} />}
      {icon && <span aria-hidden="true" className="shrink-0 inline-flex">{icon}</span>}
      <span className="min-w-0">{children}</span>
    </span>
  );
}

interface ChipButtonProps {
  children: ReactNode;
  onClick: () => void;
  tone?: BadgeTone;
  selected?: boolean;
  ariaLabel?: string;
  disabled?: boolean;
}

/** Interactive chip (filters, quick-add suggestions) with visible hover, focus and pressed states. */
export function ChipButton({ children, onClick, tone = "neutral", selected, ariaLabel, disabled }: ChipButtonProps) {
  const toneClass = selected ? "bg-accent text-on-accent border-accent" : `${TONES[tone]} hover:border-accent/60 hover:text-foreground`;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      aria-label={ariaLabel}
      disabled={disabled}
      className={`inline-flex min-h-8 max-w-full items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium leading-snug break-words whitespace-normal text-left transition-colors active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed ${toneClass}`}
    >
      {children}
    </button>
  );
}
