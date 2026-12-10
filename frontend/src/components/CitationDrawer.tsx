"use client";
import { useEffect, useRef } from "react";
import type { Citation } from "@/lib/api";
import Markdown from "./Markdown";

export default function CitationDrawer({ citation, onClose }: { citation: Citation | null; onClose: () => void }) {
  const closeButton = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onCloseRef.current = onClose;
  });
  const open = citation !== null;

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseRef.current();
    };
    document.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // stop the page scrolling behind the panel
    closeButton.current?.focus();
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [open]);

  if (!citation) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-end sm:items-stretch" role="dialog" aria-modal="true" aria-label={`Source ${citation.id}`}>
      <button type="button" aria-label="Close source" tabIndex={-1} onClick={onClose} className="absolute inset-0 cursor-default bg-ink/40" />
      <aside className="relative flex max-h-[85vh] w-full flex-col border-t-2 border-ink bg-paper shadow-lab sm:max-h-none sm:w-[30rem] sm:border-l-2 sm:border-t-0">
        <div className="flex items-start justify-between gap-3 border-b-2 border-ink p-5">
          <div className="min-w-0">
            <p className="font-mono text-xs uppercase tracking-widest text-muted">Source [{citation.id}]</p>
            <p className="mt-1 font-display text-xl font-bold">
              {citation.library} {citation.version}
            </p>
            {citation.heading && <p className="text-sm text-muted">{citation.heading}</p>}
          </div>
          <button
            ref={closeButton}
            type="button"
            onClick={onClose}
            className="rounded-lg border-2 border-ink bg-mustard px-3 py-1 font-mono text-sm font-bold shadow-lab-sm"
          >
            Close
          </button>
        </div>
        <div className="overflow-y-auto p-5">
          <Markdown>{citation.content}</Markdown>
          {citation.source_url && (
            <a
              href={citation.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-4 inline-block text-sm font-semibold underline decoration-mustard decoration-2 underline-offset-4"
            >
              Open the full release notes ↗
            </a>
          )}
        </div>
      </aside>
    </div>
  );
}