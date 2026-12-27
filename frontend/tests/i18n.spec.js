import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import en from 'src/i18n/en';
import sv from 'src/i18n/sv';

describe('navigation and login translations', () => {
  const keys = (value, prefix = '') => Object.entries(value).flatMap(([key, entry]) => {
    const path = prefix ? `${prefix}.${key}` : key;
    return entry && typeof entry === 'object' ? keys(entry, path) : [path];
  });

  it('keeps the English and Swedish catalogs in sync', () => {
    expect(keys(sv).sort()).toEqual(keys(en).sort());
  });

  it('provides translated drawer titles and SSO labels in both locales', () => {
    expect(en.menu.title).toBe('Menu');
    expect(sv.menu.title).toBe('Meny');
    expect(en.login.continueWith).toBe('Continue with {provider}');
    expect(sv.login.continueWith).toBe('Fortsätt med {provider}');
    expect(en.login.oidcStartFailed).toBeTruthy();
    expect(sv.login.oidcStartFailed).toBeTruthy();
    expect(sv.item.quantityLabel).toBe('Antal');
    expect(sv.index.filter.all).toBe('Alla');
  });
});

describe('settings help', () => {
  // vue-i18n reads "|" as a separator between plural forms and shows only one part.
  it.each([['en', en], ['sv', sv]])('has no "|" in %s', (_, messages) => {
    for (const text of Object.values(messages.settings.help)) expect(text).not.toContain('|');
  });
});

describe('settings page', () => {
  const source = readFileSync('../backend/app/core/config.py', 'utf8');
  const settings = [...source.matchAll(/\{"key": "([A-Z_]+)"/g)].map((match) => match[1]);

  it.each([['en', en], ['sv', sv]])('has a name and a help text for every setting in %s', (_, messages) => {
    expect(settings.length).toBeGreaterThan(20);
    expect(settings.filter((key) => !messages.settings.labels[key])).toEqual([]);
    expect(settings.filter((key) => !messages.settings.help[key])).toEqual([]);
  });
});
