import Link from "next/link";
import Stamp from "@/components/Stamp";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-xl px-5 py-24 text-center">
      <Stamp verdict="nodata" />
      <h1 className="mt-6 font-display text-4xl font-bold">Crash site not found</h1>
      <p className="mt-3 text-muted">That page doesn&apos;t exist (or it moved).</p>
      <Link href="/" className="mt-6 inline-block rounded-lg border-2 border-ink bg-mustard px-5 py-2.5 font-bold shadow-lab-sm">
        Back to the lab
      </Link>
    </main>
  );
}