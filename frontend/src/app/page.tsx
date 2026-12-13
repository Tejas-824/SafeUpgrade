// Home page: upload a dependency file, confirm current versions, pick targets, run the crash test, read cited reports.
"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import DependencyTable from "@/components/DependencyTable";
import Notice from "@/components/Notice";
import ReportCard, { type ReportJob } from "@/components/ReportCard";
import Stamp from "@/components/Stamp";
import UploadBox from "@/components/UploadBox";
import {
  ApiError,
  checkHealth,
  createReport,
  getTargets,
  listLibraries,
  parseDependencyFile,
  type LibrarySummary,
  type ParseResult,
} from "@/lib/api";
import type { Verdict } from "@/lib/report";
import { depKey, targetIssue } from "@/lib/versions";

const MAX_PER_RUN = 3; // protects the free LLM quota
const clean = (value: string) => value.trim().replace(/^v/, "");

const STEPS = [
  ["1", "Drop your file", "We read your dependencies and current versions."],
  ["2", "Pick targets", "Check your versions and choose where to upgrade to."],
  ["3", "Read the report", "Every claim links to a real release note."],
];

async function loadAllLibraries(): Promise<Map<string, LibrarySummary>> {
  const map = new Map<string, LibrarySummary>();
  for (let page = 1; page <= 10; page++) {
    const res = await listLibraries({ page, pageSize: 100 });
    res.items.forEach((lib) => map.set(depKey(lib), lib));
    if (page >= res.pages) break;
  }
  return map;
}

export default function Home() {
  const [apiDown, setApiDown] = useState(false);
  const [waking, setWaking] = useState(false);
  const [libraries, setLibraries] = useState<Map<string, LibrarySummary> | null>(null);
  const [parsed, setParsed] = useState<ParseResult | null>(null);
  const [parsing, setParsing] = useState(false);
  const [parseError, setParseError] = useState<string | null>(null);
  const [currents, setCurrents] = useState<Record<string, string>>({});
  const [targets, setTargets] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [jobs, setJobs] = useState<ReportJob[]>([]);
  const [running, setRunning] = useState(false);
  const runToken = useRef(0); // bumping this cancels a run that is in progress
  const resultsRef = useRef<HTMLElement>(null);

  const connect = useCallback(async () => {
    setApiDown(false);
    // The free server sleeps when idle and needs about a minute to wake, so retry for roughly 100 seconds.
    for (let attempt = 0; attempt < 8; attempt++) {
      try {
        await checkHealth();
        setLibraries(await loadAllLibraries());
        setWaking(false);
        return;
      } catch {
        if (attempt === 0) setWaking(true);
        await new Promise((resolve) => setTimeout(resolve, 5000));
      }
    }
    setWaking(false);
    setApiDown(true);
  }, []);

  useEffect(() => {
    void connect();
  }, [connect]);

  async function handleFile(file: File) {
    runToken.current += 1;
    setParsing(true);
    setParseError(null);
    setJobs([]);
    setRunning(false);
    try {
      const libs = libraries ?? (await loadAllLibraries());
      if (!libraries) setLibraries(libs);
      const result = await parseDependencyFile(file);
      // packages we can actually test come first
      const sorted = [...result.dependencies].sort((a, b) => Number(libs.has(depKey(b))) - Number(libs.has(depKey(a))));

      const nextCurrents: Record<string, string> = {};
      const nextTargets: Record<string, string> = {};
      for (const dep of sorted) {
        const key = depKey(dep);
        nextCurrents[key] = dep.version ?? "";
        const latest = libs.get(key)?.latest_version;
        if (latest) nextTargets[key] = latest;
      }

      // Safer default target: the newest release inside the user's current major (a smaller, more accurate test).
      const known = sorted.filter((d) => d.version && libs.has(depKey(d))).slice(0, 12);
      const picks = await Promise.allSettled(known.map((d) => getTargets(d.ecosystem, d.name, d.version as string)));
      picks.forEach((pick, i) => {
        if (pick.status !== "fulfilled") return;
        const best = pick.value.latest_in_major ?? pick.value.next_major;
        if (best) nextTargets[depKey(known[i])] = best;
      });

      const preselected = sorted
        .filter((d) => libs.has(depKey(d)) && targetIssue(nextCurrents[depKey(d)], nextTargets[depKey(d)] ?? "") === null)
        .slice(0, MAX_PER_RUN)
        .map(depKey);

      setParsed({ ...result, dependencies: sorted });
      setCurrents(nextCurrents);
      setTargets(nextTargets);
      setSelected(new Set(preselected));
    } catch (err) {
      setParsed(null);
      setParseError(err instanceof ApiError ? err.message : "Could not read that file.");
    } finally {
      setParsing(false);
    }
  }

  const runnable = useMemo(
    () =>
      !parsed
        ? []
        : parsed.dependencies.filter((d) => {
            const key = depKey(d);
            return selected.has(key) && libraries?.has(key) && targetIssue(currents[key] ?? null, targets[key] ?? "") === null;
          }),
    [parsed, selected, libraries, currents, targets],
  );

  function toggle(key: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else if (next.size < MAX_PER_RUN) next.add(key);
      return next;
    });
  }

  async function execute(job: ReportJob, token: number) {
    const patch = (changes: Partial<ReportJob>) =>
      setJobs((prev) => prev.map((j) => (j.key === job.key ? { ...j, ...changes } : j)));
    patch({ status: "running", error: undefined });
    try {
      const result = await createReport({
        ecosystem: job.ecosystem,
        library: job.library,
        from_version: job.from,
        to_version: job.to,
      });
      if (token === runToken.current) patch({ status: "done", result });
    } catch (err) {
      if (token === runToken.current) {
        patch({ status: "error", error: err instanceof ApiError ? err.message : "Something went wrong." });
      }
    }
  }

  async function runCrashTest() {
    if (runnable.length === 0) return;
    const token = ++runToken.current;
    const queue: ReportJob[] = runnable.map((d) => ({
      key: depKey(d),
      ecosystem: d.ecosystem,
      library: d.name,
      from: clean(currents[depKey(d)] ?? ""),
      to: clean(targets[depKey(d)] ?? ""),
      status: "queued",
    }));
    setJobs(queue);
    setRunning(true);
    requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    for (const job of queue) {
      if (token !== runToken.current) return;
      await execute(job, token); // one at a time keeps us inside the free API rate limits
    }
    if (token === runToken.current) setRunning(false);
  }

  function retry(key: string) {
    const job = jobs.find((j) => j.key === key);
    if (job) void execute(job, runToken.current);
  }

  function startOver() {
    runToken.current += 1;
    setParsed(null);
    setJobs([]);
    setRunning(false);
    setParseError(null);
  }

  const supported = parsed ? parsed.dependencies.filter((d) => libraries?.has(depKey(d))).length : 0;
  const finished = jobs.filter((j) => j.status === "done" || j.status === "error").length;
  const tally = jobs.reduce(
    (acc, j) => {
      if (j.result) acc[j.result.verdict] += 1;
      return acc;
    },
    { safe: 0, caution: 0, breaks: 0, unsure: 0, nodata: 0 } as Record<Verdict, number>,
  );

  return (
    <main className="mx-auto w-full max-w-5xl px-5 pb-24 pt-12 sm:pt-16">
      <section className="max-w-3xl">
        <div className="flex flex-wrap gap-3">
          <Stamp verdict="safe" />
          <Stamp verdict="caution" />
          <Stamp verdict="breaks" />
        </div>
        <h1 className="mt-6 font-display text-4xl font-bold leading-[1.05] tracking-tight sm:text-6xl">
          Know what breaks <span className="bg-mustard px-2">before</span> you upgrade.
        </h1>
        <p className="mt-5 max-w-xl text-lg text-muted">
          Drop in your <code className="font-mono text-ink">package.json</code> or{" "}
          <code className="font-mono text-ink">requirements.txt</code>. We crash-test the upgrade against the real release
          notes and show what to fix, with sources.
        </p>
      </section>

      <ol className="mt-10 grid gap-3 sm:grid-cols-3">
        {STEPS.map(([n, title, text]) => (
          <li key={n} className="rounded-xl border-2 border-line bg-paper/70 p-4">
            <p className="font-mono text-xs font-bold text-tomato">STEP {n}</p>
            <p className="mt-1 font-display text-lg font-bold">{title}</p>
            <p className="text-sm text-muted">{text}</p>
          </li>
        ))}
      </ol>

      {waking && (
        <div className="mt-8">
          <Notice tone="info" title="Waking up the server…">
            The free hosting goes to sleep when nobody is using it. This takes up to a minute, then everything works.
          </Notice>
        </div>
      )}      

      {apiDown && (
        <div className="mt-8">
          <Notice
            tone="error"
            title="Can't reach the SafeUpgrade server"
            action={
              <button
                type="button"
                onClick={() => void connect()}
                className="rounded-lg border-2 border-ink bg-mustard px-4 py-1.5 text-sm font-bold shadow-lab-sm"
              >
                Try again
              </button>
            }
          >
            Start the backend with <code className="font-mono">uvicorn app.main:app --reload --port 8000</code>, then try again.
          </Notice>
        </div>
      )}

      <section className="mt-12">
        <p className="font-mono text-xs uppercase tracking-widest text-muted">Step 1 · Your dependency file</p>
        <div className="mt-3">
          <UploadBox onFile={(f) => void handleFile(f)} busy={parsing} />
        </div>
        {parseError && (
          <div className="mt-4">
            <Notice tone="error" title="We couldn't use that file">
              {parseError}
            </Notice>
          </div>
        )}
      </section>

      {parsed && (
        <section className="mt-12">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="font-mono text-xs uppercase tracking-widest text-muted">Step 2 · Pick what to test</p>
              <p className="mt-1 font-display text-2xl font-bold">{parsed.dependencies.length} dependencies found</p>
              <p className="text-sm text-muted">
                {parsed.source_file} · {supported} in our knowledge base
              </p>
            </div>
            <button
              type="button"
              onClick={startOver}
              className="rounded-lg border-2 border-ink bg-paper px-4 py-1.5 text-sm font-bold shadow-lab-sm transition hover:bg-mustard/50"
            >
              Start over
            </button>
          </div>

          {parsed.warnings.length > 0 && (
            <div className="mt-4">
              <Notice tone="warn" title={`${parsed.warnings.length} line(s) were skipped`}>
                {parsed.warnings.slice(0, 5).join(" ")}
              </Notice>
            </div>
          )}

          {libraries && supported === 0 ? (
            <div className="mt-4">
              <Notice tone="warn" title="None of these packages are in our knowledge base yet">
                Right now we cover: {[...libraries.values()].map((l) => l.name).join(", ")}.
              </Notice>
            </div>
          ) : (
            libraries && (
              <div className="mt-5">
                <DependencyTable
                  dependencies={parsed.dependencies}
                  libraries={libraries}
                  currents={currents}
                  targets={targets}
                  selected={selected}
                  limit={MAX_PER_RUN}
                  onCurrent={(key, value) => setCurrents((prev) => ({ ...prev, [key]: value }))}
                  onTarget={(key, value) => setTargets((prev) => ({ ...prev, [key]: value }))}
                  onToggle={toggle}
                />
                <div className="mt-8">
                  <p className="font-mono text-xs uppercase tracking-widest text-muted">Step 3 · Run it</p>
                  <div className="mt-3 flex flex-wrap items-center gap-4">
                    <button
                      type="button"
                      onClick={() => void runCrashTest()}
                      disabled={running || parsing || runnable.length === 0}
                      className="rounded-lg border-2 border-ink bg-tomato px-6 py-3 font-display text-base font-bold text-white shadow-lab transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0"
                    >
                      {running
                        ? `Testing ${Math.min(finished + 1, jobs.length)} of ${jobs.length}…`
                        : `Start crash test (${runnable.length})`}
                    </button>
                    <p className="text-sm text-muted">Up to {MAX_PER_RUN} libraries per run keeps the free AI quota safe.</p>
                  </div>
                </div>
              </div>
            )
          )}
        </section>
      )}

      {jobs.length > 0 && (
        <section ref={resultsRef} className="mt-16 scroll-mt-24">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 className="font-display text-3xl font-bold">Crash-test results</h2>
            <p className="font-mono text-sm text-muted">
              {tally.breaks} breaks · {tally.caution} caution · {tally.safe} safe · {tally.unsure} unsure
            </p>
          </div>
          <div className="mt-6 space-y-6">
            {jobs.map((job) => (
              <ReportCard key={job.key} job={job} onRetry={retry} />
            ))}
          </div>
        </section>
      )}
    </main>
  );
}