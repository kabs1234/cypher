<script setup lang="ts">
import { reactive, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink, useRouter } from 'vue-router';

import { getErrorMessage } from '@/api/client';
import { albums } from '@/api/resources';
import { STATUSES, type Status } from '@/api/types';
import FormErrors from '@/components/FormErrors.vue';
import FormField from '@/components/FormField.vue';
import LoadState from '@/components/LoadState.vue';
import { useAsync } from '@/composables/useAsync';
import { useSubmit } from '@/composables/useSubmit';
import { parseYear } from '@/format';

const props = defineProps<{ id: number }>();

const router = useRouter();
const { t } = useI18n();
const form = reactive<{
  title: string;
  releaseYear: string | number;
  overview: string;
  overviewStatus: Status;
}>({ title: '', releaseYear: '', overview: '', overviewStatus: 'ai_generated' });
const { errors, formError, isSaving, submit } = useSubmit();
const deleteError = ref<string>();

const existing = useAsync(async () => {
  const album = await albums.get(props.id);
  Object.assign(form, {
    title: album.title,
    releaseYear: album.release_year === null ? '' : String(album.release_year),
    overview: album.overview,
    overviewStatus: album.overview_status,
  });
  return album;
});

function save(): Promise<void> {
  return submit(async () => {
    await albums.patch(props.id, {
      title: form.title,
      release_year: parseYear(form.releaseYear),
      overview: form.overview,
      overview_status: form.overviewStatus,
    });
    await router.push({ name: 'album', params: { id: props.id } });
  });
}

async function removeAlbum(): Promise<void> {
  const album = existing.data.value;
  if (!album) {
    return;
  }
  if (!window.confirm(t('album.deleteConfirm', { title: album.title }))) {
    return;
  }
  deleteError.value = undefined;
  try {
    await albums.remove(props.id);
    await router.push({ name: 'artist', params: { id: album.artist } });
  } catch (failure: unknown) {
    deleteError.value = getErrorMessage(failure);
  }
}
</script>

<template>
  <p class="breadcrumb">
    <RouterLink :to="{ name: 'album', params: { id } }">
      {{ existing.data.value?.title ?? t('album.fallbackTitle') }}
    </RouterLink>
  </p>
  <LoadState
    :is-loading="existing.isLoading.value"
    :error="existing.error.value"
    @retry="existing.reload"
  >
    <form class="album-form" novalidate @submit.prevent="save">
      <h1 class="album-form-title">{{ t('album.editTitle') }}</h1>

      <FormErrors :errors="errors" :form-error="formError" />

      <div class="album-form-row">
        <FormField id="album-title" :label="t('album.title')" :errors="errors.title">
          <input id="album-title" v-model="form.title" type="text" />
        </FormField>
        <FormField
          id="album-year"
          :label="t('album.releaseYear')"
          :errors="errors.release_year"
        >
          <input
            id="album-year"
            v-model="form.releaseYear"
            type="number"
            min="1900"
            max="2100"
          />
        </FormField>
      </div>

      <FormField
        id="album-overview"
        :label="t('album.briefing')"
        :hint="t('album.briefingHint')"
        :errors="errors.overview"
      >
        <textarea id="album-overview" v-model="form.overview" rows="10"></textarea>
      </FormField>

      <FormField
        id="album-status"
        :label="t('album.briefingStatus')"
        :errors="errors.overview_status"
      >
        <select id="album-status" v-model="form.overviewStatus">
          <option v-for="status in STATUSES" :key="status" :value="status">
            {{ t(`status.${status}`) }}
          </option>
        </select>
      </FormField>

      <div class="album-form-actions">
        <button type="submit" class="button" :disabled="isSaving">
          {{ t('common.saveChanges') }}
        </button>
        <RouterLink
          :to="{ name: 'album', params: { id } }"
          class="button button-quiet"
        >
          {{ t('common.cancel') }}
        </RouterLink>
        <button type="button" class="button button-danger" @click="removeAlbum">
          {{ t('album.deleteButton') }}
        </button>
      </div>
      <p v-if="deleteError" class="delete-error" role="alert">{{ deleteError }}</p>
    </form>
  </LoadState>
</template>

<style scoped>
.breadcrumb {
  padding-bottom: var(--space-4);
  font-size: 1.125rem;
  color: var(--muted);
}

.album-form {
  display: grid;
  gap: var(--space-5);
  max-width: 44rem;
}

.album-form-title {
  font-size: clamp(2.25rem, 6vw, 4rem);
  font-weight: 800;
  font-stretch: 118%;
  letter-spacing: -0.02em;
}

.album-form-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 9rem;
  gap: var(--space-4);
}

.album-form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.album-form-actions .button-danger {
  margin-left: auto;
}

.delete-error {
  color: var(--danger);
  font-weight: 600;
}
</style>
