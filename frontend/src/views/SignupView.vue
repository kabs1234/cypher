<script setup lang="ts">
import { reactive } from 'vue';
import { useI18n } from 'vue-i18n';
import { RouterLink, useRoute, useRouter } from 'vue-router';

import { useAuth } from '@/auth/useAuth';
import { readNextPath } from '@/auth/nextRoute';
import FormErrors from '@/components/FormErrors.vue';
import FormField from '@/components/FormField.vue';
import { useSubmit } from '@/composables/useSubmit';

const route = useRoute();
const { t } = useI18n();
const router = useRouter();
const { signUp } = useAuth();
const form = reactive({ username: '', email: '', password: '' });
const { errors, formError, isSaving, submit } = useSubmit();

function createAccount(): Promise<void> {
  return submit(async () => {
    await signUp(form);
    await router.replace(readNextPath(route.query));
  });
}
</script>

<template>
  <form class="auth-form" novalidate @submit.prevent="createAccount">
    <h1 class="auth-title">{{ t('auth.signUpTitle') }}</h1>
    <p class="auth-lead">{{ t('auth.signUpLead') }}</p>

    <FormErrors :errors="errors" :form-error="formError" />

    <FormField id="signup-username" :label="t('auth.username')" :errors="errors.username">
      <input
        id="signup-username"
        v-model="form.username"
        type="text"
        autocomplete="username"
      />
    </FormField>

    <FormField
      id="signup-email"
      :label="t('auth.emailOptional')"
      :errors="errors.email"
    >
      <input
        id="signup-email"
        v-model="form.email"
        type="email"
        autocomplete="email"
      />
    </FormField>

    <FormField
      id="signup-password"
      :label="t('auth.password')"
      :hint="t('auth.passwordHint')"
      :errors="errors.password"
    >
      <input
        id="signup-password"
        v-model="form.password"
        type="password"
        autocomplete="new-password"
      />
    </FormField>

    <div class="auth-actions">
      <button type="submit" class="button" :disabled="isSaving">
        {{ t('auth.createAccount') }}
      </button>
      <RouterLink :to="{ name: 'login', query: route.query }">
        {{ t('auth.haveAccount') }}
      </RouterLink>
    </div>
  </form>
</template>
