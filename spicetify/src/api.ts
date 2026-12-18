import type {
  Album,
  Page,
  Passage,
  Phrase,
  Track,
} from '../../frontend/src/api/types';
import type { LyricLine } from './moments';

export const SITE_BASE = 'http://localhost:8080';
const API_BASE = `${SITE_BASE}/api`;
const LARGEST_PAGE_SIZE = 100;

export function listAlbums(): Promise<ReadonlyArray<Album>> {
  return getAllResults('/albums/');
}

export function listAlbumTracks(
  albumId: number,
): Promise<ReadonlyArray<Track>> {
  return getAllResults(`/tracks/?album=${albumId}`);
}

export function listTrackPhrases(trackId: number): Promise<ReadonlyArray<Phrase>> {
  return getAllResults(`/phrases/?track=${trackId}`);
}

export function listTrackPassages(trackId: number): Promise<ReadonlyArray<Passage>> {
  return getAllResults(`/passages/?track=${trackId}`);
}

export async function listTrackLines(trackId: number): Promise<ReadonlyArray<LyricLine>> {
  try {
    const lyrics = await getJson<{ readonly lines: ReadonlyArray<LyricLine> }>(
      `/tracks/${trackId}/lyrics/`,
    );
    return lyrics.lines;
  } catch (error: unknown) {
    if (error instanceof ApiError) {
      return [];
    }
    throw error;
  }
}

export function buildBreakdownLink(passage: Passage): string {
  return `${SITE_BASE}/tracks/${passage.track}?passage=${passage.id}`;
}

class ApiError extends Error {}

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
    throw new ApiError(`Cypher API answered ${response.status} for ${path}`);
  }
  return response.json();
}
