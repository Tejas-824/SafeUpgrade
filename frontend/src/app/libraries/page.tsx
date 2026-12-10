"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Notice from "@/components/Notice";
import Pagination from "@/components/Pagination";
import { ApiError, listLibraries, type Ecosystem, type LibrarySummary, type Page } from "@/lib/api";

const PAGE_SIZE = 6;
const FILTERS: { value: "all" | Ecosystem; label: string }[] = [
  { value: "all", label: "All" },
  { value: "npm", label: "npm" },
  { value: "pypi", label: "PyPI" },
];

interface Result {
  key: string;
  data: Page<LibrarySummary> | null;
  error: string | null;
}

export default function LibrariesPage() {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [eco, setEco] = useState<"all" | Ecosystem>("all");
  const [page, setPage] = useState(1);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebounced(q);
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [q]);

  const key = `${eco}|${debounced}|${page}|${attempt}`;
  const loading = result?.key !== key;

  useEffect(() => {
    let stale = false;
    listLibraries({ ecosystem: eco === "all" ? undefined : eco, q: debounced, page, pageSize: PAGE_SIZE })
      .then((data) => !stale && setResult({ key, data, error: null }))
      .catch((err) => !stale && setResult({ key, data: null, error: err instanceof ApiError ? err.message : "Could not load libraries." }));
    return () => {
      stale = true;
    };
  }, [key, eco, debounced, page]);

  const data = result?.data ?? null;
  const error = !loading ? result?.error : null;

  return (
    <main className="mx-auto w-full max-w-5xl px-5 pb-24 pt-12">
      <h1 className="font-display text-4xl font-bold tracking-tight">The library</h1>
      <p className="mt-2 max-w-xl text-muted">Every package whose release notes we can crash-test against.</p>

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <div className="min-w-60 flex-1">
          <label htmlFor="search" className="sr-only">
            Search libraries
          </label>
          <input
            id="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            maxLength={100}
            placeholder="Search by name, e.g. react"
            className="w-full rounded-lg border-2 border-ink bg-paper px-4 py-2.5"
          />
        </div>
        <div className="flex gap-2" role="group" aria-label="Filter by ecosystem">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              aria-pressed={eco === f.value}
              onClick={() => {
                setEco(f.value);
                setPage(1);
              }}
              className={`rounded-lg border-2 border-ink px-4 py-2 font-mono text-sm font-bold shadow-lab-sm ${
                eco === f.value ? "bg-mustard" : "bg-paper hover:bg-mustard/50"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="mt-6">
          <Notice
            tone="error"
            title="Couldn't load the library"
            action={
              <button
                type="button"
                onClick={() => setAttempt((n) => n + 1)}
                className="rounded-lg border-2 border-ink bg-mustard px-4 py-1.5 text-sm font-bold shadow-lab-sm"
              >
                Try again
              </button>
            }
          >
            {error}
          </Notice>
        </div>
      )}

      {loading && !data && (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-hidden="true">
          {Array.from({ length: PAGE_SIZE }).map((_, i) => (
            <div key={i} className="h-36 animate-pulse rounded-xl border-2 border-line bg-paper" />
          ))}
        </div>
      )}

      {data && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <p className="mt-6 font-mono text-sm text-muted">{data.total} libraries</p>
          {data.items.length === 0 ? (
            <div className="mt-4">
              <Notice title="No libraries match your search">Try a different name or clear the filter.</Notice>
            </div>
          ) : (
            <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.items.map((lib) => (
                <li key={`${lib.ecosystem}:${lib.name}`}>
                  <Link
                    href={`/libraries/${lib.ecosystem}/${encodeURIComponent(lib.name)}`}
                    className="block h-full rounded-xl border-2 border-ink bg-paper p-5 shadow-lab transition hover:-translate-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <p className="font-display text-xl font-bold">{lib.name}</p>
                      <span className="rounded border border-ink px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase">{lib.ecosystem}</span>
                    </div>
                    <p className="mt-3 font-mono text-sm text-muted">latest {lib.latest_version ?? "n/a"}</p>
                    <p className="font-mono text-sm text-muted">{lib.release_count} releases</p>
                    <p className="mt-3 truncate text-xs text-muted">{lib.github_repo}</p>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Pagination
            page={data.page}
            pages={data.pages}
            disabled={loading}
            onChange={(p) => {
              setPage(p);
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          />
        </div>
      )}
    </main>
  );
}