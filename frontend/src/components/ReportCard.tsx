// One crash-test result: library header with stamp, headline, top fixes, and details/sources shown on demand.
"use client";
import { useCallback, useMemo, useState } from "react";
import type { Ecosystem, ReportResponse } from "@/lib/api";
import { linkCitations } from "@/lib/report";
import CitationDrawer from "./CitationDrawer";
import Markdown from "./Markdown";
import Notice from "./Notice";
import Stamp from "./Stamp";

export interface ReportJob {
  key: string;
  ecosystem: Ecosystem;
  library: string;
  from: string;
  to: string;
  status: "queued" | "running" | "done" | "error";
  result?: ReportResponse;
  error?: string;
}

const TOGGLE =
  "rounded-lg border-2 border-ink bg-paper px-3 py-1.5 text-sm font-bold shadow-lab-sm transition hover:bg-mustard/50";

export default function ReportCard({ job, onRetry }: { job: ReportJob; onRetry: (key: string) => void }) {
  const [openId, setOpenId] = useState<number | null>(null);
  const [showDetails, setShowDetails] = useState(false);
  const [showSources, setShowSources] = useState(false);
  const close = useCallback(() => setOpenId(null), []);

  const result = job.result;
  const fixesMd = useMemo(() => (result ? linkCitations(result.fixes.map((f) => `- ${f}`).join("\n")) : ""), [result]);
  const detailsMd = useMemo(() => (result ? linkCitations(result.details) : ""), [result]);
  const validIds = useMemo(() => new Set(result?.citations.map((c) => c.id) ?? []), [result]);
  const active = result?.citations.find((c) => c.id === openId) ?? null;
  const usedCount = result?.citations.filter((c) => c.cited).length ?? 0;

  return (
    <article className="rounded-2xl border-2 border-ink bg-paper p-5 shadow-lab sm:p-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-display text-2xl font-bold">{job.library}</h3>
          <p className="font-mono text-sm text-muted">
            {job.from} → {job.to}
          </p>
        </div>
        {result && <Stamp verdict={result.verdict} />}
      </header>

      <div className="mt-4" aria-live="polite">
        {job.status === "queued" && <p className="text-sm text-muted">Waiting for its turn…</p>}

        {job.status === "running" && (
          <div>
            <p className="text-sm font-semibold">Crash-testing against the release notes…</p>
            <div className="mt-3 space-y-2" aria-hidden="true">
              <div className="h-3 w-5/6 animate-pulse rounded bg-line" />
              <div className="h-3 w-2/3 animate-pulse rounded bg-line" />
            </div>
          </div>
        )}

        {job.status === "error" && (
          <Notice
            tone="error"
            title="This crash test failed"
            action={
              <button
                type="button"
                onClick={() => onRetry(job.key)}
                className="rounded-lg border-2 border-ink bg-mustard px-4 py-1.5 text-sm font-bold shadow-lab-sm"
              >
                Try again
              </button>
            }
          >
            {job.error}
          </Notice>
        )}

        {job.status === "done" && result && (
          <>
            {result.cached && (
              <p className="mb-2 font-mono text-[11px] uppercase tracking-widest text-muted">Saved answer · instant</p>
            )}
            <p className="font-display text-xl font-semibold leading-snug">{result.headline}</p>

            {result.note && (
              <div className="mt-4">
                <Notice tone="warn" title="Read this too">
                  {result.note}{" "}
                  {result.note_url && (
                    <a
                      href={result.note_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-semibold underline decoration-ink decoration-2 underline-offset-2"
                    >
                      Open the release notes ↗
                    </a>
                  )}
                </Notice>
              </div>
            )}

            {result.fixes.length > 0 ? (
              <div className="mt-5">
                <p className="font-mono text-xs uppercase tracking-widest text-muted">Fix these first</p>
                <Markdown onCite={setOpenId} validIds={validIds}>
                  {fixesMd}
                </Markdown>
              </div>
            ) : (
              result.verdict === "safe" && <p className="mt-4 text-sm text-muted">Nothing to fix in the notes we checked.</p>
            )}

            <div className="mt-5 flex flex-wrap gap-3">
              {result.details && (
                <button type="button" className={TOGGLE} aria-expanded={showDetails} onClick={() => setShowDetails((v) => !v)}>
                  {showDetails ? "Hide details" : "Show details"}
                </button>
              )}
              {result.citations.length > 0 && (
                <button type="button" className={TOGGLE} aria-expanded={showSources} onClick={() => setShowSources((v) => !v)}>
                  {showSources ? "Hide sources" : `Sources (${usedCount})`}
                </button>
              )}
            </div>

            {showDetails && result.details && (
              <div className="mt-4 rounded-xl border-2 border-line bg-cream/60 p-4">
                <Markdown onCite={setOpenId} validIds={validIds}>
                  {detailsMd}
                </Markdown>
              </div>
            )}

            {showSources && (
              <div className="mt-4 flex flex-wrap gap-2">
                {result.citations.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setOpenId(c.id)}
                    className={`max-w-[18rem] truncate rounded-md border-2 border-ink bg-paper px-2 py-1 font-mono text-xs font-semibold shadow-lab-sm transition hover:bg-mustard ${
                      c.cited ? "" : "opacity-60"
                    }`}
                  >
                    [{c.id}] {c.version}
                    {c.heading ? ` · ${c.heading}` : ""}
                  </button>
                ))}
              </div>
            )}
            <p className="mt-4 text-xs text-muted">Written by an AI from the release notes. Check the sources before you ship.</p>
          </>
        )}
      </div>

      <CitationDrawer citation={active} onClose={close} />
    </article>
  );
}