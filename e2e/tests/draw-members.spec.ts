import { test, expect } from '@playwright/test';

test('changing the members after a draw is explained and can update the draw', async ({ page }) => {
  const email = `draw_${Date.now()}@example.com`;
  await page.request.post('/api/v1/auth/register', { data: { email, password: 'S3cret!!' } });
  await page.request.post('/api/v1/auth/login', { data: { username: email, password: 'S3cret!!' } });

  const groups = '/api/v1/gift-exchange/groups';
  const group = await (await page.request.post(groups, { data: { name: 'Changes' } })).json();
  const ids: string[] = [];
  for (const name of ['Ada', 'Ben', 'Cleo', 'Dora']) {
    const r = await page.request.post(`${groups}/${group.id}/members`, { data: { name } });
    ids.push((await r.json()).id);
  }
  await page.request.post(`${groups}/${group.id}/assignments`, {
    data: {
      year: new Date().getFullYear(),
      assignments: ids.map((id, i) => ({ giver_id: id, receiver_id: ids[(i + 1) % 4] })),
    },
  });

  await page.goto(`/gift-exchange/${group.id}`);
  await expect(page.getByText('Ada gives to Ben')).toBeVisible();
  await expect(page.getByRole('status')).toHaveCount(0);

  // Removing Ben hands his recipient to Ada, unless the box is cleared.
  const removeBen = page.locator('.q-item', { hasText: /^Ben/ }).getByRole('button').last();
  await removeBen.click();
  await expect(page.getByRole('checkbox')).toBeChecked();
  await page.getByRole('button', { name: 'OK' }).click();
  await expect(page.getByText('Ada gives to Cleo')).toBeVisible();
  await expect(page.getByRole('status')).toHaveCount(0);

  // Somebody new is not part of the draw.
  await page.getByRole('button', { name: 'Add participant' }).click();
  await page.getByLabel('New person name').fill('Eve');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toContainText('Eve is not in the draw');
});
