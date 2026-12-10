"use client";
import { useState } from "react";
import type { LibrarySummary, ParsedDependency } from "@/lib/api";
import { depKey, targetIssue } from "@/lib/versions";
import Pagination from "./Pagination";

const PAGE_SIZE = 8;

interface Props {
  dependencies: ParsedDependency[];
  libraries: Map<string, LibrarySummary>;
  targets: Record<string, string>;
  selected: Set<string>;
  limit: number;
  onTarget: (key: string, value: string) => void;
  onToggle: (key: string) => void;
}

export default function DependencyTable({ dependencies, libraries, targets, selected, limit, onTarget, onToggle }: Props) {
  const [page, setPage] = useState(1);
  const pages = Math.max(1, Math.ceil(dependencies.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const rows = dependencies.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  return (
    <div>
      <ul className="space-y-3">
        {rows.map((dep) => {
          const key = depKey(dep);
          const lib = libraries.get(key);
          const target = targets[key] ?? "";
          const issue = lib ? targetIssue(dep.version, target) : null;
          const checked = selected.has(key);
          const blocked = !lib || issue !== null || (!checked && selected.size >= limit);

          return (
            <li key={key} className={`rounded-xl border-2 p-4 ${lib ? "border-ink bg-paper" : "border-line bg-paper/60"}`}>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
                <input
                  type="checkbox"
                  className="size-5 accent-tomato disabled:opacity-40"
                  checked={checked}
                  disabled={blocked}
                  onChange={() => onToggle(key)}
                  aria-label={`Include ${dep.name} in the crash test`}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-display text-lg font-bold">
                    {dep.name}
                    {dep.kind !== "runtime" && (
                      <span className="ml-2 rounded border border-line px-1.5 py-0.5 align-middle font-mono text-[10px] font-semibold uppercase text-muted">
                        {dep.kind}
                      </span>
                    )}
                  </p>
                  <p className="font-mono text-xs text-muted">
                    current {dep.version ?? "unknown"} · file says {dep.spec}
                  </p>
                </div>

                <div className="w-full sm:w-44">
                  {lib ? (
                    <>
                      <label htmlFor={`target-${key}`} className="block font-mono text-[11px] uppercase tracking-widest text-muted">
                        Upgrade to
                      </label>
                      <input
                        id={`target-${key}`}
                        value={target}
                        onChange={(e) => onTarget(key, e.target.value)}
                        maxLength={20}
                        inputMode="decimal"
                        spellCheck={false}
                        aria-invalid={issue !== null}
                        aria-describedby={issue ? `issue-${key}` : undefined}
                        className={`mt-1 w-full rounded-lg border-2 bg-cream px-3 py-1.5 font-mono text-sm ${
                          issue ? "border-tomato" : "border-ink"
                        }`}
                      />
                      {issue && (
                        <p id={`issue-${key}`} className="mt-1 text-xs font-semibold text-tomato">
                          {issue}
                        </p>
                      )}
                    </>
                  ) : (
                    <p className="text-sm text-muted">Not in our knowledge base yet.</p>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
      <Pagination page={current} pages={pages} onChange={setPage} />
    </div>
  );
}