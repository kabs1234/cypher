import type { Phrase, Term, Track } from '../../../frontend/src/api/types';
import { SITE_BASE } from '../api';
import { countMomentItems, formatTimestamp, type Moment } from '../moments';
import { createElement } from './dom';
import {
  buildPhraseNotes,
  buildPhrasePair,
  buildWordplay,
  createStatusBadge,
  createTypeTag,
  formatExplainedCount,
} from './parts';

export type PanelOptions = {
  readonly track: Track;
  readonly moments: ReadonlyArray<Moment>;
  readonly focusSeconds?: number;
  readonly onSeek: (seconds: number) => void;
};

export function openMomentPanel(options: PanelOptions): void {
  const content = createElement('div', {
    className: 'cypher-panel',
    children: [
      buildIntro(options),
      ...options.moments.map((moment) => buildMoment(moment, options)),
    ],
  });
  Spicetify.PopupModal.display({
    title: `Cypher: ${options.track.title}`,
    content,
    isLarge: true,
  });
  scrollToMoment(content, options.focusSeconds);
}

function buildIntro(options: PanelOptions): HTMLElement {
  return createElement('div', {
    className: 'cypher-panel-intro',
    children: [
      createElement('p', {
        children: [
          createElement('span', {
            className: 'cypher-hatch',
            attributes: { 'aria-hidden': 'true' },
          }),
          `${formatExplainedCount(countMomentItems(options.moments))}. Written by AI and can be wrong. Select a time to play from there.`,
        ],
      }),
      createElement('a', {
        text: 'Read the whole track with its translation on the Cypher website',
        attributes: {
          href: `${SITE_BASE}/tracks/${options.track.id}`,
          target: '_blank',
          rel: 'noopener noreferrer',
        },
      }),
    ],
  });
}

function buildMoment(moment: Moment, options: PanelOptions): HTMLElement {
  return createElement('section', {
    className: 'cypher-moment',
    attributes: { 'data-seconds': String(moment.seconds) },
    children: [
      createElement('button', {
        className: 'cypher-moment-time',
        text: formatTimestamp(moment.seconds),
        attributes: {
          type: 'button',
          'aria-label': `Play from ${formatTimestamp(moment.seconds)}`,
        },
        onClick: () => options.onSeek(moment.seconds),
      }),
      createElement('div', {
        className: 'cypher-moment-body',
        children: [
          ...moment.phraseGroups.map(buildPhraseGroup),
          ...moment.passages.map(buildWordplay),
        ],
      }),
    ],
  });
}

function buildPhraseGroup(phrases: ReadonlyArray<Phrase>): HTMLElement {
  const terms = phrases.flatMap((phrase) => (phrase.term_detail ? [phrase.term_detail] : []));
  return createElement('article', {
    className: 'cypher-reference',
    children: [
      buildPhrasePair(phrases),
      ...buildPhraseNotes(phrases),
      ...terms.map(buildTermDetail),
    ],
  });
}

function buildTermDetail(term: Term): HTMLElement {
  const sources = term.sources
    .split('\n')
    .map((source) => source.trim())
    .filter(Boolean);
  return createElement('div', {
    className: 'cypher-term',
    children: [
      createElement('header', {
        className: 'cypher-reference-head',
        children: [
          createElement('h3', { text: term.name }),
          createTypeTag(term.type),
          createStatusBadge(term.status),
        ],
      }),
      createElement('p', {
        text: term.explanation_ru || term.explanation,
        attributes: { lang: term.explanation_ru ? 'ru' : 'en' },
      }),
      term.explanation_ru &&
        term.explanation &&
        createElement('details', {
          children: [
            createElement('summary', { text: 'Read in English' }),
            createElement('p', { text: term.explanation }),
          ],
        }),
      term.notes &&
        createElement('p', {
          className: 'cypher-term-notes',
          text: `Editor's note: ${term.notes}`,
        }),
      createElement('ul', {
        className: 'cypher-term-sources',
        children: sources.map((source) =>
          createElement('li', {
            children: [
              createElement('a', {
                text: formatSourceLabel(source),
                attributes: {
                  href: source,
                  target: '_blank',
                  rel: 'noopener noreferrer',
                },
              }),
            ],
          }),
        ),
      }),
    ],
  });
}

function formatSourceLabel(source: string): string {
  try {
    const url = new URL(source);
    return decodeURIComponent(
      `${url.hostname.replace(/^www\./, '')}${url.pathname}`,
    );
  } catch {
    return source;
  }
}

function scrollToMoment(content: HTMLElement, seconds?: number): void {
  if (seconds === undefined) {
    return;
  }
  requestAnimationFrame(() =>
    content
      .querySelector(`[data-seconds="${seconds}"]`)
      ?.scrollIntoView({ block: 'start' }),
  );
}
