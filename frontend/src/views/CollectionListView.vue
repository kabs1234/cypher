<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import {
  createCollection,
  deleteCollection,
  listCollections,
  type Collection,
} from '@/api/collections';
import FormErrors from '@/components/FormErrors.vue';
import FormField from '@/components/FormField.vue';
import LoadState from '@/components/LoadState.vue';
import Pager from '@/components/Pager.vue';
import SearchSortBar from '@/components/SearchSortBar.vue';
import { useAsync } from '@/composables/useAsync';
import { useQueryState } from '@/composables/useQueryState';
import { useSubmit } from '@/composables/useSubmit';

const PAGE_SIZE = 20;
const { t } = useI18n();
const sortOptions = computed(() => [
  { value: 'name', label: t('collections.sortName') },
  { value: '-created_at', label: t('collections.sortNewest') },
  { value: 'created_at', label: t('collections.sortOldest') },
]);

const query = useQueryState({ search: '', ordering: 'name', page: '1' });
const newCollection = reactive({ name: '', description: '' });
const createForm = useSubmit();
const deleteError = ref<string>();

const { data, error, isLoading, reload } = useAsync(() =>
  listCollections({
    search: query.state.value.search,
    ordering: query.state.value.ordering,
    page: Number(query.state.value.page),
  }),
);

watch(query.state, reload);

function addCollection(): Promise<void> {
  return createForm.submit(async () => {
    await createCollection(newCollection);
    Object.assign(newCollection, { name: '', description: '' });
    await reload();
  });
}

async function removeCollection(collection: Collection): Promise<void> {
  if (!window.confirm(t('collections.deleteConfirm', { name: collection.name }))) {
    return;
  }
  deleteError.value = undefined;
  try {
    await deleteCollection(collection.id);
    await reload();
  } catch (failure: unknown) {
    deleteError.value = getErrorMessage(failure);
  }
}
</script>

<template>
  <h1 class="collections-title">{{ t('collections.title') }}</h1>

  <form class="new-collection" novalidate @submit.prevent="addCollection">
    <FormErrors
      :errors="createForm.errors.value"
      :form-error="createForm.formError.value"
    />
    <FormField
      id="collection-name"
      :label="t('collections.newCollection')"
      :errors="createForm.errors.value.name"
    >
      <input
        id="collection-name"
        v-model="newCollection.name"
        type="text"
        maxlength="80"
        :placeholder="t('collections.newPlaceholder')"
      />
    </FormField>
    <FormField
      id="collection-description"
      :label="t('collections.descriptionOptional')"
      :errors="createForm.errors.value.description"
    >
      <input
        id="collection-description"
        v-model="newCollection.description"
        type="text"
      />
    </FormField>
    <button type="submit" class="button" :disabled="createForm.isSaving.value">
      {{ t('collections.create') }}
    </button>
  </form>

  <SearchSortBar
    :label="t('collections.search')"
    :search="query.state.value.search"
    :ordering="query.state.value.ordering"
    :options="sortOptions"
    @update:search="query.set({ search: $event })"
    @update:ordering="query.set({ ordering: $event })"
  />

  <p v-if="deleteError" class="delete-error" role="alert">{{ deleteError }}</p>

  <LoadState :is-loading="isLoading && !data" :error="error" @retry="reload">
    <p v-if="!data?.count" class="empty">{{ t('collections.empty') }}</p>
    <ul v-else class="collection-list">
      <li
        v-for="collection in data?.results"
        :key="collection.id"
        class="collection-row"
      >
        <RouterLink
          :to="{ name: 'collection', params: { id: collection.id } }"
          class="collection-name"
        >
          {{ collection.name }}
        </RouterLink>
        <p class="collection-meta">
          {{ t('collections.items', collection.item_count) }}
        </p>
        <p v-if="collection.description" class="collection-description">
          {{ collection.description }}
        </p>
        <button
          v-if="!collection.is_default"
          type="button"
          class="button button-danger"
          @click="removeCollection(collection)"
        >
          {{ t('common.delete') }}
        </button>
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
.collections-title {
  padding-bottom: var(--space-5);
  font-size: clamp(2.5rem, 7vw, 5rem);
  font-weight: 800;
  font-stretch: 118%;
  letter-spacing: -0.02em;
}

.new-collection {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--space-4);
  padding-bottom: var(--space-6);
}

.new-collection > :deep(.field) {
  flex: 1 1 14rem;
}

.new-collection > .form-errors {
  flex-basis: 100%;
}

.collection-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 3px solid var(--ink);
}

.collection-row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--space-1) var(--space-4);
  align-items: center;
  padding: var(--space-4) 0;
  border-bottom: 1px solid var(--rule);
}

.collection-name {
  font-size: 1.5rem;
  font-weight: 800;
}

.collection-meta {
  grid-column: 1;
  color: var(--muted);
}

.collection-description {
  grid-column: 1;
  font-family: var(--font-reading);
}

.collection-row .button {
  grid-column: 2;
  grid-row: 1 / span 3;
}

.delete-error {
  color: var(--danger);
  font-weight: 600;
}

.empty {
  color: var(--muted);
}
</style>
