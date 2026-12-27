import { test, expect } from '@playwright/test';

test('private lists and expired logins lead to the login page and back', async ({ page }) => {
  const email = `session_${Date.now()}@example.com`;
  const account = { username: email, password: 'S3cret!!' };
  await page.request.post('/api/v1/auth/register', { data: { email, password: 'S3cret!!' } });
  await page.request.post('/api/v1/auth/login', { data: account });
  const list = await (
    await page.request.post('/api/v1/wishlists', { data: { title: 'Session list' } })
  ).json();

  const signIn = async () => {
    await page.getByLabel('Email').fill(email);
    await page.getByLabel('Password').fill('S3cret!!');
    await page.getByRole('button', { name: 'Login', exact: true }).click();
  };

  // The login expires while the page is open.
  await page.goto(`/wishlists/owner/${list.id}`);
  await expect(page.getByText('Session list')).toBeVisible();
  await page.context().clearCookies();
  await page.getByTestId('more-actions').click();
  await page.getByText('Show archived items').click();
  await expect(page.getByRole('status')).toContainText('You have been logged out');
  await signIn();
  await expect(page.getByText('Session list')).toBeVisible();

  // A visitor opens a link to a private list.
  await page.context().clearCookies();
  await page.goto(`/wishlists/${list.slug}`);
  await expect(page.getByText('This list is private')).toBeVisible();
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click();
  await signIn();
  await expect(page.getByText('Session list')).toBeVisible();
});
