import { describe, expect, it, vi } from 'vitest';

vi.mock('@/i18n', () => ({ i18n: { global: { t: (key: string) => key } } }));

import { formatDuration } from './format';

describe('formatDuration', () => {
  it('formats whole seconds', () => {
    expect(formatDuration(222)).toBe('3:42');
  });

  it('drops the fraction of a lyric line time', () => {
    expect(formatDuration(66.18)).toBe('1:06');
  });
});
