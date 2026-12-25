import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('boot/axios', () => ({ api: { get: vi.fn(), post: vi.fn() } }));

import { api } from 'boot/axios';
import { decodeKey, disablePush, enablePush, pushState } from 'src/utils/push';

function fakeBrowser({ permission = 'granted', subscription = null } = {}) {
  const pushManager = {
    getSubscription: async () => subscription,
    subscribe: vi.fn(async () => {
      subscription = {
        endpoint: 'https://push.example.com/a',
        toJSON: () => ({ endpoint: 'https://push.example.com/a' }),
        unsubscribe: async () => { subscription = null; },
      };
      return subscription;
    }),
  };
  vi.stubGlobal('Notification', { permission, requestPermission: async () => permission });
  vi.stubGlobal('navigator', {
    serviceWorker: { getRegistration: async () => ({ pushManager }) },
  });
  return pushManager;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

describe('browser push', () => {
  it('decodes a base64url key without padding', () => {
    expect([...decodeKey('-_8A')]).toEqual([251, 255, 0]);
  });

  it('tells when the browser cannot show or blocks notifications', async () => {
    expect(await pushState()).toBe('unsupported');
    fakeBrowser({ permission: 'denied' });
    expect(await pushState()).toBe('blocked');
  });

  it('can be turned on and off', async () => {
    fakeBrowser();
    api.get.mockResolvedValue({ data: { public_key: 'AAAA' } });
    api.post.mockResolvedValue({});
    expect(await pushState()).toBe('off');
    await enablePush();
    expect(await pushState()).toBe('on');
    await disablePush();
    expect(await pushState()).toBe('off');
    expect(api.post).toHaveBeenLastCalledWith('/notifications/push/unsubscribe', {
      endpoint: 'https://push.example.com/a',
    });
  });

  it('stays off when the server does not accept the device', async () => {
    fakeBrowser();
    api.get.mockResolvedValue({ data: { public_key: 'AAAA' } });
    api.post.mockRejectedValue(new Error('offline'));
    await expect(enablePush()).rejects.toThrow('offline');
    expect(await pushState()).toBe('off');
  });

  it('does not subscribe without permission', async () => {
    const pushManager = fakeBrowser({ permission: 'default' });
    await enablePush();
    expect(pushManager.subscribe).not.toHaveBeenCalled();
  });
});
