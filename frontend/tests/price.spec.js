import { describe, expect, it } from 'vitest';
import { formatPrice } from 'src/utils/price';

const plain = (...args) => formatPrice(...args).replace(/\s/g, ' ');

describe('formatPrice', () => {
  it('follows the language and leaves out empty decimals', () => {
    expect(plain(299.5, 'SEK', 'sv')).toBe('299,50 kr');
    expect(plain(1299, 'sek', 'sv')).toBe('1 299 kr');
    expect(plain(20, 'EUR', 'en')).toBe('€20');
  });

  it('keeps other currencies as they were typed', () => {
    expect(plain(20, 'kr', 'sv')).toBe('20 kr');
    expect(plain(20, null, 'en')).toBe('20');
    expect(plain('19.9', '', 'en')).toBe('19.90');
  });
});
