import { test, expect } from '@playwright/test';

test('pages and API answers carry the protective headers', async ({ request }) => {
  for (const path of ['/', '/login', '/api/v1/healthz']) {
    const headers = (await request.get(path)).headers();
    expect(headers['x-frame-options'], path).toBe('SAMEORIGIN');
    expect(headers['content-security-policy'], path).toBe("frame-ancestors 'self'");
    expect(headers['x-content-type-options'], path).toBe('nosniff');
    expect(headers['referrer-policy'], path).toBe('strict-origin-when-cross-origin');
    expect(headers.server, path).toBe('nginx');
  }
});
