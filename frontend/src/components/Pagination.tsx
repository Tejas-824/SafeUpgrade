"use client";

function pageList(page: number, pages: number): (number | "…")[] {
  const wanted = [1, pages, page - 1, page, page + 1].filter((p) => p >= 1 && p <= pages);
  const sorted = [...new Set(wanted)].sort((a, b) => a - b);
  const out: (number | "…")[] = [];
  sorted.forEach((p, i) => {
    if (i > 0 && p - sorted[i - 1] > 1) out.push("…");
    out.push(p);
  });
  return out;
}

const BASE =
  "rounded-lg border-2 border-ink px-3 py-1.5 font-mono text-sm font-bold shadow-lab-sm transition disabled:cursor-not-allowed disabled:opacity-40";

export default function Pagination({
  page,
  pages,
  onChange,
  disabled = false,
}: {
  page: number;
  pages: number;
  onChange: (page: number) => void;
  disabled?: boolean;
}) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pagination" className="mt-8 flex flex-wrap items-center justify-center gap-2">
      <button type="button" className={`${BASE} bg-paper`} disabled={disabled || page <= 1} onClick={() => onChange(page - 1)}>
        ← Prev
      </button>
      {pageList(page, pages).map((item, i) =>
        item === "…" ? (
          <span key={`gap-${i}`} className="px-1 font-mono text-muted" aria-hidden="true">
            …
          </span>
        ) : (
          <button
            key={item}
            type="button"
            disabled={disabled}
            aria-current={item === page ? "page" : undefined}
            aria-label={`Page ${item}`}
            onClick={() => onChange(item)}
            className={`${BASE} ${item === page ? "bg-mustard" : "bg-paper hover:bg-mustard/50"}`}
          >
            {item}
          </button>
        ),
      )}
      <button type="button" className={`${BASE} bg-paper`} disabled={disabled || page >= pages} onClick={() => onChange(page + 1)}>
        Next →
      </button>
    </nav>
  );
}