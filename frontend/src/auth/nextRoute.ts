import type { LocationQuery } from 'vue-router';

const HOME_PATH = '/';

export function readNextPath(query: LocationQuery): string {
  const next = query.next;
  return typeof next === 'string' && isLocalPath(next) ? next : HOME_PATH;
}

function isLocalPath(path: string): boolean {
  return path.startsWith('/') && !path.startsWith('//');
}
