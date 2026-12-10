"use client";
import { useEffect } from "react";
import Stamp from "@/components/Stamp";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="mx-auto max-w-xl px-5 py-24 text-center">
      <Stamp verdict="breaks" />
      <h1 className="mt-6 font-display text-4xl font-bold">Something crashed</h1>
      <p className="mt-3 text-muted">That one is on us. Try again, and if it keeps happening, reload the page.</p>
      <button
        type="button"
        onClick={reset}
        className="mt-6 rounded-lg border-2 border-ink bg-mustard px-5 py-2.5 font-bold shadow-lab-sm"
      >
        Try again
      </button>
    </main>
  );
}