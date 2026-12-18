<script setup lang="ts">
import { reactive } from 'vue';
import { RouterLink, useRoute, useRouter } from 'vue-router';

import { useAuth } from '@/auth/useAuth';
import { readNextPath } from '@/auth/nextRoute';
import FormErrors from '@/components/FormErrors.vue';
import FormField from '@/components/FormField.vue';
import { useSubmit } from '@/composables/useSubmit';

const route = useRoute();
const router = useRouter();
const { signIn } = useAuth();
const form = reactive({ username: '', password: '' });
const { errors, formError, isSaving, submit } = useSubmit();

function logIn(): Promise<void> {
  return submit(async () => {
    await signIn(form);
    await router.replace(readNextPath(route.query));
  });
}
</script>

<template>
  <form class="auth-form" novalidate @submit.prevent="logIn">
    <h1 class="auth-title">Log in</h1>
    <p class="auth-lead">
      Save tracks and terms to your collections, import any song and generate
      its annotations.
    </p>

    <FormErrors :errors="errors" :form-error="formError" />

    <FormField id="login-username" label="Username" :errors="errors.username">
      <input
        id="login-username"
        v-model="form.username"
        type="text"
        autocomplete="username"
      />
    </FormField>

    <FormField id="login-password" label="Password" :errors="errors.password">
      <input
        id="login-password"
        v-model="form.password"
        type="password"
        autocomplete="current-password"
      />
    </FormField>

    <div class="auth-actions">
      <button type="submit" class="button" :disabled="isSaving">Log in</button>
      <RouterLink :to="{ name: 'signup', query: route.query }">
        No account yet? Sign up
      </RouterLink>
    </div>
  </form>
</template>
