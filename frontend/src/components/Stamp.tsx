import type { Verdict } from "@/lib/report";

const STYLES: Record<Verdict, { label: string; className: string }> = {
  safe: { label: "Safe", className: "border-safe bg-safe-soft text-safe -rotate-3" },
  caution: { label: "Caution", className: "border-mustard bg-mustard-soft text-[#8a5a00] rotate-2" },
  breaks: { label: "Breaks", className: "border-tomato bg-tomato-soft text-tomato -rotate-2" },
  unsure: { label: "Not sure", className: "border-ink bg-cream text-ink rotate-1" },
  nodata: { label: "No data", className: "border-muted bg-paper text-muted rotate-1" },
};

export default function Stamp({ verdict }: { verdict: Verdict }) {
  const style = STYLES[verdict];
  return (
    <span
      className={`stamp-in inline-block rounded-md border-2 px-3 py-1 font-mono text-xs font-bold uppercase tracking-widest ${style.className}`}
    >
      {style.label}
    </span>
  );
}