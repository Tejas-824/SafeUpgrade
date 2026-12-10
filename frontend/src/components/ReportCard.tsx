"use client";
import { useCallback, useMemo, useState } from "react";
import type { Ecosystem, ReportResponse } from "@/lib/api";
import { linkCitations, verdictOf } from "@/lib/report";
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

export default function ReportCard({ job, onRetry }: { job: ReportJob; onRetry: (key: string) => void }) {
  const [openId, setOpenId] = useState<number | null>(null);
  const close = useCallback(() => setOpenId(null), []);

  const result = job.result;
  const verdict = result ? verdictOf(result.report, result.citations.length) : null;
  const markdown = useMemo(() => (result ? linkCitations(result.report) : ""), [result]);
  const validIds = useMemo(() => new Set(result?.citations.map((c) => c.id) ?? []), [result]);
  const active = result?.citations.find((c) => c.id === openId) ?? null;
  const used = result?.citations.filter((c) => c.cited) ?? [];
  const unused = result?.citations.filter((c) => !c.cited) ?? [];

  const chip = (id: number, label: string) => (
    <button
      key={id}
      type="button"
      onClick={() => setOpenId(id)}
      className="max-w-[18rem] truncate rounded-md border-2 border-ink bg-paper px-2 py-1 font-mono text-xs font-semibold shadow-lab-sm transition hover:bg-mustard"
    >
      [{id}] {label}
    </button>
  );

  return (
    <article className="rounded-2xl border-2 border-ink bg-paper p-5 shadow-lab sm:p-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-display text-2xl font-bold">{job.library}</h3>
          <p className="font-mono text-sm text-muted">
            {job.from} → {job.to}
          </p>
        </div>
        {verdict && <Stamp verdict={verdict} />}
      </header>

      <div className="mt-4" aria-live="polite">
        {job.status === "queued" && <p className="text-sm text-muted">Waiting for its turn…</p>}

        {job.status === "running" && (
          <div>
            <p className="text-sm font-semibold">Crash-testing against the release notes…</p>
            <div className="mt-3 space-y-2" aria-hidden="true">
              <div className="h-3 w-5/6 animate-pulse rounded bg-line" />
              <div className="h-3 w-2/3 animate-pulse rounded bg-line" />
              <div className="h-3 w-3/4 animate-pulse rounded bg-line" />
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
            <Markdown onCite={setOpenId} validIds={validIds}>
              {markdown}
            </Markdown>

            {used.length > 0 && (
              <div className="mt-5 border-t-2 border-line pt-4">
                <p className="font-mono text-xs uppercase tracking-widest text-muted">Sources used</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {used.map((c) => chip(c.id, `${c.version}${c.heading ? ` · ${c.heading}` : ""}`))}
                </div>
              </div>
            )}
            {unused.length > 0 && (
              <details className="mt-4">
                <summary className="cursor-pointer text-sm font-semibold text-muted">
                  Other notes we looked at ({unused.length})
                </summary>
                <div className="mt-2 flex flex-wrap gap-2">
                  {unused.map((c) => chip(c.id, `${c.version}${c.heading ? ` · ${c.heading}` : ""}`))}
                </div>
              </details>
            )}
            <p className="mt-4 text-xs text-muted">Written by an AI from the notes above. Check the sources before you ship.</p>
          </>
        )}
      </div>

      <CitationDrawer citation={active} onClose={close} />
    </article>
  );
}