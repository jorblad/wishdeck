import { test, expect } from '@playwright/test';

test.use({ viewport: { width: 390, height: 844 } });

test('someone new can create an account, a list and a wish, and share it', async ({ page, browser }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Create an account' }).click();
  await page.getByLabel('Full name').fill('Grandma');
  await page.getByLabel('Email').fill(`grandma_${Date.now()}@example.com`);
  await page.getByLabel('Password').fill('S3cret!!');
  await page.getByRole('button', { name: 'Create account' }).click();

  await expect(page.getByTestId('no-wishlists')).toContainText('You have no wishlists yet');
  await page.getByTestId('new-wishlist').click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('Only you and the people you choose');
  await dialog.getByLabel('Title').fill('Christmas');
  await dialog.getByRole('button', { name: 'Create' }).click();

  await expect(page.getByTestId('empty-list')).toContainText('Add the first wish');
  await page.getByTestId('add-item').click();
  await page.getByRole('dialog').getByLabel('Title').fill('Wool socks');
  await page.getByRole('dialog').getByRole('button', { name: 'Add item' }).click();
  await expect(page.getByText('Wool socks')).toBeVisible();
  await expect(page.getByTestId('empty-list')).toHaveCount(0);

  // A new list is private. Sharing says so and opens it in one step.
  await page.getByTestId('share').click();
  await page.getByRole('button', { name: 'Get a link to share' }).click();
  const link = await page.getByRole('dialog').getByLabel('Link').inputValue();
  const visitor = await (await browser.newContext()).newPage();
  await visitor.goto(new URL(link).pathname);
  await expect(visitor.getByText('Wool socks')).toBeVisible();
});

test('the menu opens on top of the page and closes again', async ({ page }) => {
  await page.goto('/');
  const heading = page.getByText('Welcome to');
  const before = await heading.boundingBox();
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(page.getByText('Overview')).toBeInViewport();
  expect(await heading.boundingBox()).toEqual(before);
  await page.mouse.click(380, 600);
  await expect(page.getByText('Overview')).not.toBeInViewport();
});
