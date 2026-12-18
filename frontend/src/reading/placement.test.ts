import { describe, expect, it } from 'vitest';

import type { LyricLine } from '@/api/lyrics';
import type { LineTranslation, Passage, Phrase } from '@/api/types';

import { buildSheet, findGroupKey, placePassage, placePhrase } from './placement';

const LINES: ReadonlyArray<LyricLine> = [
  { index: 0, seconds: 3, text: 'The renegade, you been afraid I penetrate pop culture' },
  { index: 1, seconds: 8, text: "Bring 'em a lot closer to the block where they pop toasters" },
  { index: 2, seconds: 13, text: 'And they live with they moms, got dropped roadsters' },
  { index: 3, seconds: 18, text: 'From a block where they push rocks' },
  { index: 4, seconds: 23, text: 'Marcy is where I was raised' },
  { index: 5, seconds: 28, text: 'Brooklyn is where I was born' },
  { index: 6, seconds: 33, text: 'The last line of the verse' },
  { index: 7, seconds: 38, text: 'Another line after that' },
];

const STORED = {
  created_at: '2026-12-19T00:00:00Z',
  updated_at: '2026-12-19T00:00:00Z',
};

function makePhrase(overrides: Partial<Phrase>): Phrase {
  return {
    ...STORED,
    id: 1,
    track: 1,
    track_title: 'Renegade',
    line_index: 1,
    seconds: 8,
    original: 'pop toasters',
    translated: '',
    note: 'toaster — сленг: пушка',
    term: null,
    term_detail: null,
    origin: 'translation',
    ...overrides,
  };
}

function makePassage(overrides: Partial<Passage>): Passage {
  return {
    ...STORED,
    id: 10,
    track: 1,
    first_line: 0,
    last_line: 1,
    seconds: 3,
    first_line_text: 'The renegade, you been afraid I',
    wordplay: '«pop culture» → «pop toasters»',
    meaning: 'Смысл.',
    interpretation: '',
    is_unclear: false,
    unclear_count: null,
    ...overrides,
  };
}

describe('placePhrase', () => {
  it('places a phrase on its own line', () => {
    expect(placePhrase(LINES, makePhrase({}))).toEqual({ lineIndex: 1, start: 47 });
  });

  it('finds a phrase two lines away when lyrics shifted', () => {
    const phrase = makePhrase({ line_index: 3, original: 'Brooklyn', seconds: 18 });

    expect(placePhrase(LINES, phrase)).toEqual({ lineIndex: 5, start: 0 });
  });

  it('falls back to seconds when the fragment is nowhere near', () => {
    const phrase = makePhrase({ line_index: 0, original: 'Hova', seconds: 24 });

    expect(placePhrase(LINES, phrase)).toEqual({ lineIndex: 4, start: -1 });
  });

  it('falls back to the line whose fractional time was floored into seconds', () => {
    const fractional = LINES.map((line) => ({ ...line, seconds: (line.seconds ?? 0) + 0.7 }));
    const phrase = makePhrase({ line_index: 0, original: 'Hova', seconds: 23 });

    expect(placePhrase(fractional, phrase)).toEqual({ lineIndex: 4, start: -1 });
  });

  it('falls back to its line index when lyrics have no times', () => {
    const plain = LINES.map((line) => ({ ...line, seconds: null }));
    const phrase = makePhrase({ line_index: 2, original: 'Hova' });

    expect(placePhrase(plain, phrase)).toEqual({ lineIndex: 2, start: -1 });
  });
});

describe('placePassage', () => {
  it('keeps a passage whose opening matches', () => {
    expect(placePassage(LINES, makePassage({}))).toEqual({ first: 0, last: 1 });
  });

  it('places a passage by its opening text after a shift', () => {
    const passage = makePassage({
      first_line: 4,
      last_line: 6,
      first_line_text: 'brooklyn is where',
    });

    expect(placePassage(LINES, passage)).toEqual({ first: 5, last: 7 });
  });

  it('falls back to seconds for a passage without a match', () => {
    const passage = makePassage({
      first_line: 0,
      last_line: 1,
      seconds: 19,
      first_line_text: 'Nothing like this',
    });

    expect(placePassage(LINES, passage)).toEqual({ first: 3, last: 4 });
  });

  it('never runs past the last line', () => {
    const passage = makePassage({ first_line: 6, last_line: 9, first_line_text: 'The last line' });

    expect(placePassage(LINES, passage)).toEqual({ first: 6, last: 7 });
  });
});

describe('buildSheet', () => {
  const translations: ReadonlyArray<LineTranslation> = [
    { id: 1, track: 1, line_index: 1, text: 'Приведу их ближе к району, где палят из пушек' },
  ];

  it('merges overlapping phrases from both origins into one group', () => {
    const phrases = [
      makePhrase({ id: 1, translated: 'палят из пушек' }),
      makePhrase({ id: 2, original: 'toasters', origin: 'breakdown', note: 'пушки' }),
    ];

    const sheet = buildSheet({ lines: LINES, translations, phrases, passages: [] });

    const groups = sheet[1]?.groups ?? [];
    expect(groups).toHaveLength(1);
    expect(groups[0]?.phrases.map((phrase) => phrase.id)).toEqual([1, 2]);
    expect(sheet[1]?.originalSegments.map((segment) => segment.text)).toEqual([
      "Bring 'em a lot closer to the block where they ",
      'pop toasters',
    ]);
  });

  it('highlights the translated fragment', () => {
    const phrases = [makePhrase({ translated: 'палят из пушек' })];

    const sheet = buildSheet({ lines: LINES, translations, phrases, passages: [] });

    const line = sheet[1];
    const groupKey = line?.groups[0]?.key;
    expect(line?.translation).toBe('Приведу их ближе к району, где палят из пушек');
    expect(line?.translationSegments).toEqual([
      { text: 'Приведу их ближе к району, где ' },
      { text: 'палят из пушек', groupKey },
    ]);
  });

  it('marks passage lines and keeps unplaced phrases on their fallback line', () => {
    const phrases = [makePhrase({ line_index: 0, original: 'Hova', seconds: 24 })];

    const sheet = buildSheet({ lines: LINES, translations: [], phrases, passages: [makePassage({})] });

    expect(sheet[0]).toMatchObject({ passageId: 10, isPassageStart: true, isPassageEnd: false });
    expect(sheet[1]).toMatchObject({ passageId: 10, isPassageStart: false, isPassageEnd: true });
    expect(sheet[2]?.passageId).toBeUndefined();
    expect(sheet[4]?.unplaced.map((phrase) => phrase.original)).toEqual(['Hova']);
  });
});

describe('findGroupKey', () => {
  it('finds the merged group a phrase belongs to', () => {
    const inner = makePhrase({ id: 2, original: 'toasters', origin: 'breakdown' });
    const phrases = [makePhrase({ id: 1 }), inner];
    const sheet = buildSheet({ lines: LINES, translations: [], phrases, passages: [] });

    expect(findGroupKey(sheet, inner)).toBe(sheet[1]?.groups[0]?.key);
  });

  it('uses the unplaced key for a phrase that was not found', () => {
    const lost = makePhrase({ id: 7, line_index: 0, original: 'Hova', seconds: 24 });
    const sheet = buildSheet({ lines: LINES, translations: [], phrases: [lost], passages: [] });

    expect(findGroupKey(sheet, lost)).toBe('unplaced:7');
  });
});
