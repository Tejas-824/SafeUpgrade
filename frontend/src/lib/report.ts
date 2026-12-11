// Report helpers: the verdict type used by stamps, and turning [n] markers into clickable citation links.
export type Verdict = "safe" | "caution" | "breaks" | "unsure" | "nodata";

/** Rewrites [3] as a markdown link to #cite-3, but never inside code. */
export function linkCitations(markdown: string): string {
  return markdown
    .split(/(```[\s\S]*?```|`[^`\n]*`)/g)
    .map((part, i) => (i % 2 === 1 ? part : part.replace(/\[(\d{1,2})\](?!\()/g, "[$1](#cite-$1)")))
    .join("");
}