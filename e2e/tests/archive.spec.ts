import { test, expect } from '@playwright/test';

test('archived items and lists can be shown again', async ({ page }) => {
  const email = `arch_${Date.now()}@example.com`;
  await page.request.post('/api/v1/auth/register', { data: { email, password: 'S3cret!!' } });
  await page.request.post('/api/v1/auth/login', { data: { username: email, password: 'S3cret!!' } });
  const list = await (
    await page.request.post('/api/v1/wishlists', { data: { title: 'Active list' } })
  ).json();
  await page.request.post(`/api/v1/wishlists/${list.id}/items`, { data: { title: 'Old wish' } });
  const old = await (
    await page.request.post('/api/v1/wishlists', { data: { title: 'Archived list' } })
  ).json();
  await page.request.put(`/api/v1/wishlists/${old.id}`, { data: { archived: true } });

  await page.goto('/');
  await expect(page.getByText('Active list')).toBeVisible();
  await expect(page.getByText('Archived list')).toHaveCount(0);
  await page.getByText('Include archived').click();
  await expect(page.getByText('Archived list')).toBeVisible();

  await page.goto(`/wishlists/owner/${list.id}`);
  await page.getByText('Old wish').click();
  await page.locator('.q-dialog').getByRole('button', { name: 'Archive' }).click();
  await expect(page.getByText('Item archived')).toBeVisible();
  await expect(page.getByText('Old wish')).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId('edit-wishlist')).toBeVisible();
  await expect(page.getByText('Old wish')).toHaveCount(0);
  await page.getByTestId('more-actions').click();
  await page.getByText('Show archived items').click();
  await page.getByText('Old wish').click();
  await page.locator('.q-dialog').getByRole('button', { name: 'Unarchive' }).click();
  await expect(page.getByText('Item unarchived')).toBeVisible();
  await page.reload();
  await expect(page.getByText('Old wish')).toBeVisible();
});
