import { describe, expect, it } from 'vitest';

import type { LyricLine } from '@/api/lyrics';

import { findFocusLine } from './focus';

const LINES: ReadonlyArray<LyricLine> = [
  { index: 0, seconds: 52.42, text: 'I know how you work, I know just who you are' },
  { index: 1, seconds: 59.25, text: 'Problem is, all that sucker shit inside your DNA' },
  { index: 2, seconds: 62.74, text: 'Daddy prolly snitched, heritage inside your DNA' },
  { index: 3, seconds: 66.18, text: "Backbone don't exist, born outside a jellyfish, I gauge" },
  { index: 4, seconds: 69.63, text: "See, my pedigree most definitely don't tolerate the front" },
  { index: 5, seconds: 73.02, text: "Shit I've been through prolly offend you, this is Paula's oldest son" },
];

const BLOCK = { first_line: 1, last_line: 5, wordplay: '', meaning: '' };

describe('findFocusLine', () => {
  it('moves to the line the wordplay quotes', () => {
    const passage = {
      ...BLOCK,
      wordplay: 'Фраза «Backbone don’t exist, born outside a jellyfish» обыгрывает медуз.',
    };
    expect(findFocusLine(LINES, passage)).toEqual(LINES[3]);
  });

  it('matches a short fragment quoted in straight quotes', () => {
    const passage = { ...BLOCK, wordplay: 'Игра на слове "pedigree most definitely".' };
    expect(findFocusLine(LINES, passage)).toEqual(LINES[4]);
  });

  it('uses the first quote that matches a line', () => {
    const passage = { ...BLOCK, wordplay: '«nothing like this» и «heritage» и «jellyfish»' };
    expect(findFocusLine(LINES, passage)).toEqual(LINES[2]);
  });

  it('falls back to the meaning when the wordplay quotes nothing', () => {
    const passage = { ...BLOCK, wordplay: 'Без цитат.', meaning: 'Строка «Paula’s oldest son» — о матери.' };
    expect(findFocusLine(LINES, passage)).toEqual(LINES[5]);
  });

  it('ignores lines outside the block', () => {
    const passage = { ...BLOCK, wordplay: '«I know just who you are»' };
    expect(findFocusLine(LINES, passage)).toEqual(LINES[1]);
  });

  it('stays on the first line when nothing is quoted', () => {
    expect(findFocusLine(LINES, { ...BLOCK, wordplay: 'Просто объяснение.' })).toEqual(LINES[1]);
  });

  it('ignores one-letter quotes', () => {
    expect(findFocusLine(LINES, { ...BLOCK, wordplay: '«I»' })).toEqual(LINES[1]);
  });

  it('returns nothing when the block has no lines', () => {
    expect(findFocusLine([], BLOCK)).toBeUndefined();
  });
});
