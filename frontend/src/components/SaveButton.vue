<script setup lang="ts">
import { computed, ref, useId } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink, useRoute } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import {
  addItem,
  createCollection,
  findSavedIn,
  listAllCollections,
  removeItem,
  type Collection,
  type SaveTarget,
  type SavedIn,
} from '@/api/collections';
import { useAuth } from '@/auth/useAuth';

export type SaveLabel = 'track' | 'term' | 'phrase';

const props = defineProps<{ target: SaveTarget; label: SaveLabel }>();

const route = useRoute();
const { t } = useI18n();
const { isAuthenticated } = useAuth();
const isOpen = ref(false);
const isBusy = ref(false);
const error = ref<string>();
const collections = ref<ReadonlyArray<Collection>>([]);
const savedIn = ref<ReadonlyArray<SavedIn>>([]);
const newName = ref('');

const isSaved = computed(() => savedIn.value.length > 0);
const newNameId = useId();
const labelText = computed(() => t(`save.labels.${props.label}`));

async function toggleOpen(): Promise<void> {
  isOpen.value = !isOpen.value;
  if (isOpen.value) {
    await run(loadChoices);
  }
}

async function loadChoices(): Promise<void> {
  const [allCollections, saved] = await Promise.all([
    listAllCollections(),
    findSavedIn(props.target),
  ]);
  collections.value = allCollections;
  savedIn.value = saved;
}

function findSavedItem(collectionId: number): SavedIn | undefined {
  return savedIn.value.find((saved) => saved.collection === collectionId);
}

function toggleCollection(collectionId: number): Promise<void> {
  return run(async () => {
    const saved = findSavedItem(collectionId);
    if (saved === undefined) {
      const item = await addItem(collectionId, props.target);
      savedIn.value = [...savedIn.value, { collection: collectionId, item: item.id }];
    } else {
      await removeItem(collectionId, saved.item);
      savedIn.value = savedIn.value.filter((entry) => entry !== saved);
    }
  });
}

function saveToNewCollection(): Promise<void> {
  const name = newName.value.trim();
  if (!name) {
    return Promise.resolve();
  }
  return run(async () => {
    const collection = await createCollection({ name, description: '' });
    const item = await addItem(collection.id, props.target);
    collections.value = [...collections.value, collection];
    savedIn.value = [...savedIn.value, { collection: collection.id, item: item.id }];
    newName.value = '';
  });
}

async function run(action: () => Promise<void>): Promise<void> {
  isBusy.value = true;
  error.value = undefined;
  try {
    await action();
  } catch (failure: unknown) {
    error.value = getErrorMessage(failure);
  } finally {
    isBusy.value = false;
  }
}
</script>

<template>
  <RouterLink
    v-if="!isAuthenticated"
    :to="{ name: 'login', query: { next: route.fullPath } }"
    class="button button-quiet"
  >
    {{ t('save.logInTo', { label: labelText }) }}
  </RouterLink>
  <div v-else class="save">
    <button
      type="button"
      class="button"
      :class="{ 'button-quiet': !isSaved }"
      :aria-expanded="isOpen"
      @click="toggleOpen"
    >
      {{ t(isSaved ? 'save.saved' : 'save.save', { label: labelText }) }}
    </button>
    <div v-if="isOpen" class="save-panel">
      <p v-if="error" class="save-error" role="alert">{{ error }}</p>
      <fieldset class="save-choices" :disabled="isBusy">
        <legend class="visually-hidden">{{ t('save.collections') }}</legend>
        <label
          v-for="collection in collections"
          :key="collection.id"
          class="save-choice"
        >
          <input
            type="checkbox"
            :checked="findSavedItem(collection.id) !== undefined"
            @change="toggleCollection(collection.id)"
          />
          {{ collection.name }}
        </label>
      </fieldset>
      <form class="save-new" @submit.prevent="saveToNewCollection">
        <label class="visually-hidden" :for="newNameId">
          {{ t('save.newName') }}
        </label>
        <input
          :id="newNameId"
          v-model="newName"
          type="text"
          :placeholder="t('save.newPlaceholder')"
          maxlength="80"
        />
        <button type="submit" class="button button-quiet" :disabled="isBusy">
          {{ t('save.add') }}
        </button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.save {
  position: relative;
  display: inline-block;
}

.save-panel {
  position: absolute;
  z-index: 10;
  top: calc(100% + var(--space-2));
  left: 0;
  display: grid;
  gap: var(--space-3);
  min-width: 16rem;
  padding: var(--space-4);
  border: 2px solid var(--ink);
  border-radius: 10px;
  background: var(--surface);
}

.save-choices {
  display: grid;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  border: 0;
}

.save-choice {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-weight: 600;
}

.save-new {
  display: flex;
  gap: var(--space-2);
}

.save-new input {
  flex: 1;
  min-width: 0;
  padding: var(--space-1) var(--space-2);
  border: 2px solid var(--ink);
  border-radius: 6px;
  background: var(--paper);
}

.save-error {
  color: var(--danger);
  font-weight: 600;
}
</style>
