<script setup lang="ts">
import { computed, watch } from 'vue';
import { RouterLink } from 'vue-router';

import { terms } from '@/api/resources';
import { STATUSES, TERM_TYPES, type Status, type TermType } from '@/api/types';
import LoadState from '@/components/LoadState.vue';
import Pager from '@/components/Pager.vue';
import SearchSortBar from '@/components/SearchSortBar.vue';
import StatusBadge from '@/components/StatusBadge.vue';
import TypeTag from '@/components/TypeTag.vue';
import { useAsync } from '@/composables/useAsync';
import { useQueryState } from '@/composables/useQueryState';
import { TERM_TYPE_LABELS } from '@/format';

const ALL = '';
const PAGE_SIZE = 20;
const SORT_OPTIONS = [
  { value: 'name', label: 'Name A–Z' },
  { value: '-name', label: 'Name Z–A' },
  { value: '-created_at', label: 'Newest first' },
] as const;

const STATUS_FILTER_LABELS: Readonly<Record<Status, string>> = {
  ai_generated: 'AI-generated',
  reviewed: 'Reviewed',
};

const query = useQueryState({
  type: ALL,
  status: ALL,
  search: '',
  ordering: 'name',
  page: '1',
});

const typeFilter = computed<TermType | typeof ALL>({
  get: () => readChoice(query.state.value.type, TERM_TYPES) ?? ALL,
  set: (type) => query.set({ type }),
});

const statusFilter = computed<Status | typeof ALL>({
  get: () => readChoice(query.state.value.status, STATUSES) ?? ALL,
  set: (status) => query.set({ status }),
});

const { data, error, isLoading, reload } = useAsync(() =>
  terms.list({
    type: typeFilter.value || undefined,
    status: statusFilter.value || undefined,
    search: query.state.value.search,
    ordering: query.state.value.ordering,
    page: Number(query.state.value.page),
  }),
);

watch(query.state, reload);

function readChoice<TChoice extends string>(
  value: string,
  choices: ReadonlyArray<TChoice>,
): TChoice | undefined {
  return choices.find((choice) => choice === value);
}
</script>

<template>
  <header class="terms-header">
    <h1 class="terms-title">Terms</h1>
  </header>

  <SearchSortBar
    label="Search terms and explanations"
    :search="query.state.value.search"
    :ordering="query.state.value.ordering"
    :options="SORT_OPTIONS"
    @update:search="query.set({ search: $event })"
    @update:ordering="query.set({ ordering: $event })"
  />

  <div class="filters">
    <fieldset class="filter">
      <legend class="filter-legend">Type</legend>
      <label class="chip">
        <input v-model="typeFilter" type="radio" name="type" :value="ALL" />
        All types
      </label>
      <label
        v-for="type in TERM_TYPES"
        :key="type"
        class="chip"
        :style="{ '--chip-color': `var(--type-${type})` }"
      >
        <input v-model="typeFilter" type="radio" name="type" :value="type" />
        {{ TERM_TYPE_LABELS[type] }}
      </label>
    </fieldset>

    <fieldset class="filter">
      <legend class="filter-legend">Status</legend>
      <label class="chip">
        <input v-model="statusFilter" type="radio" name="status" :value="ALL" />
        Any status
      </label>
      <label v-for="status in STATUSES" :key="status" class="chip">
        <input
          v-model="statusFilter"
          type="radio"
          name="status"
          :value="status"
        />
        {{ STATUS_FILTER_LABELS[status] }}
      </label>
    </fieldset>
  </div>

  <LoadState :is-loading="isLoading && !data" :error="error" @retry="reload">
    <p class="result-count" role="status">
      {{ data?.count ?? 0 }} {{ data?.count === 1 ? 'term' : 'terms' }}
    </p>
    <p v-if="!data?.count" class="empty">
      No terms match. Try another search, type or status.
    </p>
    <ul v-else class="term-list" :class="{ 'is-refreshing': isLoading }">
      <li v-for="term in data?.results" :key="term.id" class="term-row">
        <div class="term-row-head">
          <RouterLink
            :to="{ name: 'term', params: { id: term.id } }"
            class="term-row-name"
          >
            {{ term.name }}
          </RouterLink>
          <TypeTag :type="term.type" />
          <StatusBadge :status="term.status" />
        </div>
        <p class="term-row-explanation">{{ term.explanation }}</p>
      </li>
    </ul>
    <Pager
      :page="Number(query.state.value.page)"
      :count="data?.count ?? 0"
      :page-size="PAGE_SIZE"
      @change="query.set({ page: String($event) })"
    />
  </LoadState>
</template>

<style scoped>
.terms-header {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: var(--space-4);
  padding-bottom: var(--space-5);
}

.terms-title {
  font-size: clamp(3rem, 10vw, 7rem);
  font-weight: 800;
  font-stretch: 125%;
  line-height: 0.85;
  letter-spacing: -0.03em;
}

.filters {
  display: grid;
  gap: var(--space-3);
  padding: var(--space-4) 0;
  border-top: 3px solid var(--ink);
  border-bottom: 1px solid var(--rule);
}

.filter {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  border: 0;
}

.filter-legend {
  float: left;
  width: 4.5rem;
  font-weight: 700;
}





.result-count {
  padding: var(--space-4) 0 var(--space-2);
  color: var(--muted);
}

.term-list {
  margin: 0;
  padding: 0;
  list-style: none;
  columns: 2 26rem;
  column-gap: var(--space-7);
  transition: opacity 0.15s;
}

.term-list.is-refreshing {
  opacity: 0.5;
}

.term-row {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-4) 0;
  border-bottom: 1px solid var(--rule);
  break-inside: avoid;
}

.term-row-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
}

.term-row-name {
  font-size: 1.375rem;
  font-weight: 800;
  text-decoration: none;
}

.term-row-name:hover {
  text-decoration: underline;
}

.term-row-explanation {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  overflow: hidden;
  font-family: var(--font-reading);
  color: var(--muted);
  max-width: var(--measure);
}

.empty {
  color: var(--muted);
}
</style>
