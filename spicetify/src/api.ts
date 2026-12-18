import type {
  Album,
  Page,
  Reference,
  Term,
  Track,
} from '../../frontend/src/api/types';

const API_BASE = 'http://localhost:8080/api';
const LARGEST_PAGE_SIZE = 100;

export function listAlbums(): Promise<ReadonlyArray<Album>> {
  return getAllResults('/albums/');
}

export function listAlbumTracks(
  albumId: number,
): Promise<ReadonlyArray<Track>> {
  return getAllResults(`/tracks/?album=${albumId}`);
}

export function listTrackReferences(
  trackId: number,
): Promise<ReadonlyArray<Reference>> {
  return getAllResults(`/references/?track=${trackId}`);
}

export function listTerms(): Promise<ReadonlyArray<Term>> {
  return getAllResults('/terms/');
}

async function getAllResults<TItem>(path: string): Promise<ReadonlyArray<TItem>> {
  const separator = path.includes('?') ? '&' : '?';
  const page = await getJson<Page<TItem>>(
    `${path}${separator}page_size=${LARGEST_PAGE_SIZE}`,
  );
  return page.results;
}

async function getJson<TResult>(path: string): Promise<TResult> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`Cypher API answered ${response.status} for ${path}`);
  }
  return response.json();
}
