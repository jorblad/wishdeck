import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import { api } from 'boot/axios';
import { disablePush } from 'src/utils/push';

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null);
  const isAdmin = computed(() => user.value?.role === 'admin');
  const isAuthenticated = computed(() => !!user.value);

  async function fetchMe() {
    try {
      const { data } = await api.get('/auth/me');
      user.value = data;
    } catch {
      user.value = null;
    }
    return user.value;
  }

  async function logout() {
    // The next person on this device must not get the admin's notifications.
    await disablePush().catch(() => {});
    return api.post('/auth/logout').finally(() => {
      user.value = null;
    });
  }

  return { user, isAdmin, isAuthenticated, fetchMe, logout };
});
