import { test, expect, type Page } from '@playwright/test';

// The settings are shared by all tests, so change only what this page is told.
async function withSettings(page: Page, values: Record<string, unknown>) {
  await page.route('**/api/v1/settings/public', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), ...values } });
  });
}

async function signIn(page: Page) {
  const data = { email: `settings_${Date.now()}_${Math.random()}@example.com`, password: 'S3cret!!' };
  await page.request.post('/api/v1/auth/register', { data });
  await page.request.post('/api/v1/auth/login', { data: { username: data.email, password: data.password } });
}

test('nobody is invited to create an account when registration is off', async ({ page }) => {
  await withSettings(page, { ENABLE_REGISTRATION: false });
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Create an account' })).toHaveCount(0);
  await page.goto('/login');
  await expect(page.getByRole('button', { name: 'Login', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Create an account' })).toHaveCount(0);
});

test('name, default visibility and items per page follow the settings', async ({ page }) => {
  await signIn(page);
  await withSettings(page, { APP_NAME: 'Family wishes', DEFAULT_VISIBILITY: 'unlisted', ITEMS_PER_PAGE: 2 });
  await page.goto('/');
  await expect(page).toHaveTitle('Family wishes');
  await expect(page.getByRole('link', { name: 'Family wishes' })).toBeVisible();

  await page.getByTestId('new-wishlist').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Title').fill('Long list');
  await expect(dialog.getByText('Anyone with the link', { exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: 'Create' }).click();
  await expect(page).toHaveURL(/wishlists\/owner\//);

  const id = page.url().split('/').pop();
  for (const title of ['One', 'Two', 'Three']) {
    await page.request.post(`/api/v1/wishlists/${id}/items`, { data: { title } });
  }
  await page.reload();
  const items = page.getByText(/^(One|Two|Three)$/);
  await expect(items).toHaveCount(2);
  await page.getByTestId('show-more').click();
  await expect(items).toHaveCount(3);
  await expect(page.getByTestId('show-more')).toHaveCount(0);
});

test('claiming follows the settings for the whole server', async ({ page, browser }) => {
  await signIn(page);
  const list = await (
    await page.request.post('/api/v1/wishlists', { data: { title: 'Claims off', visibility: 'unlisted' } })
  ).json();
  await page.request.post(`/api/v1/wishlists/${list.id}/items`, { data: { title: 'Scarf' } });
  const claim = (p: Page) => p.getByRole('button', { name: 'Claim', exact: true });

  // Without an account, when only people with an account may claim.
  const visitor = await (await browser.newContext()).newPage();
  await withSettings(visitor, { ALLOW_PUBLIC_CLAIMS: false });
  await visitor.goto(`/wishlists/${list.slug}`);
  await expect(visitor.getByText('Scarf')).toBeVisible();
  await expect(claim(visitor)).toHaveCount(0);

  const giver = await (await browser.newContext()).newPage();
  await signIn(giver);
  await giver.goto(`/wishlists/${list.slug}`);
  await expect(claim(giver)).toBeVisible();
  await withSettings(giver, { ALLOW_CLAIMS: false });
  await giver.reload();
  await expect(giver.getByText('Scarf')).toBeVisible();
  await expect(claim(giver)).toHaveCount(0);
  await expect(giver.getByLabel('Status')).toHaveCount(0);

  // The owner is not asked about claims on the list either.
  await withSettings(page, { ALLOW_CLAIMS: false });
  await page.goto(`/wishlists/owner/${list.id}`);
  await page.getByTestId('edit-wishlist').click();
  await expect(page.getByRole('dialog').getByLabel('Title')).toBeVisible();
  await expect(page.getByText('Allow others to claim items')).toHaveCount(0);
});
