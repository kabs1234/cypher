import type { Passage, Phrase } from '../../frontend/src/api/types';
import { findFocusLine } from '../../frontend/src/reading/focus';
import { groupOverlapping } from '../../frontend/src/reading/grouping';

export type LyricLine = {
  readonly index: number;
  readonly seconds: number | null;
  readonly text: string;
};

export type Moment = {
  readonly seconds: number;
  readonly phraseGroups: ReadonlyArray<ReadonlyArray<Phrase>>;
  readonly passages: ReadonlyArray<Passage>;
};

export type MomentSources = {
  readonly phrases: ReadonlyArray<Phrase>;
  readonly passages: ReadonlyArray<Passage>;
  readonly lines: ReadonlyArray<LyricLine>;
};

const SECONDS_BEFORE_MOMENT = 2;
const SECONDS_AFTER_MOMENT = 12;
const SECONDS_PER_MINUTE = 60;
const NOT_FOUND = -1;

export function buildMoments(sources: MomentSources): ReadonlyArray<Moment> {
  const wordplayPassages = sources.passages
    .filter((passage) => passage.wordplay.trim())
    .map((passage) => ({ ...passage, seconds: readFocusSeconds(passage, sources.lines) }));
  const secondsList = [
    ...new Set([
      ...sources.phrases.map((phrase) => phrase.seconds),
      ...wordplayPassages.map((passage) => passage.seconds),
    ]),
  ].sort((first, second) => first - second);
  return secondsList.map((seconds) => ({
    seconds,
    phraseGroups: groupPhrasesByOverlap(
      sources.phrases.filter((phrase) => phrase.seconds === seconds),
      sources.lines,
    ),
    passages: wordplayPassages.filter((passage) => passage.seconds === seconds),
  }));
}

function readFocusSeconds(passage: Passage, lines: ReadonlyArray<LyricLine>): number {
  return findFocusLine(lines, passage)?.seconds ?? passage.seconds;
}

function groupPhrasesByOverlap(
  phrases: ReadonlyArray<Phrase>,
  lines: ReadonlyArray<LyricLine>,
): ReadonlyArray<ReadonlyArray<Phrase>> {
  const lineIndexes = [...new Set(phrases.map((phrase) => phrase.line_index))];
  return lineIndexes.flatMap((lineIndex) => {
    const text = (lines.find((line) => line.index === lineIndex)?.text ?? '').toLowerCase();
    const onLine = phrases.filter((phrase) => phrase.line_index === lineIndex);
    const found = onLine.filter((phrase) => text.indexOf(phrase.original.toLowerCase()) !== NOT_FOUND);
    const lost = onLine.filter((phrase) => !found.includes(phrase));
    const groups = groupOverlapping(found, (phrase) => {
      const start = text.indexOf(phrase.original.toLowerCase());
      return { start, end: start + phrase.original.length };
    }).map((group) => sortByOrigin(group.items));
    return [...groups, ...lost.map((phrase) => [phrase])];
  });
}

function sortByOrigin(phrases: ReadonlyArray<Phrase>): ReadonlyArray<Phrase> {
  return [...phrases].sort(
    (first, second) => Number(first.origin === 'breakdown') - Number(second.origin === 'breakdown'),
  );
}

export function countMomentItems(moments: ReadonlyArray<Moment>): number {
  return moments.reduce(
    (total, moment) => total + moment.phraseGroups.length + moment.passages.length,
    0,
  );
}

export function findActiveMoment(
  moments: ReadonlyArray<Moment>,
  progressSeconds: number,
): Moment | undefined {
  return moments.findLast(
    (moment) =>
      progressSeconds >= moment.seconds - SECONDS_BEFORE_MOMENT &&
      progressSeconds < moment.seconds + SECONDS_AFTER_MOMENT,
  );
}

export function formatTimestamp(totalSeconds: number): string {
  const wholeSeconds = Math.floor(totalSeconds);
  const minutes = Math.floor(wholeSeconds / SECONDS_PER_MINUTE);
  const seconds = wholeSeconds % SECONDS_PER_MINUTE;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}
