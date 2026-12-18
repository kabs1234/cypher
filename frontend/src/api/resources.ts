import {
  buildQuery,
  requestEmpty,
  requestJson,
  type QueryParams,
} from './client';
import type {
  Album,
  AlbumFilter,
  AlbumPayload,
  Artist,
  ArtistFilter,
  LineTranslation,
  NeedsReviewPassage,
  Page,
  Passage,
  PassageChange,
  Phrase,
  PhraseChange,
  PhraseFilter,
  Term,
  TermFilter,
  TermPayload,
  Track,
  TrackFilter,
  TrackPartFilter,
} from './types';

const LARGEST_PAGE_SIZE = 100;

export type Reader<TItem, TFilter extends QueryParams> = {
  readonly list: (filter?: TFilter) => Promise<Page<TItem>>;
  readonly listAll: (filter?: TFilter) => Promise<ReadonlyArray<TItem>>;
  readonly get: (id: number) => Promise<TItem>;
};

export type Remover = {
  readonly remove: (id: number) => Promise<void>;
};

export type Updater<TItem, TPayload> = {
  readonly update: (id: number, payload: TPayload) => Promise<TItem>;
};

export type Patcher<TItem, TPayload> = {
  readonly patch: (id: number, change: Partial<TPayload>) => Promise<TItem>;
};

export const artists = createReader<Artist, ArtistFilter>('artists');
export const albums = {
  ...createReader<Album, AlbumFilter>('albums'),
  ...createPatcher<Album, AlbumPayload>('albums'),
  ...createRemover('albums'),
};
export const tracks = createReader<Track, TrackFilter>('tracks');
export const terms = {
  ...createReader<Term, TermFilter>('terms'),
  ...createUpdater<Term, TermPayload>('terms'),
  ...createRemover('terms'),
};
export const lineTranslations = {
  ...createReader<LineTranslation, TrackPartFilter>('line-translations'),
  ...createPatcher<LineTranslation, { readonly text: string }>('line-translations'),
  ...createRemover('line-translations'),
};
export const phrases = {
  ...createReader<Phrase, PhraseFilter>('phrases'),
  ...createPatcher<Phrase, PhraseChange>('phrases'),
  ...createRemover('phrases'),
};
export const passages = {
  ...createReader<Passage, TrackPartFilter>('passages'),
  ...createPatcher<Passage, PassageChange>('passages'),
  ...createRemover('passages'),
};

export function markUnclear(passageId: number, isUnclear: boolean): Promise<void> {
  return requestEmpty(`/passages/${passageId}/unclear/`, {
    method: isUnclear ? 'PUT' : 'DELETE',
  });
}

export async function listNeedsReview(): Promise<ReadonlyArray<NeedsReviewPassage>> {
  const page = await requestJson<Page<NeedsReviewPassage>>(
    `/passages/needs-review/${buildQuery({ page_size: LARGEST_PAGE_SIZE })}`,
  );
  return page.results;
}

function createReader<TItem, TFilter extends QueryParams>(
  name: string,
): Reader<TItem, TFilter> {
  return {
    list: (filter) => requestJson(`/${name}/${buildQuery(filter)}`),
    listAll: async (filter) => {
      const page = await requestJson<Page<TItem>>(
        `/${name}/${buildQuery({ ...filter, page_size: LARGEST_PAGE_SIZE })}`,
      );
      return page.results;
    },
    get: (id) => requestJson(`/${name}/${id}/`),
  };
}

function createUpdater<TItem, TPayload>(name: string): Updater<TItem, TPayload> {
  return {
    update: (id, payload) =>
      requestJson(`/${name}/${id}/`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      }),
  };
}

function createPatcher<TItem, TPayload>(
  name: string,
): Patcher<TItem, TPayload> {
  return {
    patch: (id, change) =>
      requestJson(`/${name}/${id}/`, {
        method: 'PATCH',
        body: JSON.stringify(change),
      }),
  };
}

function createRemover(name: string): Remover {
  return {
    remove: (id) => requestEmpty(`/${name}/${id}/`, { method: 'DELETE' }),
  };
}
