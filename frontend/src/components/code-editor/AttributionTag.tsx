import type { JSX } from 'react';

const ATTRIBUTION_RE = /([a-zA-Z0-9/_.-]+\.[a-zA-Z]+:\d+(?:-\d+)?)/g;

export function extractAttributions(text: string): string[] {
  return [...new Set([...text.matchAll(ATTRIBUTION_RE)].map((m) => m[1]))];
}

export function AttributionTag({ source }: { source: string }): JSX.Element {
  return (
    <span className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded font-mono">
      {source}
    </span>
  );
}
