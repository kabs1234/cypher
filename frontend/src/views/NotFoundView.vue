<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import { RouterLink } from 'vue-router';

const { t } = useI18n();
</script>

<template>
  <section class="not-found">
    <h1 class="not-found-title">{{ t('notFound.title') }}</h1>
    <p>
      {{ t('notFound.body') }}
      <RouterLink to="/">{{ t('notFound.back') }}</RouterLink>.
    </p>
  </section>
</template>

<style scoped>
.not-found {
  display: grid;
  gap: var(--space-4);
}

.not-found-title {
  font-size: clamp(2.25rem, 6vw, 4rem);
  font-weight: 800;
  font-stretch: 118%;
}
</style>
