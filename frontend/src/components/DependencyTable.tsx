// Paginated dependency list: tick what to test, fix the current version, and pick or type the target (validated live).
"use client";
import { useEffect, useState } from "react";
import { getTargets, type LibrarySummary, type ParsedDependency, type TargetSuggestions } from "@/lib/api";
import { depKey, parseStable, targetIssue } from "@/lib/versions";
import Pagination from "./Pagination";

const PAGE_SIZE = 8;
const RELATED: Record<string, string> = { "react-dom": "react", "eslint-config-next": "next" };

function missingMessage(name: string): string {
  if (name.startsWith("@types/")) return "Type definitions only. There are no release notes to check.";
  if (name.startsWith("@tailwindcss/")) return "Ships with tailwindcss. Test tailwindcss instead.";
  const related = RELATED[name];
  return related ? `Ships with ${related}. Test ${related} instead.` : "Not in our knowledge base yet.";
}

interface RowProps {
  dep: ParsedDependency;
  lib: LibrarySummary | undefined;
  current: string;
  target: string;
  checked: boolean;
  canAdd: boolean;
  onCurrent: (value: string) => void;
  onTarget: (value: string) => void;
  onToggle: () => void;
}

function DependencyRow({ dep, lib, current, target, checked, canAdd, onCurrent, onTarget, onToggle }: RowProps) {
  const key = depKey(dep);
  const [picks, setPicks] = useState<{ forKey: string; data: TargetSuggestions } | null>(null);
  const currentOk = parseStable(current) !== null;
  const wanted = `${key}|${current.trim()}`;

  // Quick picks come from the server, 400 ms after the user stops typing the current version.
  useEffect(() => {
    if (!lib || !currentOk) return;
    let stale = false;
    const timer = setTimeout(() => {
      getTargets(dep.ecosystem, dep.name, current.trim().replace(/^v/, ""))
        .then((data) => {
          if (!stale) setPicks({ forKey: wanted, data });
        })
        .catch(() => {
          /* quick picks are optional, so a failure is fine */
        });
    }, 400);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [lib, currentOk, current, dep.ecosystem, dep.name, wanted]);

  const shown = picks?.forKey === wanted ? picks.data : null;
  const major = parseStable(current)?.[0];
  const options: { label: string; version: string }[] = [];
  const add = (label: string, version: string | null | undefined) => {
    if (version && !options.some((o) => o.version === version)) options.push({ label, version });
  };
  if (shown) {
    add(`Latest ${major}.x`, shown.latest_in_major);
    add("Next major", shown.next_major);
    add("Latest", shown.latest);
  }

  const currentIssue = !lib
    ? null
    : current.trim() === ""
      ? "Enter your current version."
      : currentOk
        ? null
        : "Use a version like 10.4.2.";
  const issue = lib && !currentIssue ? targetIssue(current, target) : null;
  const blocked = !lib || currentIssue !== null || issue !== null || (!checked && !canAdd);
  const guessed = !dep.pinned && dep.version !== null;

  return (
    <li className={`rounded-xl border-2 p-4 ${lib ? "border-ink bg-paper" : "border-line bg-paper/60"}`}>
      <div className="flex items-start gap-3">
        <input
          type="checkbox"
          className="mt-1 size-5 accent-tomato disabled:opacity-40"
          checked={checked}
          disabled={blocked}
          onChange={onToggle}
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
          <p className="font-mono text-xs text-muted">file says {dep.spec}</p>

          {!lib ? (
            <p className="mt-2 text-sm text-muted">{missingMessage(dep.name)}</p>
          ) : (
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor={`current-${key}`} className="block font-mono text-[11px] uppercase tracking-widest text-muted">
                  Current version
                </label>
                <input
                  id={`current-${key}`}
                  value={current}
                  onChange={(e) => onCurrent(e.target.value)}
                  maxLength={20}
                  spellCheck={false}
                  aria-invalid={currentIssue !== null}
                  className={`mt-1 w-full rounded-lg border-2 bg-cream px-3 py-1.5 font-mono text-sm ${
                    currentIssue ? "border-tomato" : "border-ink"
                  }`}
                />
                {currentIssue ? (
                  <p className="mt-1 text-xs font-semibold text-tomato">{currentIssue}</p>
                ) : (
                  guessed && <p className="mt-1 text-xs text-muted">Guessed from the file. Edit it if you know what is installed.</p>
                )}
              </div>

              <div>
                <label htmlFor={`target-${key}`} className="block font-mono text-[11px] uppercase tracking-widest text-muted">
                  Upgrade to
                </label>
                <input
                  id={`target-${key}`}
                  value={target}
                  onChange={(e) => onTarget(e.target.value)}
                  maxLength={20}
                  spellCheck={false}
                  aria-invalid={issue !== null}
                  className={`mt-1 w-full rounded-lg border-2 bg-cream px-3 py-1.5 font-mono text-sm ${
                    issue ? "border-tomato" : "border-ink"
                  }`}
                />
                {issue && <p className="mt-1 text-xs font-semibold text-tomato">{issue}</p>}
                {shown && !shown.latest && (
                  <p className="mt-1 text-xs text-muted">You are on the newest version we have.</p>
                )}
                {options.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {options.map((o) => (
                      <button
                        key={o.version}
                        type="button"
                        onClick={() => onTarget(o.version)}
                        className={`rounded-md border-2 border-ink px-2 py-0.5 font-mono text-[11px] font-semibold transition hover:bg-mustard ${
                          target.trim() === o.version ? "bg-mustard" : "bg-paper"
                        }`}
                      >
                        {o.label} · {o.version}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

interface Props {
  dependencies: ParsedDependency[];
  libraries: Map<string, LibrarySummary>;
  currents: Record<string, string>;
  targets: Record<string, string>;
  selected: Set<string>;
  limit: number;
  onCurrent: (key: string, value: string) => void;
  onTarget: (key: string, value: string) => void;
  onToggle: (key: string) => void;
}

export default function DependencyTable({ dependencies, libraries, currents, targets, selected, limit, onCurrent, onTarget, onToggle }: Props) {
  const [page, setPage] = useState(1);
  const pages = Math.max(1, Math.ceil(dependencies.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const rows = dependencies.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  return (
    <div>
      <ul className="space-y-3">
        {rows.map((dep) => {
          const key = depKey(dep);
          return (
            <DependencyRow
              key={key}
              dep={dep}
              lib={libraries.get(key)}
              current={currents[key] ?? ""}
              target={targets[key] ?? ""}
              checked={selected.has(key)}
              canAdd={selected.size < limit}
              onCurrent={(value) => onCurrent(key, value)}
              onTarget={(value) => onTarget(key, value)}
              onToggle={() => onToggle(key)}
            />
          );
        })}
      </ul>
      <Pagination page={current} pages={pages} onChange={setPage} />
    </div>
  );
}