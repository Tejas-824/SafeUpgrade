export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type Ecosystem = "npm" | "pypi";

export interface ParsedDependency {
  ecosystem: Ecosystem;
  name: string;
  spec: string;
  version: string | null;
  kind: "runtime" | "dev" | "peer" | "optional";
  pinned: boolean;
  note: string | null;
}
export interface ParseResult {
  ecosystem: Ecosystem;
  source_file: string;
  dependencies: ParsedDependency[];
  warnings: string[];
}
export interface LibrarySummary {
  ecosystem: Ecosystem;
  name: string;
  github_repo: string;
  release_count: number;
  latest_version: string | null;
}
export interface ReleaseSummary {
  version: string;
  title: string | null;
  published_at: string | null;
  source_url: string;
  chunk_count: number;
}
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}
export interface Citation {
  id: number;
  library: string;
  version: string;
  heading: string | null;
  source_url: string;
  content: string;
  cited: boolean;
}
export type ReportVerdict = "safe" | "caution" | "breaks" | "unsure";
export interface ReportResponse {
  library: string;
  from_version: string;
  to_version: string;
  verdict: ReportVerdict;
  headline: string;
  fixes: string[];
  details: string;
  major_jump: boolean;
  note: string | null;
  note_url: string | null;
  cached: boolean;
  citations: Citation[];
}

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 120_000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, signal: controller.signal });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("The server took too long to answer. Please try again.", 0);
    }
    throw new ApiError("Cannot reach the SafeUpgrade server. Is the backend running?", 0);
  } finally {
    clearTimeout(timer);
  }

  if (!res.ok) {
    let message = `Something went wrong (${res.status}).`;
    let code: string | undefined;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) message = String(body.detail[0].msg);
      code = body.code;
    } catch {
      /* keep the generic message */
    }
    throw new ApiError(message, res.status, code);
  }
  try {
    return (await res.json()) as T;
  } catch {
    throw new ApiError("The server sent an unreadable answer.", res.status);
  }
}

export const checkHealth = () => request<{ status: string }>("/health", undefined, 8_000);

export function parseDependencyFile(file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<ParseResult>("/api/parse", { method: "POST", body }, 30_000);
}

export function listLibraries(opts: { ecosystem?: Ecosystem; q?: string; page?: number; pageSize?: number } = {}) {
  const params = new URLSearchParams({ page: String(opts.page ?? 1), page_size: String(opts.pageSize ?? 20) });
  if (opts.ecosystem) params.set("ecosystem", opts.ecosystem);
  if (opts.q?.trim()) params.set("q", opts.q.trim());
  return request<Page<LibrarySummary>>(`/api/libraries?${params}`, undefined, 15_000);
}

export function listReleases(ecosystem: Ecosystem, library: string, page = 1, pageSize = 15) {
  const params = new URLSearchParams({ ecosystem, library, page: String(page), page_size: String(pageSize) });
  return request<Page<ReleaseSummary>>(`/api/releases?${params}`, undefined, 15_000);
}

export function createReport(body: { ecosystem: Ecosystem; library: string; from_version: string; to_version: string }) {
  return request<ReportResponse>("/api/report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export interface TargetSuggestions {
  latest: string | null;
  latest_in_major: string | null;
  next_major: string | null;
}

export function getTargets(ecosystem: Ecosystem, library: string, current: string) {
  const params = new URLSearchParams({ ecosystem, library, current });
  return request<TargetSuggestions>(`/api/targets?${params}`, undefined, 10_000);
}