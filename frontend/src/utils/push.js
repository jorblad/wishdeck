import { api } from 'boot/axios';

/** Browser push for the device in use. */

export function decodeKey(base64url) {
  const base64 = base64url.replace(/-/g, '+').replace(/_/g, '/');
  return Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
}

async function pushManager() {
  if (!('serviceWorker' in navigator) || !('Notification' in window)) return null;
  const registration = await navigator.serviceWorker.getRegistration();
  return registration?.pushManager ?? null;
}

/** 'unsupported' | 'blocked' | 'on' | 'off' */
export async function pushState() {
  const manager = await pushManager();
  if (!manager) return 'unsupported';
  if (Notification.permission === 'denied') return 'blocked';
  return (await manager.getSubscription()) ? 'on' : 'off';
}

export async function enablePush() {
  // Ask first: Safari only allows it as a direct answer to the tap.
  if ((await Notification.requestPermission()) !== 'granted') return;
  const manager = await pushManager();
  const { data } = await api.get('/notifications/push/key');
  // One made with another key, such as before a reinstall, can't be used.
  await (await manager.getSubscription())?.unsubscribe();
  const subscription = await manager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: decodeKey(data.public_key),
  });
  try {
    await api.post('/notifications/push/subscribe', subscription.toJSON());
  } catch (e) {
    await subscription.unsubscribe();
    throw e;
  }
}

export async function disablePush() {
  const subscription = await (await pushManager())?.getSubscription();
  if (!subscription) return;
  await subscription.unsubscribe();
  await api.post('/notifications/push/unsubscribe', { endpoint: subscription.endpoint });
}
