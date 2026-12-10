import type { ReactNode } from "react";

type Tone = "error" | "warn" | "info";

const TONES: Record<Tone, string> = {
  error: "border-tomato bg-tomato-soft",
  warn: "border-mustard bg-mustard-soft",
  info: "border-line bg-paper",
};

export default function Notice({
  tone = "info",
  title,
  children,
  action,
}: {
  tone?: Tone;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`rounded-xl border-2 p-4 ${TONES[tone]}`}>
      <p className="font-display text-base font-bold">{title}</p>
      {children && <div className="mt-1 text-sm text-ink/80">{children}</div>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}