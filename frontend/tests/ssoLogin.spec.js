import { beforeEach, describe, expect, it, vi } from 'vitest';
import { finishSsoLogin, rememberSsoLogin, returnPath } from 'src/utils/ssoLogin';

beforeEach(() => {
  const store = new Map();
  vi.stubGlobal('sessionStorage', {
    getItem: (key) => store.get(key) ?? null,
    setItem: (key, value) => store.set(key, value),
    removeItem: (key) => store.delete(key),
  });
});

describe('SSO login', () => {
  it('returns to the page that asked for the login, once', () => {
    const state = rememberSsoLogin('/lists/abc?x=1');
    expect(finishSsoLogin(state)).toBe('/lists/abc?x=1');
    expect(finishSsoLogin(state)).toBeNull();
  });

  it('refuses a login that this browser did not start', () => {
    expect(finishSsoLogin('someone-else')).toBeNull();
    expect(finishSsoLogin(null)).toBeNull();
    rememberSsoLogin('/');
    expect(finishSsoLogin(null)).toBeNull();
    rememberSsoLogin('/');
    expect(finishSsoLogin('someone-else')).toBeNull();
  });

  it.each(['https://example.com', '//example.com', '/\\example.com', undefined, ['/a']])(
    'never leaves the app for %s',
    (redirect) => expect(returnPath(redirect)).toBe('/'),
  );
});
