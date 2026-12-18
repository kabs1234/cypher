<script setup lang="ts">
import { ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink, useRouter } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import { importTrack, searchLrclib, type LrclibResult } from '@/api/lyrics';
import { useQueryState } from '@/composables/useQueryState';
import { formatDuration } from '@/format';

const router = useRouter();
const { t } = useI18n();
const query = useQueryState({ q: '' });
const draft = ref(query.state.value.q);
const results = ref<ReadonlyArray<LrclibResult>>([]);
const isSearching = ref(false);
const importingId = ref<number>();
const error = ref<string>();

watch(() => query.state.value.q, runSearch, { immediate: true });

function submitSearch(): void {
  query.set({ q: draft.value.trim() });
}

async function runSearch(searchText: string): Promise<void> {
  draft.value = searchText;
  results.value = [];
  error.value = undefined;
  if (!searchText) {
    return;
  }
  isSearching.value = true;
  try {
    results.value = await searchLrclib(searchText);
  } catch (failure: unknown) {
    error.value = getErrorMessage(failure);
  } finally {
    isSearching.value = false;
  }
}

async function importResult(result: LrclibResult): Promise<void> {
  importingId.value = result.lrclib_id;
  error.value = undefined;
  try {
    const track = await importTrack(result.lrclib_id);
    await router.push({ name: 'track', params: { id: track.id } });
  } catch (failure: unknown) {
    error.value = getErrorMessage(failure);
  } finally {
    importingId.value = undefined;
  }
}
</script>

<template>
  <h1 class="import-title">{{ t('import.title') }}</h1>
  <p class="import-lead">{{ t('import.lead') }}</p>

  <form class="import-search" role="search" @submit.prevent="submitSearch">
    <label class="visually-hidden" for="import-query">{{ t('import.query') }}</label>
    <input
      id="import-query"
      v-model="draft"
      type="search"
      :placeholder="t('import.placeholder')"
    />
    <button type="submit" class="button">{{ t('import.search') }}</button>
  </form>

  <p v-if="error" class="import-error" role="alert">{{ error }}</p>
  <p v-if="isSearching" class="empty" role="status">{{ t('import.searching') }}</p>
  <p v-else-if="query.state.value.q && !results.length && !error" class="empty">
    {{ t('import.nothing') }}
  </p>

  <table v-if="results.length" class="results">
    <thead>
      <tr>
        <th scope="col">{{ t('import.song') }}</th>
        <th scope="col">{{ t('import.artist') }}</th>
        <th scope="col">{{ t('import.album') }}</th>
        <th scope="col" class="results-number">{{ t('import.length') }}</th>
        <th scope="col"><span class="visually-hidden">{{ t('import.action') }}</span></th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="result in results" :key="result.lrclib_id">
        <th scope="row" class="results-song">
          {{ result.track }}
          <span v-if="!result.has_synced" class="results-note">{{ t('import.noTiming') }}</span>
        </th>
        <td>{{ result.artist }}</td>
        <td :class="{ 'results-missing': !result.album }">
          {{ result.album || t('import.single') }}
        </td>
        <td class="results-number">{{ formatDuration(result.duration_seconds) }}</td>
        <td class="results-action">
          <RouterLink
            v-if="result.already_imported_track_id !== null"
            :to="{ name: 'track', params: { id: result.already_imported_track_id } }"
            class="button button-quiet"
          >
            {{ t('import.open') }}
          </RouterLink>
          <button
            v-else
            type="button"
            class="button"
            :disabled="importingId !== undefined"
            @click="importResult(result)"
          >
            {{ importingId === result.lrclib_id ? t('import.importing') : t('import.importButton') }}
          </button>
        </td>
      </tr>
    </tbody>
  </table>
</template>

<style scoped>
.import-title {
  font-size: clamp(2.5rem, 7vw, 5rem);
  font-weight: 800;
  font-stretch: 118%;
  letter-spacing: -0.02em;
}

.import-lead {
  max-width: 44rem;
  padding: var(--space-3) 0 var(--space-5);
  color: var(--muted);
  font-size: 1.125rem;
}

.import-search {
  display: flex;
  gap: var(--space-3);
  max-width: 44rem;
  padding-bottom: var(--space-5);
}

.import-search input {
  flex: 1;
  min-width: 0;
  padding: var(--space-2) var(--space-3);
  border: 2px solid var(--ink);
  border-radius: 6px;
  background: var(--surface);
}

.results {
  width: 100%;
  border-collapse: collapse;
  border-top: 3px solid var(--ink);
}

.results th,
.results td {
  padding: var(--space-3) var(--space-3) var(--space-3) 0;
  border-bottom: 1px solid var(--rule);
  text-align: left;
  vertical-align: middle;
}

.results thead th {
  padding-top: var(--space-2);
  padding-bottom: var(--space-2);
  color: var(--muted);
  font-size: 0.875rem;
  font-weight: 600;
}

.results-song {
  font-size: 1.125rem;
  font-weight: 800;
}

.results-note {
  display: block;
  color: var(--muted);
  font-size: 0.8125rem;
  font-weight: 500;
}

.results-missing {
  color: var(--muted);
}

.results-number {
  white-space: nowrap;
}

.results .results-number {
  text-align: right;
}

.results-action {
  width: 1%;
  padding-right: 0;
  text-align: right;
}

.results-action .button {
  justify-content: center;
  min-width: 6.5rem;
}

@media (max-width: 40rem) {
  .results thead {
    display: none;
  }

  .results tr {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 0 var(--space-3);
    padding: var(--space-3) 0;
    border-bottom: 1px solid var(--rule);
  }

  .results th,
  .results td {
    padding: 0;
    border: 0;
  }

  .results-song,
  .results tr > td:nth-child(2),
  .results tr > td:nth-child(3) {
    grid-column: 1;
  }

  .results-action {
    grid-column: 2;
    grid-row: 1 / span 3;
    width: auto;
  }

  .results .results-number {
    display: none;
  }
}

.import-error {
  color: var(--danger);
  font-weight: 600;
}

.empty {
  color: var(--muted);
}
</style>
