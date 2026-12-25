import { test, expect, type Browser } from '@playwright/test';

async function signedIn(browser: Browser, name: string) {
  const context = await browser.newContext();
  const email = `${name.toLowerCase()}_${Date.now()}@example.com`;
  const credentials = { email, password: 'S3cret!!', full_name: name };
  const user = await (
    await context.request.post('/api/v1/auth/register', { data: credentials })
  ).json();
  await context.request.post('/api/v1/auth/login', {
    data: { username: email, password: 'S3cret!!' },
  });
  return { context, id: user.id };
}

test('people can be deleted, but only by those who may change them', async ({ browser }) => {
  const name = `Person ${Date.now()}`;
  const creator = await signedIn(browser, 'Creator');
  await creator.context.request.post('/api/v1/people', { data: { name } });
  const other = await signedIn(browser, 'Bystander');

  const openPeople = async (context: typeof other.context) => {
    const page = await context.newPage();
    await page.goto('/gift-exchange');
    await page.getByRole('tab', { name: 'People' }).click();
    const row = page.locator('.q-item', { hasText: name });
    await expect(row).toBeVisible();
    return { page, row };
  };

  const asOther = await openPeople(other.context);
  await expect(asOther.row.getByRole('button')).toHaveCount(0);

  const asCreator = await openPeople(creator.context);
  await asCreator.row.getByRole('button').last().click();
  await asCreator.page.getByRole('button', { name: 'OK' }).click();
  await expect(asCreator.row).toHaveCount(0);

  await Promise.all([creator.context.close(), other.context.close()]);
});

test('the assigned giver can open a private wishlist, others cannot', async ({ browser }) => {
  const organizer = await signedIn(browser, 'Organizer');
  const receiver = await signedIn(browser, 'Receiver');
  const giver = await signedIn(browser, 'Giver');
  const outsider = await signedIn(browser, 'Outsider');
  const api = organizer.context.request;
  const group = await (
    await api.post('/api/v1/gift-exchange/groups', { data: { name: 'Pair' } })
  ).json();
  const people: any[] = [];
  for (const [name, id] of [['Receiver', receiver.id], ['Giver', giver.id]]) {
    const member = await api.post(`/api/v1/gift-exchange/groups/${group.id}/members`, {
      data: { name, user_id: id },
    });
    people.push(await member.json());
  }
  const list = await (
    await receiver.context.request.post('/api/v1/wishlists', { data: { title: 'Secret wishes' } })
  ).json();
  await receiver.context.request.put(`/api/v1/wishlists/${list.id}`, {
    data: { person_id: people[0].id },
  });
  await api.post(`/api/v1/gift-exchange/groups/${group.id}/draw`);

  const giverPage = await giver.context.newPage();
  await giverPage.goto(`/gift-exchange/${group.id}`);
  await giverPage.getByRole('link', { name: 'View wishlist' }).click();
  await expect(giverPage.getByText('Secret wishes')).toBeVisible();

  const outsiderPage = await outsider.context.newPage();
  await outsiderPage.goto(`/wishlists/${list.slug}`);
  await expect(outsiderPage.getByText('This list is private')).toBeVisible();

  await Promise.all([organizer, receiver, giver, outsider].map((u) => u.context.close()));
});
