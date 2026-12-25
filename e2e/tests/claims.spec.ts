import { test, expect, type Browser } from '@playwright/test';

async function signedIn(browser: Browser, name: string) {
  const context = await browser.newContext();
  const email = `${name.toLowerCase()}_${Date.now()}@example.com`;
  await context.request.post('/api/v1/auth/register', {
    data: { email, password: 'S3cret!!', full_name: name },
  });
  await context.request.post('/api/v1/auth/login', {
    data: { username: email, password: 'S3cret!!' },
  });
  return context;
}

test('claims can be undone and stay hidden from the owner', async ({ browser }) => {
  const owner = await signedIn(browser, 'Owner');
  const list = await (
    await owner.request.post('/api/v1/wishlists', {
      data: { title: 'Claim list', visibility: 'unlisted' },
    })
  ).json();
  await owner.request.post(`/api/v1/wishlists/${list.id}/items`, { data: { title: 'Scarf' } });

  // A signed-in giver claims, undoes it, claims again and marks it as bought.
  const giver = await signedIn(browser, 'Giver');
  const page = await giver.newPage();
  await page.goto(`/wishlists/${list.slug}`);
  await page.getByRole('button', { name: 'Claim', exact: true }).click();
  await page.getByTestId('my-claim').click();
  await page.getByText('Cancel my claim').click();
  await page.getByRole('button', { name: 'Claim', exact: true }).click();
  await page.getByTestId('my-claim').click();
  await page.getByText('Mark as bought').click();
  await expect(page.getByTestId('my-claim')).toContainText('Bought by you');

  // Another person sees who has it and cannot take it.
  const other = await signedIn(browser, 'Other');
  const otherPage = await other.newPage();
  await otherPage.goto(`/wishlists/${list.slug}`);
  await expect(otherPage.getByText('Claimed by Giver')).toBeVisible();
  await expect(otherPage.getByRole('button', { name: 'Purchased', exact: true })).toBeDisabled();

  // The owner sees neither the claim nor a way to filter on it.
  const ownerPage = await owner.newPage();
  await ownerPage.goto(`/wishlists/owner/${list.id}`);
  await expect(ownerPage.getByText('Scarf')).toBeVisible();
  await expect(ownerPage.getByText(/Claim|Purchased|Bought/).filter({ hasNotText: 'Claim list' })).toHaveCount(0);
  await expect(ownerPage.getByLabel('Status')).toHaveCount(0);

  // If the owner deletes the item, the giver finds out.
  await ownerPage.locator('.q-item', { hasText: 'Scarf' }).getByRole('button').last().click();
  await ownerPage.getByRole('button', { name: 'OK' }).click();
  await expect(ownerPage.getByText('Scarf', { exact: true })).toHaveCount(0);
  await page.reload();
  await expect(page.getByText('Deleted from the wishlist after it was claimed')).toBeVisible();
  await expect(page.getByTestId('my-claim')).toContainText('Bought by you');

  await Promise.all([owner.close(), giver.close(), other.close()]);
});

test('claiming keeps the place in a long list', async ({ browser }) => {
  const owner = await signedIn(browser, 'Owner3');
  const list = await (
    await owner.request.post('/api/v1/wishlists', {
      data: { title: 'Long list', visibility: 'unlisted' },
    })
  ).json();
  await owner.request.post(`/api/v1/wishlists/${list.id}/items/bulk`, {
    data: { text: Array.from({ length: 40 }, (_, i) => `Wish number ${i}`).join('\n') },
  });

  const giver = await signedIn(browser, 'Giver3');
  const page = await giver.newPage();
  await page.goto(`/wishlists/${list.slug}`);
  const buttons = page.getByRole('button', { name: 'Claim', exact: true });
  await expect(buttons).toHaveCount(40);
  await buttons.nth(35).scrollIntoViewIfNeeded();
  const before = await page.evaluate(() => window.scrollY);
  expect(before).toBeGreaterThan(300);
  await buttons.nth(35).click();
  await expect(page.getByTestId('my-claim')).toBeInViewport();
  await expect(buttons).toHaveCount(39);
  expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(before - 100);

  await Promise.all([owner.close(), giver.close()]);
});

test('a visitor without an account can claim and undo it', async ({ browser }) => {
  const owner = await signedIn(browser, 'Owner2');
  const list = await (
    await owner.request.post('/api/v1/wishlists', {
      data: { title: 'Visitor list', visibility: 'unlisted' },
    })
  ).json();
  await owner.request.post(`/api/v1/wishlists/${list.id}/items`, { data: { title: 'Mug' } });

  const visitor = await browser.newContext();
  const page = await visitor.newPage();
  await page.goto(`/wishlists/${list.slug}`);
  await page.getByRole('button', { name: 'Claim', exact: true }).click();
  await page.getByLabel('Your name (optional)').fill('Grandma');
  await page.getByRole('button', { name: 'OK' }).click();
  await expect(page.getByTestId('my-claim')).toContainText('Claimed by you');

  // It survives a reload, because the token is kept in the browser.
  await page.reload();
  await page.getByTestId('my-claim').click();
  await page.getByText('Cancel my claim').click();
  await expect(page.getByRole('button', { name: 'Claim', exact: true })).toBeVisible();

  await Promise.all([owner.close(), visitor.close()]);
});

test('a claim made without an account can be released by another giver', async ({ browser }) => {
  const owner = await signedIn(browser, 'Owner4');
  const list = await (
    await owner.request.post('/api/v1/wishlists', {
      data: { title: 'Stuck list', visibility: 'unlisted' },
    })
  ).json();
  const item = await (
    await owner.request.post(`/api/v1/wishlists/${list.id}/items`, { data: { title: 'Lamp' } })
  ).json();
  const visitor = await browser.newContext();
  await visitor.request.post(`/api/v1/wishlists/items/${item.id}/claim?claimer_name=Grandpa`);

  const giver = await signedIn(browser, 'Giver4');
  const page = await giver.newPage();
  await page.goto(`/wishlists/${list.slug}`);
  await page.getByTestId('abandoned-claim').click();
  await page.getByText('Release the claim').click();
  await expect(page.getByText('Grandpa claimed this without an account')).toBeVisible();
  await page.getByRole('button', { name: 'OK' }).click();
  await expect(page.getByRole('button', { name: 'Claim', exact: true })).toBeVisible();

  await Promise.all([owner.close(), visitor.close(), giver.close()]);
});
