import { describe, expect, it } from 'vitest';
import { webLink } from 'src/utils/links';

describe('webLink', () => {
  it('keeps web addresses and completes those without https://', () => {
    expect(webLink('https://example.com/a')).toBe('https://example.com/a');
    expect(webLink('HTTP://example.com')).toBe('HTTP://example.com');
    expect(webLink('www.example.com/a')).toBe('https://www.example.com/a');
    expect(webLink('example.com:8080')).toBe('https://example.com:8080');
  });

  it.each(['javascript:alert(1)', ' javascript:alert(1)', 'data:text/html,x', '', null])(
    'does not open %s',
    (url) => expect(webLink(url)).toBeUndefined(),
  );
});
