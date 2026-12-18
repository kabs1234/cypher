import type { LyricLine } from '@/api/lyrics';
import type { LineTranslation, Passage, Phrase } from '@/api/types';

import { groupOverlapping, type Span } from './grouping';

export const SEARCH_RADIUS = 3;
const UNPLACED = -1;

export type PhrasePlacement = { readonly lineIndex: number; readonly start: number };
export type PassagePlacement = { readonly first: number; readonly last: number };

export type PhraseGroup = {
  readonly key: string;
  readonly span: Span;
  readonly phrases: ReadonlyArray<Phrase>;
};

export type Segment = { readonly text: string; readonly groupKey?: string };

export type SheetLine = {
  readonly line: LyricLine;
  readonly translation?: string;
  readonly originalSegments: ReadonlyArray<Segment>;
  readonly translationSegments: ReadonlyArray<Segment>;
  readonly groups: ReadonlyArray<PhraseGroup>;
  readonly unplaced: ReadonlyArray<Phrase>;
  readonly passageId?: number;
  readonly isPassageStart: boolean;
  readonly isPassageEnd: boolean;
};

export type SheetInput = {
  readonly lines: ReadonlyArray<LyricLine>;
  readonly translations: ReadonlyArray<LineTranslation>;
  readonly phrases: ReadonlyArray<Phrase>;
  readonly passages: ReadonlyArray<Passage>;
};

type PlacedPhrase = { readonly phrase: Phrase; readonly placement: PhrasePlacement };

export function buildSheet(input: SheetInput): ReadonlyArray<SheetLine> {
  const placedPhrases = input.phrases.map((phrase) => ({
    phrase,
    placement: placePhrase(input.lines, phrase),
  }));
  const passageByLine = mapPassagesToLines(input.lines, input.passages);
  const translationByLine = new Map(
    input.translations.map((translation) => [translation.line_index, translation.text]),
  );
  return input.lines.map((line) =>
    buildSheetLine({
      line,
      translation: translationByLine.get(line.index),
      placedPhrases: placedPhrases.filter((placed) => placed.placement.lineIndex === line.index),
      passage: passageByLine.get(line.index),
    }),
  );
}

export function buildUnplacedKey(phrase: Phrase): string {
  return `unplaced:${phrase.id}`;
}

export function findGroupKey(sheet: ReadonlyArray<SheetLine>, phrase: Phrase): string {
  const group = sheet
    .flatMap((row) => row.groups)
    .find((candidate) => candidate.phrases.some((member) => member.id === phrase.id));
  return group?.key ?? buildUnplacedKey(phrase);
}

export function placePhrase(lines: ReadonlyArray<LyricLine>, phrase: Phrase): PhrasePlacement {
  for (const lineIndex of nearbyLineIndexes(lines, phrase.line_index)) {
    const start = findFragment(lines[lineIndex]?.text ?? '', phrase.original);
    if (start !== UNPLACED) {
      return { lineIndex, start };
    }
  }
  return { lineIndex: findFallbackLine(lines, phrase), start: UNPLACED };
}

export function placePassage(lines: ReadonlyArray<LyricLine>, passage: Passage): PassagePlacement {
  const length = passage.last_line - passage.first_line;
  const opening = normalize(passage.first_line_text);
  const matched = nearbyLineIndexes(lines, passage.first_line).find((lineIndex) =>
    normalize(lines[lineIndex]?.text ?? '').startsWith(opening),
  );
  const first =
    matched ??
    findFallbackLine(lines, { line_index: passage.first_line, seconds: passage.seconds });
  return { first, last: Math.min(first + length, lines.length - 1) };
}

function nearbyLineIndexes(lines: ReadonlyArray<LyricLine>, center: number): ReadonlyArray<number> {
  const offsets = [0];
  for (let distance = 1; distance <= SEARCH_RADIUS; distance += 1) {
    offsets.push(-distance, distance);
  }
  return offsets
    .map((offset) => center + offset)
    .filter((lineIndex) => lineIndex >= 0 && lineIndex < lines.length);
}

function findFallbackLine(
  lines: ReadonlyArray<LyricLine>,
  anchor: { readonly line_index: number; readonly seconds: number },
): number {
  const hasTimes = lines.some((line) => line.seconds !== null);
  if (!hasTimes) {
    return Math.min(Math.max(anchor.line_index, 0), Math.max(lines.length - 1, 0));
  }
  const earlier = lines.filter(
    (line) => line.seconds !== null && Math.floor(line.seconds) <= anchor.seconds,
  );
  return earlier.at(-1)?.index ?? lines[0]?.index ?? 0;
}

function findFragment(text: string, fragment: string): number {
  return fragment ? text.toLowerCase().indexOf(fragment.toLowerCase()) : UNPLACED;
}

function normalize(text: string): string {
  return text.trim().toLowerCase();
}

function mapPassagesToLines(
  lines: ReadonlyArray<LyricLine>,
  passages: ReadonlyArray<Passage>,
): ReadonlyMap<number, { readonly passage: Passage; readonly placement: PassagePlacement }> {
  const byLine = new Map<number, { passage: Passage; placement: PassagePlacement }>();
  passages.forEach((passage) => {
    const placement = placePassage(lines, passage);
    for (let lineIndex = placement.first; lineIndex <= placement.last; lineIndex += 1) {
      if (!byLine.has(lineIndex)) {
        byLine.set(lineIndex, { passage, placement });
      }
    }
  });
  return byLine;
}

type LineParts = {
  readonly line: LyricLine;
  readonly translation: string | undefined;
  readonly placedPhrases: ReadonlyArray<PlacedPhrase>;
  readonly passage: { readonly passage: Passage; readonly placement: PassagePlacement } | undefined;
};

function buildSheetLine(parts: LineParts): SheetLine {
  const placed = parts.placedPhrases.filter((entry) => entry.placement.start !== UNPLACED);
  const groups = groupOverlapping(placed, (entry) => spanAt(entry.placement.start, entry.phrase.original)).map(
    (group) => ({
      key: `${parts.line.index}:${group.span.start}`,
      span: group.span,
      phrases: sortByOrigin(group.items.map((entry) => entry.phrase)),
    }),
  );
  return {
    line: parts.line,
    translation: parts.translation,
    originalSegments: splitIntoSegments(
      parts.line.text,
      groups.map((group) => ({ span: group.span, groupKey: group.key })),
    ),
    translationSegments: parts.translation
      ? splitIntoSegments(parts.translation, findTranslatedSpans(parts.translation, groups))
      : [],
    groups,
    unplaced: parts.placedPhrases
      .filter((entry) => entry.placement.start === UNPLACED)
      .map((entry) => entry.phrase),
    passageId: parts.passage?.passage.id,
    isPassageStart: parts.passage?.placement.first === parts.line.index,
    isPassageEnd: parts.passage?.placement.last === parts.line.index,
  };
}

function spanAt(start: number, fragment: string): Span {
  return { start, end: start + fragment.length };
}

function sortByOrigin(phrases: ReadonlyArray<Phrase>): ReadonlyArray<Phrase> {
  return [...phrases].sort(
    (first, second) => Number(first.origin === 'breakdown') - Number(second.origin === 'breakdown'),
  );
}

type MarkedSpan = { readonly span: Span; readonly groupKey: string };

function findTranslatedSpans(
  translation: string,
  groups: ReadonlyArray<PhraseGroup>,
): ReadonlyArray<MarkedSpan> {
  const candidates = groups.flatMap((group) =>
    group.phrases
      .filter((phrase) => phrase.translated)
      .slice(0, 1)
      .map((phrase) => ({ phrase, groupKey: group.key })),
  );
  return candidates.reduce<ReadonlyArray<MarkedSpan>>((kept, candidate) => {
    const start = findFragment(translation, candidate.phrase.translated);
    const span = spanAt(start, candidate.phrase.translated);
    const overlaps = kept.some((other) => span.start < other.span.end && other.span.start < span.end);
    return start === UNPLACED || overlaps ? kept : [...kept, { span, groupKey: candidate.groupKey }];
  }, []);
}

function splitIntoSegments(text: string, marks: ReadonlyArray<MarkedSpan>): ReadonlyArray<Segment> {
  const ordered = [...marks].sort((first, second) => first.span.start - second.span.start);
  const segments: Array<Segment> = [];
  let cursor = 0;
  ordered.forEach((mark) => {
    if (mark.span.start > cursor) {
      segments.push({ text: text.slice(cursor, mark.span.start) });
    }
    segments.push({ text: text.slice(mark.span.start, mark.span.end), groupKey: mark.groupKey });
    cursor = mark.span.end;
  });
  if (cursor < text.length) {
    segments.push({ text: text.slice(cursor) });
  }
  return segments;
}
