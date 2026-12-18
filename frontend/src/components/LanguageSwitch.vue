<script setup lang="ts">
import { useI18n } from 'vue-i18n';

import { LOCALES, setLocale } from '@/i18n';

const { t, locale } = useI18n();
</script>

<template>
  <div class="language-switch" role="group" :aria-label="t('nav.language')">
    <button
      v-for="option in LOCALES"
      :key="option"
      type="button"
      class="language-option"
      :lang="option"
      :aria-pressed="locale === option"
      @click="setLocale(option)"
    >
      {{ option.toUpperCase() }}
    </button>
  </div>
</template>

<style scoped>
.language-switch {
  display: inline-flex;
  border: 2px solid var(--ink);
}

.language-option {
  padding: 0 var(--space-2);
  border: 0;
  background: transparent;
  color: var(--ink);
  font-family: var(--font-display);
  font-weight: 700;
  font-stretch: 112%;
  font-size: 0.8125rem;
  line-height: 1.6;
  cursor: pointer;
}

.language-option + .language-option {
  border-left: 2px solid var(--ink);
}

.language-option[aria-pressed='true'] {
  background: var(--ink);
  color: var(--paper);
}

.language-option:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
}
</style>
