"use client";
import { useState } from "react";

const MAX_BYTES = 512 * 1024; // must match the backend limit

export function validateFile(file: File): string | null {
  const name = file.name.toLowerCase();
  const supported = name === "package.json" || (name.endsWith(".txt") && name.includes("requirements"));
  if (!supported) return "Please choose a file named package.json or requirements.txt.";
  if (file.size === 0) return "That file is empty.";
  if (file.size > MAX_BYTES) return "That file is larger than 512 KB.";
  return null;
}

const SAMPLE = JSON.stringify(
  {
    name: "demo-app",
    version: "1.0.0",
    dependencies: { react: "^17.0.2", next: "^13.4.0" },
    devDependencies: { vite: "~4.5.0", eslint: "^8.57.0" },
  },
  null,
  2,
);

export default function UploadBox({ onFile, busy }: { onFile: (file: File) => void; busy: boolean }) {
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handle(file: File) {
    const problem = validateFile(file);
    setError(problem);
    if (!problem) onFile(file);
  }

  return (
    <div>
      <label
        htmlFor="dependency-file"
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (busy) return;
          if (e.dataTransfer.files.length > 1) return setError("Please drop one file at a time.");
          const file = e.dataTransfer.files[0];
          if (file) handle(file);
        }}
        className={`flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-ink px-6 py-12 text-center transition focus-within:outline focus-within:outline-3 focus-within:outline-mustard ${
          dragging ? "-rotate-1 bg-mustard-soft" : "bg-paper hover:bg-mustard-soft/60"
        } ${busy ? "pointer-events-none opacity-60" : ""}`}
      >
        <svg viewBox="0 0 24 24" width="40" height="40" fill="none" stroke="#1e1a16" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
          <path d="M14 3v5h5M12 17v-6M9.5 13.5 12 11l2.5 2.5" />
        </svg>
        <span className="font-display text-xl font-bold">{busy ? "Reading your file…" : "Drop your dependency file here"}</span>
        <span className="text-sm text-muted">
          or click to browse. <span className="font-mono">package.json</span> or <span className="font-mono">requirements.txt</span>, up to 512 KB.
        </span>
        <input
          id="dependency-file"
          type="file"
          accept=".json,.txt"
          className="sr-only"
          disabled={busy}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = ""; // lets the same file be picked again
            if (file) handle(file);
          }}
        />
      </label>

      {error && (
        <p role="alert" className="mt-3 text-sm font-semibold text-tomato">
          {error}
        </p>
      )}

      <button
        type="button"
        disabled={busy}
        onClick={() => handle(new File([SAMPLE], "package.json", { type: "application/json" }))}
        className="mt-4 text-sm font-semibold underline decoration-mustard decoration-2 underline-offset-4 hover:bg-mustard/40 disabled:opacity-50"
      >
        No file handy? Try a sample package.json
      </button>
    </div>
  );
}