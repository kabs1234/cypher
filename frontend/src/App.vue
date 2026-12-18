<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import { RouterLink, RouterView, useRouter } from 'vue-router';

import { useAuth } from '@/auth/useAuth';
import LanguageSwitch from '@/components/LanguageSwitch.vue';

const router = useRouter();
const { t } = useI18n();
const { user, isAuthenticated, isStaff, signOut } = useAuth();

async function logOut(): Promise<void> {
  await signOut();
  await router.push({ name: 'albums' });
}
</script>

<template>
  <a class="skip-link" href="#main">{{ t('nav.skip') }}</a>
  <header class="masthead">
    <RouterLink to="/" class="wordmark">Cypher</RouterLink>
    <nav class="masthead-nav" :aria-label="t('nav.main')">
      <RouterLink to="/" class="masthead-link" exact-active-class="is-current"
        >{{ t('nav.albums') }}</RouterLink
      >
      <RouterLink to="/terms" class="masthead-link" active-class="is-current"
        >{{ t('nav.terms') }}</RouterLink
      >
      <template v-if="isStaff">
        <RouterLink
          :to="{ name: 'import' }"
          class="masthead-link"
          active-class="is-current"
          >{{ t('nav.findSong') }}</RouterLink
        >
        <RouterLink
          :to="{ name: 'review' }"
          class="masthead-link"
          active-class="is-current"
          >{{ t('review.nav') }}</RouterLink
        >
      </template>
      <template v-if="isAuthenticated">
        <RouterLink
          :to="{ name: 'collections' }"
          class="masthead-link"
          active-class="is-current"
          >{{ t('nav.collections') }}</RouterLink
        >
        <RouterLink
          :to="{ name: 'account' }"
          class="masthead-link"
          active-class="is-current"
          >{{ user?.username }}</RouterLink
        >
        <button type="button" class="masthead-link masthead-button" @click="logOut">
          {{ t('nav.logOut') }}
        </button>
      </template>
      <template v-else>
        <RouterLink
          :to="{ name: 'login' }"
          class="masthead-link"
          active-class="is-current"
          >{{ t('nav.logIn') }}</RouterLink
        >
        <RouterLink
          :to="{ name: 'signup' }"
          class="masthead-link"
          active-class="is-current"
          >{{ t('nav.signUp') }}</RouterLink
        >
      </template>
      <LanguageSwitch />
    </nav>
  </header>
  <main id="main" class="page">
    <RouterView :key="$route.path" />
  </main>
  <footer class="colophon">
    <p>{{ t('nav.colophon') }}</p>
  </footer>
</template>

<style scoped>
.masthead {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-4) var(--page-inset);
  border-bottom: 3px solid var(--ink);
}

.wordmark {
  font-family: var(--font-display);
  font-size: 1.75rem;
  font-weight: 800;
  font-stretch: 125%;
  letter-spacing: -0.02em;
  color: var(--ink);
  text-decoration: none;
}

.masthead-nav {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-4);
}

.masthead-button {
  padding: 0 0 2px;
  border: 0;
  border-bottom: 3px solid transparent;
  background: none;
  cursor: pointer;
}

.masthead-link {
  font-family: var(--font-display);
  font-weight: 600;
  color: var(--ink);
  text-decoration: none;
  padding-bottom: 2px;
  border-bottom: 3px solid transparent;
}

.masthead-link:hover,
.masthead-link.is-current {
  border-bottom-color: var(--draft);
}

.page {
  flex: 1;
  width: 100%;
  padding: var(--space-6) var(--page-inset) var(--space-8);
}

.colophon {
  padding: var(--space-4) var(--page-inset);
  border-top: 1px solid var(--rule);
  color: var(--muted);
  font-size: 0.875rem;
}

@media (max-width: 40rem) {
  .masthead {
    flex-direction: column;
    align-items: stretch;
    gap: var(--space-2);
  }

  .masthead-nav {
    flex-wrap: nowrap;
    justify-content: flex-start;
    overflow-x: auto;
    white-space: nowrap;
    scrollbar-width: none;
  }
}

.skip-link {
  position: absolute;
  left: var(--space-2);
  top: -3rem;
  padding: var(--space-2) var(--space-3);
  background: var(--ink);
  color: var(--paper);
}

.skip-link:focus {
  top: var(--space-2);
}
</style>
