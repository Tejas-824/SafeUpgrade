const STABLE = /^v?(\d+)\.(\d+)\.(\d+)$/;

export const depKey = (item: { ecosystem: string; name: string }) => `${item.ecosystem}:${item.name}`;

export function parseStable(version: string): [number, number, number] | null {
  const m = STABLE.exec(version.trim());
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
}

export function compareVersions(a: string, b: string): number {
  const x = parseStable(a);
  const y = parseStable(b);
  if (!x || !y) return 0;
  for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] - y[i];
  return 0;
}

/** Returns a human-readable problem with the chosen target version, or null when it is fine. */
export function targetIssue(current: string | null, target: string): string | null {
  if (!current) return "Current version is unknown.";
  const t = target.trim();
  if (!parseStable(t)) return "Use a version like 19.0.0.";
  const diff = compareVersions(t, current);
  if (diff === 0) return "Already on this version.";
  if (diff < 0) return `Must be newer than ${current}.`;
  return null;
}