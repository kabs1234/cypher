import { createI18n } from 'vue-i18n';

import { en, type Messages } from './en';
import { ru } from './ru';

export const LOCALES = ['en', 'ru'] as const;
export type Locale = (typeof LOCALES)[number];

const STORAGE_KEY = 'cypher.locale';
const RUSSIAN_PREFIX = 'ru';
const CHOICES_WITH_ZERO_FORM = 4;

export function initialLocale(): Locale {
  const stored = LOCALES.find((locale) => locale === localStorage.getItem(STORAGE_KEY));
  if (stored) {
    return stored;
  }
  return navigator.language.toLowerCase().startsWith(RUSSIAN_PREFIX) ? 'ru' : 'en';
}

function russianPluralForm(choice: number, choicesLength: number): number {
  if (choice === 0) {
    return 0;
  }
  const formIndex = russianFormIndex(choice);
  return choicesLength === CHOICES_WITH_ZERO_FORM ? formIndex + 1 : formIndex;
}

function russianFormIndex(count: number): number {
  const lastDigit = count % 10;
  const lastTwoDigits = count % 100;
  if (lastDigit === 1 && lastTwoDigits !== 11) {
    return 0;
  }
  if (lastDigit >= 2 && lastDigit <= 4 && (lastTwoDigits < 12 || lastTwoDigits > 14)) {
    return 1;
  }
  return 2;
}

export const i18n = createI18n<[Messages], Locale, false>({
  legacy: false,
  locale: initialLocale(),
  fallbackLocale: 'en',
  messages: { en, ru },
  pluralRules: { ru: russianPluralForm },
});

export function setLocale(locale: Locale): void {
  i18n.global.locale.value = locale;
  localStorage.setItem(STORAGE_KEY, locale);
  document.documentElement.lang = locale;
}

export function currentLocale(): Locale {
  return i18n.global.locale.value;
}
