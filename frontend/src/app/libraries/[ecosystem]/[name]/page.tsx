"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";import Notice from "@/components/Notice";
import Pagination from "@/components/Pagination";
import { ApiError, listReleases, type Ecosystem, type Page, type ReleaseSummary } from "@/lib/api";

const PAGE_SIZE = 15;

function safeDecode(value: string) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

function formatDate(iso: string | null) {
  return iso ? new Date(iso).toLocaleDateString("en", { year: "numeric", month: "short", day: "numeric" }) : "date unknown";
}

interface Result {
  key: string;
  data: Page<ReleaseSummary> | null;
  error: string | null;
}

function ReleasesContent() {
  const params = useParams<{ ecosystem: string; name: string }>();
  const name = safeDecode(params.name);
  const valid = params.ecosystem === "npm" || params.ecosystem === "pypi";
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<Result | null>(null);

  const key = `${params.ecosystem}|${name}|${page}`;
  const loading = valid && result?.key !== key;

  useEffect(() => {
    if (!valid) return;
    let stale = false;
    listReleases(params.ecosystem as Ecosystem, name, page, PAGE_SIZE)
      .then((data) => !stale && setResult({ key, data, error: null }))
      .catch((err) => !stale && setResult({ key, data: null, error: err instanceof ApiError ? err.message : "Could not load releases." }));
    return () => {
      stale = true;
    };
  }, [key, valid, params.ecosystem, name, page]);

  const data = result?.data ?? null;
  const error = !loading ? result?.error : null;

  return (
    <main className="mx-auto w-full max-w-5xl px-5 pb-24 pt-12">
      <Link href="/libraries" className="text-sm font-semibold underline decoration-mustard decoration-2 underline-offset-4">
        ← All libraries
      </Link>
      <h1 className="mt-4 font-display text-4xl font-bold tracking-tight">{name}</h1>
      {data && <p className="mt-1 font-mono text-sm text-muted">{data.total} releases in the knowledge base</p>}

      {!valid && (
        <div className="mt-6">
          <Notice tone="error" title="Unknown ecosystem">
            The address should look like /libraries/npm/react.
          </Notice>
        </div>
      )}
      {error && (
        <div className="mt-6">
          <Notice tone="error" title="Couldn't load releases">
            {error}
          </Notice>
        </div>
      )}
      {loading && !data && (
        <div className="mt-6 space-y-3" aria-hidden="true">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl border-2 border-line bg-paper" />
          ))}
        </div>
      )}

      {data && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <ul className="mt-6 space-y-3">
            {data.items.map((r) => (
              <li key={r.version} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-ink bg-paper p-4">
                <div className="min-w-0">
                  <p className="font-mono text-lg font-bold">{r.version}</p>
                  {r.title && r.title !== r.version && <p className="truncate text-sm text-muted">{r.title}</p>}
                </div>
                <div className="flex items-center gap-4 text-sm text-muted">
                  <span>{formatDate(r.published_at)}</span>
                  <span className="font-mono">{r.chunk_count} sections</span>
                  <a
                    href={r.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-semibold text-ink underline decoration-mustard decoration-2 underline-offset-4"
                  >
                    Notes ↗
                  </a>
                </div>
              </li>
            ))}
          </ul>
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

export default function ReleasesPage() {
  // useParams() needs a Suspense boundary so Next.js 16 can prerender the page shell.
  return (
    <Suspense
      fallback={
        <main className="mx-auto w-full max-w-5xl px-5 pb-24 pt-12">
          <div className="h-10 w-48 animate-pulse rounded bg-line" aria-hidden="true" />
        </main>
      }
    >
      <ReleasesContent />
    </Suspense>
  );
}