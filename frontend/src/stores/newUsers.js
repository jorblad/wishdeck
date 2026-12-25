import { defineStore } from 'pinia';
import { ref } from 'vue';
import { api } from 'boot/axios';

/** Accounts that people created themselves and no admin has looked at yet. */
export const useNewUsersStore = defineStore('newUsers', () => {
  const count = ref(0);

  async function refresh() {
    try {
      const { data } = await api.get('/auth/users/new');
      count.value = data.count;
    } catch {
      // The badge is only a hint, so keep the last known number.
    }
  }

  async function markSeen(userIds) {
    if (!userIds.length) return;
    try {
      await api.post('/auth/users/seen', { user_ids: userIds });
    } catch {
      return; // They stay marked as new until the next visit.
    }
    await refresh();
  }

  return { count, refresh, markSeen };
});
