<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';

export type SortOption = { readonly value: string; readonly label: string };

const SEARCH_DELAY_MS = 300;

const props = defineProps<{
  search: string;
  ordering: string;
  options: ReadonlyArray<SortOption>;
  label: string;
}>();
const emit = defineEmits<{
  'update:search': [search: string];
  'update:ordering': [ordering: string];
}>();

const { t } = useI18n();
const draft = ref(props.search);
let pendingSearch: ReturnType<typeof setTimeout> | undefined;

watch(
  () => props.search,
  (search) => {
    draft.value = search;
  },
);

function queueSearch(): void {
  clearTimeout(pendingSearch);
  pendingSearch = setTimeout(
    () => emit('update:search', draft.value.trim()),
    SEARCH_DELAY_MS,
  );
}

function selectOrdering(evt: Event): void {
  if (evt.target instanceof HTMLSelectElement) {
    emit('update:ordering', evt.target.value);
  }
}

onBeforeUnmount(() => clearTimeout(pendingSearch));
</script>

<template>
  <div class="search-sort">
    <label class="search-field">
      <span class="visually-hidden">{{ label }}</span>
      <input
        v-model="draft"
        type="search"
        :placeholder="label"
        @input="queueSearch"
      />
    </label>
    <label class="sort-field">
      {{ t('common.sortBy') }}
      <select :value="ordering" @change="selectOrdering">
        <option v-for="option in options" :key="option.value" :value="option.value">
          {{ option.label }}
        </option>
      </select>
    </label>
  </div>
</template>

<style scoped>
.search-sort {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-4);
  padding-bottom: var(--space-5);
}

.search-field {
  flex: 1 1 18rem;
}

.search-field input,
.sort-field select {
  width: 100%;
  padding: var(--space-2) var(--space-3);
  border: 2px solid var(--ink);
  border-radius: 6px;
  background: var(--surface);
}

.sort-field {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-weight: 600;
}

.sort-field select {
  width: auto;
}
</style>
