import { test, expect } from '@playwright/test';

test.describe('Gift exchange', () => {
  test('register, create group, add members, run draw', async ({ page }) => {
    const email = `ge_${Date.now()}@example.com`;

    // Register + auto-login (same flow as the core e2e path).
    await page.goto('/login');
    await page.getByRole('button', { name: 'Create an account' }).click();
    await page.getByLabel('Email').fill(email);
    await page.getByLabel('Password').fill('S3cret!!');
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByText('My Wishlists')).toBeVisible({ timeout: 10000 });

    // The module is enabled in the e2e stack.
    await page.goto('/gift-exchange');
    await expect(page.locator('.text-h5', { hasText: 'Gift Exchange' })).toBeVisible();

    // Create a group.
    await page.getByRole('button', { name: 'New group' }).click();
    const groupName = page.getByLabel('Group name');
    await expect(groupName).toBeVisible();
    await groupName.fill('Family 2026');
    await page.getByRole('button', { name: 'Save' }).click();

    await expect(page.getByText('Family 2026')).toBeVisible();
    await page.getByText('Family 2026').click();

    // Group detail shows the member manager.
    await expect(page.getByText('Participants')).toBeVisible();

    // Add people across two families (A and B). Two per family keeps the draw
    // solvable: with 2 in A and 1 in B, every A can only give to the single B,
    // so no valid derangement exists.
    const addBtn = page.getByRole('button', { name: 'Add member' });
    const people = [
      { name: 'Alice', family: 'A' },
      { name: 'Bob', family: 'A' },
      { name: 'Cousin1', family: 'B' },
      { name: 'Cousin2', family: 'B' },
    ];
     for (const p of people) {
       await addBtn.click();
       await page.getByLabel('New person name').fill(p.name);
       const fam = page.getByLabel('Family');
       await fam.click();
       await fam.pressSequentially(p.family);
       await fam.press('Enter');
       await page.getByRole('button', { name: 'Save' }).click();
     }
     for (const p of people) {
       await expect(page.getByText(p.name)).toBeVisible();
     }

     // Run the draw and confirm.
     await page.getByRole('button', { name: 'Run draw' }).click();
     await page.getByRole('button', { name: 'OK' }).click();

     // Assignments are shown (one "gives to" line per member).
     await expect(page.getByText('Assignments')).toBeVisible({ timeout: 10000 });
     await expect(page.getByText(/gives to/)).toHaveCount(4);

    // People directory: switch tab and add a global person.
    await page.goto('/gift-exchange');
    await expect(page.locator('.text-h5', { hasText: 'Gift Exchange' })).toBeVisible();
    await page.locator('.q-tab', { hasText: 'People' }).click();
     await page.getByRole('button', { name: 'Add person' }).click();
     await page.getByLabel('Name').fill('Global Person');
     await page.getByRole('button', { name: 'Save' }).click();
     await expect(page.getByText('Global Person')).toBeVisible();

     // The group also shows up as a card on the start page.
     await page.goto('/');
     await expect(page.getByText('Family 2026')).toBeVisible();
   });

  test('organizer chooses whether members see who gives to whom', async ({ page, browser }) => {
    const stamp = Date.now();
    const password = 'S3cret!!';
    const login = async (p: typeof page, email: string) => {
      await p.request.post('/api/v1/auth/register', { data: { email, password } });
      const res = await p.request.post('/api/v1/auth/login', {
        data: { username: email, password },
      });
      expect(res.ok()).toBeTruthy();
    };

    const memberContext = await browser.newContext();
    const member = await memberContext.newPage();
    await login(member, `ge_member_${stamp}@example.com`);
    const memberUser = await (await member.request.get('/api/v1/auth/me')).json();

    // The organizer sets up a group with three people and runs the draw.
    await login(page, `ge_owner_${stamp}@example.com`);
    const api = '/api/v1/gift-exchange/groups';
    const group = await (
      await page.request.post(api, { data: { name: `Members ${stamp}` } })
    ).json();
    for (const [name, user_id] of [['Alice', memberUser.id], ['Bob', null], ['Carol', null]]) {
      const res = await page.request.post(`${api}/${group.id}/members`, {
        data: { name, user_id },
      });
      expect(res.ok()).toBeTruthy();
    }
    expect((await page.request.post(`${api}/${group.id}/draw`)).ok()).toBeTruthy();

    await member.goto(`/gift-exchange/${group.id}`);
    await expect(member.getByText(/You are giving to/)).toBeVisible();
    await expect(member.getByText(/gives to/)).toHaveCount(0);

    // The organizer turns the setting on.
    await page.goto(`/gift-exchange/${group.id}`);
    const toggle = page.getByRole('switch', { name: 'Members can see all assignments' });
    await expect(toggle).toHaveAttribute('aria-checked', 'false');
    await toggle.click();
    await expect(toggle).toHaveAttribute('aria-checked', 'true');

    await member.reload();
    await expect(member.getByText(/You are giving to/)).toBeVisible();
    await expect(member.getByText(/gives to/)).toHaveCount(3);
    await expect(member.getByRole('button', { name: 'Run draw' })).toHaveCount(0);
    await memberContext.close();
  });
});
