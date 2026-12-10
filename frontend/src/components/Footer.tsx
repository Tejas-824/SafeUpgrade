export default function Footer() {
  return (
    <footer className="border-t-2 border-ink bg-paper">
      <div className="mx-auto max-w-5xl px-5 py-6 text-sm text-muted">
        <p className="font-display text-base font-bold text-ink">SafeUpgrade</p>
        <p className="mt-1 max-w-xl">
          Built from real release notes. Reports are written by an AI from those notes, so always check the linked
          sources before you ship.
        </p>
      </div>
    </footer>
  );
}