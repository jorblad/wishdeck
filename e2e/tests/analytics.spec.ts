import { test, expect } from '@playwright/test';

// One test for both, because only the first account is an admin.
test('admin sets up analytics and is told about new accounts', async ({ page, playwright, baseURL }) => {
  // First registrant becomes admin.
  const email = `umami_${Date.now()}@example.com`;
  await page.goto('/login');
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill('S3cret!!');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByText('My Wishlists')).toBeVisible({ timeout: 10000 });

  // Configure Umami via the admin settings API (authenticated request).
  const src = 'https://analytics.example.com/script.js';
  const resp = await page.request.put('/api/v1/settings', {
    data: { values: { UMAMI_SRC: src, UMAMI_ID: 'site-abc-123' } },
  });
  expect(resp.status()).toBe(200);

  // Reload so the analytics boot picks up the new public settings.
  await page.goto('/');
  const script = page.locator('#umami-analytics');
  await expect(script).toHaveAttribute('data-website-id', 'site-abc-123');
  await expect(script).toHaveAttribute('src', src);

  // Somebody else signs up, and the admin sees it in the menu and in the user list.
  const visitor = await playwright.request.newContext({ baseURL });
  const signUp = await visitor.post('/api/v1/auth/register', {
    data: { email: `newcomer_${Date.now()}@example.com`, password: 'S3cret!!' },
  });
  expect(signUp.status()).toBe(201);
  await visitor.dispose();

  await page.goto('/');
  await expect(page.getByTestId('new-users')).toBeVisible();
  await page.getByRole('link', { name: 'Users' }).click();
  await expect(page.locator('.q-table').getByText('New', { exact: true }).first()).toBeVisible();

  // Notifications are set up in the settings, and a test tells whether they work.
  await page.goto('/settings');
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(page.getByText('Nothing is turned on yet.')).toBeVisible();
  await page.request.put('/api/v1/settings', {
    data: { values: { SMTP_HOST: '127.0.0.1', SMTP_PORT: 1 } },
  });
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(page.getByText('Email: failed')).toBeVisible();
  await page.request.put('/api/v1/settings', { data: { values: { SMTP_HOST: '' } } });
});
