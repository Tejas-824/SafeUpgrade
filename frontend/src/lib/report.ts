export type Verdict = "safe" | "caution" | "breaks" | "nodata";

/** Rewrites [3] as a markdown link to #cite-3, but never inside code. */
export function linkCitations(markdown: string): string {
  return markdown
    .split(/(```[\s\S]*?```|`[^`\n]*`)/g)
    .map((part, i) => (i % 2 === 1 ? part : part.replace(/\[(\d{1,2})\](?!\()/g, "[$1](#cite-$1)")))
    .join("");
}

/** Counts bullets under "What breaks": 0 = safe, 1-2 = caution, 3+ = breaks. */
export function verdictOf(report: string, citationCount: number): Verdict {
  if (citationCount === 0) return "nodata";
  const section = /##\s*What breaks\s*([\s\S]*?)(?=\n##\s|$)/i.exec(report)?.[1] ?? "";
  if (/no (documented |known )?breaking changes/i.test(section)) return "safe";
  const items = section.split("\n").filter((line) => /^\s*(?:[-*•]|\d+\.)\s+/.test(line)).length;
  if (items === 0) return section.trim() ? "caution" : "safe";
  return items >= 3 ? "breaks" : "caution";
}