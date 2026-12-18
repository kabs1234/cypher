const API_BASE = '/api';
const HTTP_BAD_REQUEST = 400;
const HTTP_UNAUTHORIZED = 401;

export type FieldErrors = Readonly<Record<string, ReadonlyArray<string>>>;
export type QueryParams = Readonly<Record<string, string | number | undefined>>;

export type TokenStore = {
  readonly get: () => string | null;
  readonly clear: () => void;
};

let tokenStore: TokenStore = { get: () => null, clear: () => undefined };

export function setTokenStore(store: TokenStore): void {
  tokenStore = store;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {
    super(describeFailure(status, body));
  }
}

export async function requestJson<TResult>(
  path: string,
  init: RequestInit = {},
): Promise<TResult> {
  const response = await send(path, init);
  return response.json();
}

export async function requestEmpty(
  path: string,
  init: RequestInit = {},
): Promise<void> {
  await send(path, init);
}

export function buildQuery(params: QueryParams = {}): string {
  const entries = Object.entries(params).flatMap(([key, value]) =>
    value === undefined || value === '' ? [] : [[key, String(value)]],
  );
  const query = new URLSearchParams(entries).toString();
  return query ? `?${query}` : '';
}

export function getFieldErrors(error: unknown): FieldErrors {
  if (!(error instanceof ApiError) || error.status !== HTTP_BAD_REQUEST) {
    return {};
  }
  const errors = readProperty(error.body, 'errors');
  return isFieldErrors(errors) ? errors : {};
}

export function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong.';
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const token = tokenStore.get();
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: buildHeaders(init.headers, token),
  });
  if (response.status === HTTP_UNAUTHORIZED && token !== null) {
    tokenStore.clear();
    return send(path, init);
  }
  if (!response.ok) {
    throw new ApiError(response.status, await readBody(response));
  }
  return response;
}

function buildHeaders(
  headers: HeadersInit | undefined,
  token: string | null,
): Headers {
  const merged = new Headers(headers);
  merged.set('Content-Type', 'application/json');
  if (token !== null) {
    merged.set('Authorization', `Token ${token}`);
  }
  return merged;
}

async function readBody(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return undefined;
  }
}

function readProperty(body: unknown, key: string): unknown {
  if (typeof body !== 'object' || body === null) {
    return undefined;
  }
  const entry = Object.entries(body).find(([name]) => name === key);
  return entry?.[1];
}

function isFieldErrors(value: unknown): value is FieldErrors {
  return (
    typeof value === 'object' &&
    value !== null &&
    Object.values(value).every((messages) => Array.isArray(messages))
  );
}

function describeFailure(status: number, body: unknown): string {
  const detail = readProperty(body, 'detail');
  return typeof detail === 'string' ? detail : `The server answered ${status}.`;
}
