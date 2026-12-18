<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import {
  getCollection,
  ITEM_KINDS,
  listItems,
  removeItem,
  updateCollection,
  type CollectionItem,
  type ItemKind,
} from '@/api/collections';
import FormErrors from '@/components/FormErrors.vue';
import FormField from '@/components/FormField.vue';
import LoadState from '@/components/LoadState.vue';
import Pager from '@/components/Pager.vue';
import TypeTag from '@/components/TypeTag.vue';
import { useAsync } from '@/composables/useAsync';
import { useQueryState } from '@/composables/useQueryState';
import { useSubmit } from '@/composables/useSubmit';
import { formatDuration } from '@/format';

const PAGE_SIZE = 20;
const ALL_KINDS = '';

const props = defineProps<{ id: number }>();
const { t } = useI18n();

const query = useQueryState({ kind: ALL_KINDS, page: '1' });
const details = reactive({ name: '', description: '' });
const detailsForm = useSubmit();
const isEditing = ref(false);
const removeError = ref<string>();

const collection = useAsync(async () => {
  const found = await getCollection(props.id);
  Object.assign(details, { name: found.name, description: found.description });
  return found;
});

const items = useAsync(() =>
  listItems(props.id, {
    kind: readKind(query.state.value.kind),
    page: Number(query.state.value.page),
  }),
);

watch(query.state, items.reload);

function readKind(value: string): ItemKind | undefined {
  return ITEM_KINDS.find((kind) => kind === value);
}

function saveDetails(): Promise<void> {
  return detailsForm.submit(async () => {
    await updateCollection(props.id, details);
    isEditing.value = false;
    await collection.reload();
  });
}

async function removeFromCollection(item: CollectionItem): Promise<void> {
  removeError.value = undefined;
  try {
    await removeItem(props.id, item.id);
    await items.reload();
  } catch (failure: unknown) {
    removeError.value = getErrorMessage(failure);
  }
}
</script>

<template>
  <p class="breadcrumb">
    <RouterLink :to="{ name: 'collections' }">{{ t('collections.breadcrumb') }}</RouterLink>
  </p>
  <LoadState
    :is-loading="collection.isLoading.value"
    :error="collection.error.value"
    @retry="collection.reload"
  >
    <template v-if="collection.data.value">
      <header v-if="!isEditing" class="collection-header">
        <h1 class="collection-title">{{ collection.data.value.name }}</h1>
        <p v-if="collection.data.value.description" class="collection-description">
          {{ collection.data.value.description }}
        </p>
        <button type="button" class="button button-quiet" @click="isEditing = true">
          {{ t('collections.rename') }}
        </button>
      </header>
      <form v-else class="auth-form" novalidate @submit.prevent="saveDetails">
        <FormErrors
          :errors="detailsForm.errors.value"
          :form-error="detailsForm.formError.value"
        />
        <FormField id="detail-name" :label="t('collections.name')" :errors="detailsForm.errors.value.name">
          <input id="detail-name" v-model="details.name" type="text" maxlength="80" />
        </FormField>
        <FormField
          id="detail-description"
          :label="t('collections.description')"
          :errors="detailsForm.errors.value.description"
        >
          <input id="detail-description" v-model="details.description" type="text" />
        </FormField>
        <div class="auth-actions">
          <button type="submit" class="button" :disabled="detailsForm.isSaving.value">
            {{ t('common.save') }}
          </button>
          <button type="button" class="button button-quiet" @click="isEditing = false">
            {{ t('common.cancel') }}
          </button>
        </div>
      </form>

      <fieldset class="kind-tabs">
        <legend class="visually-hidden">{{ t('collections.show') }}</legend>
        <label class="chip">
          <input
            type="radio"
            name="kind"
            :checked="query.state.value.kind === ALL_KINDS"
            @change="query.set({ kind: ALL_KINDS })"
          />
          {{ t('collections.everything') }}
        </label>
        <label v-for="kind in ITEM_KINDS" :key="kind" class="chip">
          <input
            type="radio"
            name="kind"
            :checked="query.state.value.kind === kind"
            @change="query.set({ kind })"
          />
          {{ t(`collections.kinds.${kind}`) }}
        </label>
      </fieldset>

      <p v-if="removeError" class="remove-error" role="alert">{{ removeError }}</p>

      <LoadState
        :is-loading="items.isLoading.value && !items.data.value"
        :error="items.error.value"
        @retry="items.reload"
      >
        <p v-if="!items.data.value?.count" class="empty">
          {{ t('collections.emptyItems') }}
        </p>
        <ul v-else class="item-list">
          <li v-for="item in items.data.value?.results" :key="item.id" class="item-row">
            <template v-if="item.track_detail">
              <RouterLink
                :to="{ name: 'track', params: { id: item.track_detail.id } }"
                class="item-name"
              >
                {{ item.track_detail.title }}
              </RouterLink>
              <p class="item-meta">
                {{
                  t('collections.trackBy', {
                    artist: item.track_detail.artist_name,
                    duration: formatDuration(item.track_detail.duration_seconds),
                  })
                }}
              </p>
            </template>
            <template v-else-if="item.term_detail">
              <RouterLink
                :to="{ name: 'term', params: { id: item.term_detail.id } }"
                class="item-name"
              >
                {{ item.term_detail.name }}
              </RouterLink>
              <p class="item-meta">
                <TypeTag :type="item.term_detail.type" />
              </p>
            </template>
            <template v-else-if="item.phrase_detail">
              <p class="item-phrase">
                <span class="item-original" lang="en">{{ item.phrase_detail.original }}</span>
                <template v-if="item.phrase_detail.translated">
                  <span class="item-arrow" aria-hidden="true">→</span>
                  <span class="item-translated" lang="ru">{{ item.phrase_detail.translated }}</span>
                </template>
              </p>
              <p v-if="item.phrase_detail.note" class="item-note" lang="ru">{{ item.phrase_detail.note }}</p>
              <p class="item-meta">
                <RouterLink :to="{ name: 'track', params: { id: item.phrase_detail.track } }">
                  {{ t('collections.phraseFrom', { track: item.phrase_detail.track_title }) }}
                </RouterLink>
              </p>
            </template>
            <button
              type="button"
              class="button button-quiet"
              @click="removeFromCollection(item)"
            >
              {{ t('common.remove') }}
            </button>
          </li>
        </ul>
        <Pager
          :page="Number(query.state.value.page)"
          :count="items.data.value?.count ?? 0"
          :page-size="PAGE_SIZE"
          @change="query.set({ page: String($event) })"
        />
      </LoadState>
    </template>
  </LoadState>
</template>

<style scoped>
.breadcrumb {
  padding-bottom: var(--space-4);
  font-size: 1.125rem;
  color: var(--muted);
}

.collection-header {
  display: grid;
  justify-items: start;
  gap: var(--space-3);
  padding-bottom: var(--space-5);
}

.collection-title {
  font-size: clamp(2.5rem, 7vw, 5rem);
  font-weight: 800;
  font-stretch: 118%;
  letter-spacing: -0.02em;
}

.collection-description {
  font-family: var(--font-reading);
  font-size: 1.125rem;
}

.kind-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin: var(--space-5) 0;
  padding: 0;
  border: 0;
}

.item-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 3px solid var(--ink);
}

.item-row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--space-1) var(--space-4);
  align-items: center;
  padding: var(--space-4) 0;
  border-bottom: 1px solid var(--rule);
}

.item-name {
  font-size: 1.25rem;
  font-weight: 800;
}

.item-meta {
  grid-column: 1;
  color: var(--muted);
}

.item-phrase {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
}

.item-original {
  font-family: var(--font-reading);
  font-style: italic;
  font-size: 1.25rem;
}

.item-arrow {
  color: var(--muted);
}

.item-translated {
  font-weight: 800;
  font-size: 1.125rem;
}

.item-note {
  grid-column: 1;
  max-width: var(--measure);
  font-family: var(--font-reading);
}

.item-row .button {
  grid-column: 2;
  grid-row: 1 / span 3;
}

.remove-error {
  color: var(--danger);
  font-weight: 600;
}

.empty {
  color: var(--muted);
}
</style>
