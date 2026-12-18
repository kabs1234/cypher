import { formatTimestamp, type Moment } from '../moments';
import { createElement } from './dom';
import { buildPhrasePair, buildPhraseNotes, buildTermLine, buildWordplay } from './parts';

export type LiveCardHandlers = {
  readonly onOpen: (seconds: number) => void;
  readonly onDismiss: (seconds: number) => void;
};

export type LiveCard = {
  readonly show: (moment: Moment) => void;
  readonly hide: () => void;
};

export function createLiveCard(handlers: LiveCardHandlers): LiveCard {
  const root = createElement('aside', {
    className: 'cypher-card',
    attributes: { 'aria-live': 'polite', 'aria-label': 'Cypher' },
  });
  document.body.append(root);

  return {
    show: (moment) => {
      root.replaceChildren(...buildCardContent(moment, handlers));
      root.classList.toggle('is-draft', hasDraftTerm(moment));
      root.classList.add('is-visible');
    },
    hide: () => root.classList.remove('is-visible'),
  };
}

function buildCardContent(moment: Moment, handlers: LiveCardHandlers): ReadonlyArray<HTMLElement> {
  return [
    createElement('header', {
      className: 'cypher-card-head',
      children: [
        createElement('span', { className: 'cypher-wordmark', text: 'Cypher' }),
        createElement('span', {
          className: 'cypher-card-time',
          text: `at ${formatTimestamp(moment.seconds)}`,
        }),
        createElement('button', {
          className: 'cypher-card-close',
          text: '×',
          attributes: { type: 'button', 'aria-label': 'Hide for this moment' },
          onClick: () => handlers.onDismiss(moment.seconds),
        }),
      ],
    }),
    ...moment.phraseGroups.map((group) =>
      createElement('div', {
        className: 'cypher-card-phrase',
        children: [buildPhrasePair(group), ...buildPhraseNotes(group), buildTermLine(group)],
      }),
    ),
    ...moment.passages.map(buildWordplay),
    createElement('button', {
      className: 'cypher-card-open',
      text: 'Show every note on this track',
      attributes: { type: 'button' },
      onClick: () => handlers.onOpen(moment.seconds),
    }),
  ];
}

function hasDraftTerm(moment: Moment): boolean {
  return moment.phraseGroups.some((group) =>
    group.some((phrase) => phrase.term_detail?.status === 'ai_generated'),
  );
}
