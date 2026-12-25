import { test, expect } from '@playwright/test';

test('wishlists can be sorted by age', async ({ page }) => {
  const email = `sort_${Date.now()}@example.com`;
  await page.request.post('/api/v1/auth/register', { data: { email, password: 'S3cret!!' } });
  await page.request.post('/api/v1/auth/login', { data: { username: email, password: 'S3cret!!' } });
  await page.request.post('/api/v1/wishlists', { data: { title: 'Older list' } });
  await page.waitForTimeout(1100); // timestamps have a resolution of one second in SQLite
  await page.request.post('/api/v1/wishlists', { data: { title: 'Newer list' } });

  await page.goto('/');
  const titles = page.getByText(/^(Older|Newer) list/);
  await expect(titles).toHaveText([/Newer/, /Older/]);
  await page.getByLabel('Sort by').click();
  await page.getByRole('option', { name: 'Oldest first' }).click();
  await expect(titles).toHaveText([/Older/, /Newer/]);
});
