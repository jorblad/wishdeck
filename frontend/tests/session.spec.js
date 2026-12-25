import { describe, expect, it } from 'vitest';
import { isExpiredLogin } from '../src/utils/session';

const failure = (status, url = '/wishlists') => ({ config: { url }, response: { status } });

describe('isExpiredLogin', () => {
  it('is true when a signed-in user is refused', () => {
    expect(isExpiredLogin(failure(401), true)).toBe(true);
  });

  it('is false for visitors, other errors, wrong passwords and network failures', () => {
    expect(isExpiredLogin(failure(401), false)).toBe(false);
    expect(isExpiredLogin(failure(403), true)).toBe(false);
    expect(isExpiredLogin(failure(401, '/auth/login'), true)).toBe(false);
    expect(isExpiredLogin({ config: { url: '/wishlists' } }, true)).toBe(false);
  });
});
