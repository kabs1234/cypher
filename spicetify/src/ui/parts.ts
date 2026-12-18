import type { Passage, Phrase, Status, TermType } from '../../../frontend/src/api/types';
import { buildBreakdownLink } from '../api';
import { createElement } from './dom';

const TERM_TYPE_LABELS: Readonly<Record<TermType, string>> = {
  slang: 'Slang',
  person: 'Person',
  place: 'Place',
  event: 'Event',
  brand: 'Brand',
  religion: 'Religion',
  other: 'Other',
};

export function createTypeTag(type: TermType): HTMLSpanElement {
  return createElement('span', {
    className: 'cypher-type',
    text: TERM_TYPE_LABELS[type],
    style: { '--cypher-type-color': `var(--cypher-type-${type})` },
  });
}

export function createStatusBadge(status: Status): HTMLSpanElement {
  if (status === 'reviewed') {
    return createElement('span', {
      className: 'cypher-status cypher-status-verified',
      text: 'Reviewed',
    });
  }
  return createElement('span', {
    className: 'cypher-status cypher-status-draft',
    children: [
      createElement('span', {
        className: 'cypher-hatch',
        attributes: { 'aria-hidden': 'true' },
      }),
      'AI-generated',
    ],
  });
}

export function formatExplainedCount(count: number): string {
  return count === 1 ? '1 explained moment' : `${count} explained moments`;
}

export function buildPhrasePair(phrases: ReadonlyArray<Phrase>): HTMLElement | undefined {
  const translated = phrases.find((phrase) => phrase.translated);
  const phrase = translated ?? phrases[0];
  if (!phrase) {
    return undefined;
  }
  return createElement('p', {
    className: 'cypher-phrase-pair',
    children: [
      createElement('span', { className: 'cypher-phrase-original', text: phrase.original }),
      phrase.translated &&
        createElement('span', { className: 'cypher-phrase-arrow', text: '→', attributes: { 'aria-hidden': 'true' } }),
      phrase.translated &&
        createElement('span', {
          className: 'cypher-phrase-translated',
          text: phrase.translated,
          attributes: { lang: 'ru' },
        }),
    ],
  });
}

export function buildPhraseNotes(phrases: ReadonlyArray<Phrase>): ReadonlyArray<HTMLElement> {
  return phrases
    .filter((phrase) => phrase.note)
    .map((phrase) =>
      createElement('p', { className: 'cypher-phrase-note', text: phrase.note, attributes: { lang: 'ru' } }),
    );
}

export function buildTermLine(phrases: ReadonlyArray<Phrase>): HTMLElement | undefined {
  const terms = phrases.flatMap((phrase) => (phrase.term_detail ? [phrase.term_detail] : []));
  if (!terms.length) {
    return undefined;
  }
  return createElement('ul', {
    className: 'cypher-card-terms',
    children: terms.map((term) =>
      createElement('li', {
        children: [createElement('span', { className: 'cypher-card-term', text: term.name }), createTypeTag(term.type)],
      }),
    ),
  });
}

export function buildWordplay(passage: Passage): HTMLElement {
  return createElement('div', {
    className: 'cypher-wordplay',
    children: [
      createElement('p', { className: 'cypher-wordplay-label', text: 'Игра слов', attributes: { lang: 'ru' } }),
      createElement('p', { className: 'cypher-wordplay-text', text: passage.wordplay, attributes: { lang: 'ru' } }),
      createElement('a', {
        className: 'cypher-wordplay-link',
        text: 'Open full breakdown',
        attributes: { href: buildBreakdownLink(passage), target: '_blank', rel: 'noopener noreferrer' },
      }),
    ],
  });
}
