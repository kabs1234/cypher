import { computed, type ComputedRef } from 'vue';
import { useRoute, useRouter, type LocationQuery } from 'vue-router';

const PAGE_KEY = 'page';

export type QueryState<TState extends Record<string, string>> = {
  readonly state: ComputedRef<TState>;
  readonly set: (change: Partial<TState>) => void;
};

export function useQueryState<TState extends Record<string, string>>(
  defaults: TState,
): QueryState<TState> {
  const route = useRoute();
  const router = useRouter();

  const state = computed(() => readState(route.query, defaults));

  function set(change: Partial<TState>): void {
    const isPageOnly = Object.keys(change).every((key) => key === PAGE_KEY);
    const resetPage = isPageOnly ? {} : { [PAGE_KEY]: undefined };
    const next = { ...state.value, ...resetPage, ...change };
    void router.replace({ query: dropDefaults(next, defaults) });
  }

  return { state, set };
}

function readState<TState extends Record<string, string>>(
  query: LocationQuery,
  defaults: TState,
): TState {
  const entries = Object.entries(defaults).map(([key, fallback]) => {
    const value = query[key];
    return [key, typeof value === 'string' ? value : fallback];
  });
  return { ...defaults, ...Object.fromEntries(entries) };
}

function dropDefaults(
  values: Readonly<Record<string, string | undefined>>,
  defaults: Readonly<Record<string, string>>,
): Record<string, string> {
  return Object.fromEntries(
    Object.entries(values).flatMap(([key, value]) =>
      value === undefined || value === '' || value === defaults[key]
        ? []
        : [[key, value]],
    ),
  );
}
