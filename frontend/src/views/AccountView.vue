<script setup lang="ts">
import { reactive, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';

import { changePassword, deleteAccount, updateMe } from '@/api/auth';
import { useAuth } from '@/auth/useAuth';
import FormErrors from '@/components/FormErrors.vue';
import FormField from '@/components/FormField.vue';
import { useSubmit } from '@/composables/useSubmit';

const router = useRouter();
const { t } = useI18n();
const auth = useAuth();

const profile = reactive({
  username: auth.user.value?.username ?? '',
  email: auth.user.value?.email ?? '',
});
const passwords = reactive({ current_password: '', new_password: '' });
const deletion = reactive({ password: '' });

const profileForm = useSubmit();
const passwordForm = useSubmit();
const deleteForm = useSubmit();
const profileSaved = ref(false);
const passwordSaved = ref(false);

function saveProfile(): Promise<void> {
  profileSaved.value = false;
  return profileForm.submit(async () => {
    auth.replaceUser(await updateMe(profile));
    profileSaved.value = true;
  });
}

function savePassword(): Promise<void> {
  passwordSaved.value = false;
  return passwordForm.submit(async () => {
    const { token } = await changePassword(passwords);
    auth.replaceToken(token);
    Object.assign(passwords, { current_password: '', new_password: '' });
    passwordSaved.value = true;
  });
}

function removeAccount(): Promise<void> {
  if (!window.confirm(t('account.deleteConfirm'))) {
    return Promise.resolve();
  }
  return deleteForm.submit(async () => {
    await deleteAccount(deletion.password);
    auth.forgetSession();
    await router.replace({ name: 'albums' });
  });
}
</script>

<template>
  <h1 class="account-title">{{ t('account.title') }}</h1>

  <div class="account-sections">
    <form class="auth-form" novalidate @submit.prevent="saveProfile">
      <h2 class="section-title">{{ t('account.profile') }}</h2>
      <FormErrors
        :errors="profileForm.errors.value"
        :form-error="profileForm.formError.value"
      />
      <FormField
        id="account-username"
        :label="t('auth.username')"
        :errors="profileForm.errors.value.username"
      >
        <input
          id="account-username"
          v-model="profile.username"
          type="text"
          autocomplete="username"
        />
      </FormField>
      <FormField
        id="account-email"
        :label="t('account.email')"
        :errors="profileForm.errors.value.email"
      >
        <input
          id="account-email"
          v-model="profile.email"
          type="email"
          autocomplete="email"
        />
      </FormField>
      <div class="auth-actions">
        <button
          type="submit"
          class="button"
          :disabled="profileForm.isSaving.value"
        >
          {{ t('account.saveProfile') }}
        </button>
        <p v-if="profileSaved" role="status">{{ t('account.saved') }}</p>
      </div>
    </form>

    <form class="auth-form" novalidate @submit.prevent="savePassword">
      <h2 class="section-title">{{ t('account.password') }}</h2>
      <FormErrors
        :errors="passwordForm.errors.value"
        :form-error="passwordForm.formError.value"
      />
      <FormField
        id="account-current-password"
        :label="t('account.currentPassword')"
        :errors="passwordForm.errors.value.current_password"
      >
        <input
          id="account-current-password"
          v-model="passwords.current_password"
          type="password"
          autocomplete="current-password"
        />
      </FormField>
      <FormField
        id="account-new-password"
        :label="t('account.newPassword')"
        :errors="passwordForm.errors.value.new_password"
      >
        <input
          id="account-new-password"
          v-model="passwords.new_password"
          type="password"
          autocomplete="new-password"
        />
      </FormField>
      <div class="auth-actions">
        <button
          type="submit"
          class="button"
          :disabled="passwordForm.isSaving.value"
        >
          {{ t('account.changePassword') }}
        </button>
        <p v-if="passwordSaved" role="status">{{ t('account.passwordChanged') }}</p>
      </div>
    </form>

    <form class="auth-form danger-zone" novalidate @submit.prevent="removeAccount">
      <h2 class="section-title">{{ t('account.deleteTitle') }}</h2>
      <FormErrors
        :errors="deleteForm.errors.value"
        :form-error="deleteForm.formError.value"
      />
      <FormField
        id="account-delete-password"
        :label="t('account.yourPassword')"
        :errors="deleteForm.errors.value.password"
      >
        <input
          id="account-delete-password"
          v-model="deletion.password"
          type="password"
          autocomplete="current-password"
        />
      </FormField>
      <div class="auth-actions">
        <button
          type="submit"
          class="button button-danger"
          :disabled="deleteForm.isSaving.value"
        >
          {{ t('account.deleteButton') }}
        </button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.account-title {
  padding-bottom: var(--space-6);
  font-size: clamp(2.5rem, 7vw, 5rem);
  font-weight: 800;
  font-stretch: 118%;
  letter-spacing: -0.02em;
}

.account-sections {
  display: grid;
  gap: var(--space-7);
}

.section-title {
  font-size: 1.5rem;
  font-weight: 800;
}

.danger-zone {
  padding-top: var(--space-5);
  border-top: 1px solid var(--rule);
}
</style>
