import type { LyricLine } from '@/api/lyrics';
import type { Reference } from '@/api/types';

export type LinePart =
  | { readonly kind: 'text'; readonly text: string }
  | { readonly kind: 'quote'; readonly text: string; readonly reference: Reference };

export type PlacedLine = {
  readonly line: LyricLine;
  readonly parts: ReadonlyArray<LinePart>;
  readonly unquoted: ReadonlyArray<Reference>;
};

export function placeReferences(
  lines: ReadonlyArray<LyricLine>,
  references: ReadonlyArray<Reference>,
): ReadonlyArray<PlacedLine> {
  const byLine = groupByLine(lines, references);
  return lines.map((line) => splitLine(line, byLine.get(line.index) ?? []));
}

function groupByLine(
  lines: ReadonlyArray<LyricLine>,
  references: ReadonlyArray<Reference>,
): ReadonlyMap<number, ReadonlyArray<Reference>> {
  const groups = new Map<number, ReadonlyArray<Reference>>();
  references.forEach((reference) => {
    const index = findLineIndex(lines, reference);
    groups.set(index, [...(groups.get(index) ?? []), reference]);
  });
  return groups;
}

function findLineIndex(
  lines: ReadonlyArray<LyricLine>,
  reference: Reference,
): number {
  if (reference.line_index !== null && reference.line_index < lines.length) {
    return reference.line_index;
  }
  const earlier = lines.filter(
    (line) => line.seconds !== null && line.seconds <= reference.timestamp_seconds,
  );
  return earlier.at(-1)?.index ?? lines[0]?.index ?? 0;
}

function splitLine(
  line: LyricLine,
  references: ReadonlyArray<Reference>,
): PlacedLine {
  const matches = references
    .map((reference) => ({ reference, start: findQuoteStart(line.text, reference.quote) }))
    .filter((match) => match.start >= 0)
    .sort((first, second) => first.start - second.start);
  const placed = dropOverlaps(matches);
  const placedIds = new Set(placed.map((match) => match.reference.id));
  return {
    line,
    parts: buildParts(line.text, placed),
    unquoted: references.filter((reference) => !placedIds.has(reference.id)),
  };
}

type QuoteMatch = { readonly reference: Reference; readonly start: number };

function findQuoteStart(text: string, quote: string): number {
  return quote ? text.toLowerCase().indexOf(quote.toLowerCase()) : -1;
}

function dropOverlaps(matches: ReadonlyArray<QuoteMatch>): ReadonlyArray<QuoteMatch> {
  return matches.reduce<ReadonlyArray<QuoteMatch>>((kept, match) => {
    const previous = kept.at(-1);
    const isOverlapping =
      previous !== undefined &&
      match.start < previous.start + previous.reference.quote.length;
    return isOverlapping ? kept : [...kept, match];
  }, []);
}

function buildParts(
  text: string,
  matches: ReadonlyArray<QuoteMatch>,
): ReadonlyArray<LinePart> {
  const parts: LinePart[] = [];
  let cursor = 0;
  matches.forEach(({ reference, start }) => {
    const end = start + reference.quote.length;
    if (start > cursor) {
      parts.push({ kind: 'text', text: text.slice(cursor, start) });
    }
    parts.push({ kind: 'quote', text: text.slice(start, end), reference });
    cursor = end;
  });
  if (cursor < text.length) {
    parts.push({ kind: 'text', text: text.slice(cursor) });
  }
  return parts;
}
