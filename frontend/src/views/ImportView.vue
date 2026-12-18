<script setup lang="ts">
import { ref, watch } from 'vue';
import { RouterLink, useRouter } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import { importTrack, searchLrclib, type LrclibResult } from '@/api/lyrics';
import { useQueryState } from '@/composables/useQueryState';
import { formatDuration } from '@/format';

const router = useRouter();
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
  <h1 class="import-title">Find a song</h1>
  <p class="import-lead">
    Search any song by title and artist. Import it to read its lyrics, then
    generate annotations for every line that needs context.
  </p>

  <form class="import-search" role="search" @submit.prevent="submitSearch">
    <label class="visually-hidden" for="import-query">Song or artist</label>
    <input
      id="import-query"
      v-model="draft"
      type="search"
      placeholder="For example: alright kendrick lamar"
    />
    <button type="submit" class="button">Search</button>
  </form>

  <p v-if="error" class="import-error" role="alert">{{ error }}</p>
  <p v-if="isSearching" class="empty" role="status">Searching…</p>
  <p v-else-if="query.state.value.q && !results.length && !error" class="empty">
    Nothing found. Try the title and the artist together.
  </p>

  <ul v-if="results.length" class="result-list">
    <li v-for="result in results" :key="result.lrclib_id" class="result-row">
      <div class="result-main">
        <p class="result-title">{{ result.track }}</p>
        <p class="result-meta">
          {{ result.artist }}<template v-if="result.album"> · {{ result.album }}</template>
          · {{ formatDuration(result.duration_seconds) }}
          <span v-if="result.has_synced" class="result-synced">synced</span>
        </p>
      </div>
      <RouterLink
        v-if="result.already_imported_track_id !== null"
        :to="{ name: 'track', params: { id: result.already_imported_track_id } }"
        class="button button-quiet"
      >
        Open
      </RouterLink>
      <button
        v-else
        type="button"
        class="button"
        :disabled="importingId !== undefined"
        @click="importResult(result)"
      >
        {{ importingId === result.lrclib_id ? 'Importing…' : 'Import' }}
      </button>
    </li>
  </ul>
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

.result-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 3px solid var(--ink);
}

.result-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-4) 0;
  border-bottom: 1px solid var(--rule);
}

.result-title {
  font-size: 1.25rem;
  font-weight: 800;
}

.result-meta {
  color: var(--muted);
}

.result-synced {
  margin-left: var(--space-2);
  padding: 0 0.5rem;
  border: 2px solid var(--ink);
  border-radius: 999px;
  color: var(--ink);
  font-size: 0.8125rem;
  font-weight: 600;
}

.import-error {
  color: var(--danger);
  font-weight: 600;
}

.empty {
  color: var(--muted);
}
</style>
