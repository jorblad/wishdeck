import { describe, expect, it } from 'vitest';
import en from '../src/i18n/en';
import sv from '../src/i18n/sv';
import { authErrorMessage } from '../src/utils/authErrors';

const lookup = (messages) => (key) => key.split('.').reduce((o, k) => o?.[k], messages);
const failed = (detail) => ({ response: { data: { detail } } });

describe('authErrorMessage', () => {
  it.each([
    'Invalid credentials',
    'Too many failed logins',
    'Account disabled',
    'Registration disabled',
    'Email domain not allowed',
    'Email already registered',
    'Username already in use',
    'Invalid email',
    'Invalid or expired reset link',
    'Current password is incorrect',
    'Password must be at least 8 characters',
  ])('translates "%s" in both languages', (detail) => {
    for (const messages of [en, sv]) {
      const text = authErrorMessage(failed(detail), lookup(messages));
      expect(text).toBeTruthy();
      expect(text).not.toBe(messages.common.error);
    }
  });

  it('falls back for unknown errors and lost connections', () => {
    expect(authErrorMessage(failed([{ msg: 'x' }]), lookup(en))).toBe(en.common.error);
    expect(authErrorMessage(new Error('x'), lookup(en))).toBe(en.login.errors.unreachable);
  });
});
