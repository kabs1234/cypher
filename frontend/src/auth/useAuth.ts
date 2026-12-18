import { computed, readonly, ref, type ComputedRef, type Ref } from 'vue';

import * as authApi from '@/api/auth';
import { setTokenStore } from '@/api/client';
import type { User } from '@/api/types';

const TOKEN_KEY = 'cypher.token';

const currentUser = ref<User | null>(null);

setTokenStore({
  get: () => localStorage.getItem(TOKEN_KEY),
  clear: forgetSession,
});

const ready: Promise<void> = loadSession();

export type AuthState = {
  readonly user: Readonly<Ref<User | null>>;
  readonly isAuthenticated: ComputedRef<boolean>;
  readonly isStaff: ComputedRef<boolean>;
  readonly ready: Promise<void>;
  readonly signIn: (input: authApi.Credentials) => Promise<void>;
  readonly signUp: (input: authApi.SignupInput) => Promise<void>;
  readonly signOut: () => Promise<void>;
  readonly replaceUser: (user: User) => void;
  readonly replaceToken: (token: string) => void;
  readonly forgetSession: () => void;
};

export function useAuth(): AuthState {
  return {
    user: readonly(currentUser),
    isAuthenticated: computed(() => currentUser.value !== null),
    isStaff: computed(() => currentUser.value?.is_staff ?? false),
    ready,
    signIn,
    signUp,
    signOut,
    replaceUser,
    replaceToken,
    forgetSession,
  };
}

async function loadSession(): Promise<void> {
  if (localStorage.getItem(TOKEN_KEY) === null) {
    return;
  }
  try {
    currentUser.value = await authApi.getMe();
  } catch {
    forgetSession();
  }
}

async function signIn(input: authApi.Credentials): Promise<void> {
  startSession(await authApi.login(input));
}

async function signUp(input: authApi.SignupInput): Promise<void> {
  startSession(await authApi.signup(input));
}

async function signOut(): Promise<void> {
  try {
    await authApi.logout();
  } finally {
    forgetSession();
  }
}

function startSession(result: authApi.AuthResult): void {
  replaceToken(result.token);
  replaceUser(result.user);
}

function replaceUser(user: User): void {
  currentUser.value = user;
}

function replaceToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

function forgetSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  currentUser.value = null;
}
