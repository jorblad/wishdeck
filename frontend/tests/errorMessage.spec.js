import { readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import en from '../src/i18n/en';
import sv from '../src/i18n/sv';
import { errorMessage } from '../src/utils/errorMessage';

const lookup = (messages) => (key) => key.split('.').reduce((o, k) => o?.[k], messages);
const failed = (detail) => ({ isAxiosError: true, response: { data: { detail } } });
const source = readFileSync('src/utils/errorMessage.js', 'utf8');
const known = [...source.matchAll(/^ {2}(?:'([^']+)'|(\w+)): '[\w.]+',$/gm)].map((m) => m[1] || m[2]);

describe('errorMessage', () => {
  it('has a text in both languages for every error it knows', () => {
    expect(known.length).toBeGreaterThan(15);
    for (const detail of known) {
      for (const messages of [en, sv]) {
        const text = errorMessage(failed(detail), lookup(messages));
        expect(text, detail).toBeTruthy();
        expect(text, detail).not.toBe(messages.common.error);
      }
    }
  });

  it('knows errors that the API really sends', () => {
    const api = '../backend/app/api';
    const code = readdirSync(api, { recursive: true })
      .filter((name) => name.endsWith('.py'))
      .map((name) => readFileSync(`${api}/${name}`, 'utf8'))
      .join('');
    expect(known.filter((detail) => !code.includes(`"${detail}"`))).toEqual([]);
  });

  it('never shows raw server output', () => {
    const t = lookup(sv);
    expect(errorMessage(failed([{ msg: 'x' }]), t, 'item.deleteFailed')).toBe(sv.item.deleteFailed);
    expect(errorMessage(failed('Some new error'), t)).toBe(sv.common.error);
    expect(errorMessage(new TypeError('x is undefined'), t)).toBe(sv.common.error);
  });

  it('tells about lost connections and expired logins', () => {
    const t = lookup(en);
    expect(errorMessage({ isAxiosError: true }, t)).toBe(en.login.errors.unreachable);
    expect(errorMessage({ ...failed('Invalid token'), userMessage: 'Log in' }, t)).toBe('Log in');
  });
});
