import { test, expect } from '@playwright/test';

test('login shows an error, and the password can be changed', async ({ page }) => {
  const email = `account_${Date.now()}@example.com`;
  await page.request.post('/api/v1/auth/register', { data: { email, password: 'S3cret!!' } });

  const login = async (address: string, password: string) => {
    await page.goto('/login');
    await page.getByLabel('Email').fill(address);
    await page.getByLabel('Password').fill(password);
    await page.getByRole('button', { name: 'Login', exact: true }).click();
  };

  await login(email, 'wrong-password');
  await expect(page.getByRole('alert')).toContainText('Wrong email or password');

  // The case of the email does not matter.
  await login(email.toUpperCase(), 'S3cret!!');
  await expect(page.getByText('My Wishlists')).toBeVisible();

  await page.goto('/profile');
  await page.getByLabel('Current password').fill('S3cret!!');
  await page.getByLabel('New password').fill('N3w-secret');
  await page.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByText('Password changed')).toBeVisible();

  await page.request.post('/api/v1/auth/logout');
  await login(email, 'N3w-secret');
  await expect(page.getByText('My Wishlists')).toBeVisible();
});

test('registering an email that is taken explains why', async ({ page }) => {
  const email = `taken_${Date.now()}@example.com`;
  await page.request.post('/api/v1/auth/register', { data: { email, password: 'S3cret!!' } });

  await page.goto('/login');
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill('S3cret!!');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('alert')).toContainText('already an account');
});

test('a password reset link that no longer works is explained', async ({ page }) => {
  await page.goto('/reset-password#used-link');
  await page.getByLabel('New password').fill('N3w-secret');
  await page.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByRole('alert')).toContainText('already been used');

  await page.getByRole('button', { name: 'Get a new link' }).click();
  await page.getByLabel('Email').fill('nobody@example.com');
  await page.getByRole('button', { name: 'Send link' }).click();
  await expect(page.getByRole('status')).toContainText('If there is an account');
});
