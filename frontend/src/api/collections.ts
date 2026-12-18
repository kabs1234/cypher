import { buildQuery, requestEmpty, requestJson } from './client';
import type { ListQuery, Page, Term, Track } from './types';

export type SavedPhrase = {
  readonly id: number;
  readonly track: number;
  readonly track_title: string;
  readonly original: string;
  readonly translated: string;
  readonly note: string;
  readonly term_detail: Term | null;
};

export type Collection = {
  readonly id: number;
  readonly name: string;
  readonly description: string;
  readonly is_default: boolean;
  readonly item_count: number;
  readonly created_at: string;
  readonly updated_at: string;
};

export type CollectionInput = {
  readonly name: string;
  readonly description: string;
};

export type CollectionItem = {
  readonly id: number;
  readonly track: number | null;
  readonly term: number | null;
  readonly phrase: number | null;
  readonly added_at: string;
  readonly track_detail: Track | null;
  readonly term_detail: Term | null;
  readonly phrase_detail: SavedPhrase | null;
};

export const ITEM_KINDS = ['track', 'term', 'phrase'] as const;
export type ItemKind = (typeof ITEM_KINDS)[number];

export type SaveTarget =
  | { readonly track: number }
  | { readonly term: number }
  | { readonly phrase: number };

export type SavedIn = {
  readonly collection: number;
  readonly item: number;
};

export type ItemQuery = {
  readonly kind?: ItemKind;
  readonly page?: number;
};

const LARGEST_PAGE_SIZE = 100;

export function listCollections(query: ListQuery = {}): Promise<Page<Collection>> {
  return requestJson(`/collections/${buildQuery(query)}`);
}

export async function listAllCollections(): Promise<ReadonlyArray<Collection>> {
  const page = await listCollections({ page_size: LARGEST_PAGE_SIZE });
  return page.results;
}

export function getCollection(id: number): Promise<Collection> {
  return requestJson(`/collections/${id}/`);
}

export function createCollection(input: CollectionInput): Promise<Collection> {
  return requestJson('/collections/', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function updateCollection(
  id: number,
  change: Partial<CollectionInput>,
): Promise<Collection> {
  return requestJson(`/collections/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(change),
  });
}

export function deleteCollection(id: number): Promise<void> {
  return requestEmpty(`/collections/${id}/`, { method: 'DELETE' });
}

export function listItems(
  collectionId: number,
  query: ItemQuery = {},
): Promise<Page<CollectionItem>> {
  return requestJson(`/collections/${collectionId}/items/${buildQuery(query)}`);
}

export function addItem(
  collectionId: number,
  target: SaveTarget,
): Promise<CollectionItem> {
  return requestJson(`/collections/${collectionId}/items/`, {
    method: 'POST',
    body: JSON.stringify(target),
  });
}

export function removeItem(collectionId: number, itemId: number): Promise<void> {
  return requestEmpty(`/collections/${collectionId}/items/${itemId}/`, {
    method: 'DELETE',
  });
}

export function findSavedIn(target: SaveTarget): Promise<ReadonlyArray<SavedIn>> {
  return requestJson(`/saved/${buildQuery(target)}`);
}
