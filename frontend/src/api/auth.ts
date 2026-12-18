import { requestEmpty, requestJson } from './client';
import type { User } from './types';

export type Credentials = {
  readonly username: string;
  readonly password: string;
};

export type SignupInput = Credentials & { readonly email: string };

export type AuthResult = {
  readonly token: string;
  readonly user: User;
};

export type ProfileChange = {
  readonly username?: string;
  readonly email?: string;
};

export type PasswordChange = {
  readonly current_password: string;
  readonly new_password: string;
};

export function signup(input: SignupInput): Promise<AuthResult> {
  return postJson('/auth/signup/', input);
}

export function login(input: Credentials): Promise<AuthResult> {
  return postJson('/auth/login/', input);
}

export function logout(): Promise<void> {
  return requestEmpty('/auth/logout/', { method: 'POST' });
}

export function getMe(): Promise<User> {
  return requestJson('/auth/me/');
}

export function updateMe(change: ProfileChange): Promise<User> {
  return requestJson('/auth/me/', {
    method: 'PATCH',
    body: JSON.stringify(change),
  });
}

export function changePassword(
  input: PasswordChange,
): Promise<{ readonly token: string }> {
  return postJson('/auth/password/', input);
}

export function deleteAccount(password: string): Promise<void> {
  return requestEmpty('/auth/me/', {
    method: 'DELETE',
    body: JSON.stringify({ password }),
  });
}

function postJson<TResult>(path: string, body: object): Promise<TResult> {
  return requestJson(path, { method: 'POST', body: JSON.stringify(body) });
}
