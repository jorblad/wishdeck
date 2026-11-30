import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import { api } from 'boot/axios';

// Holds the public (non-sensitive) server settings, including the
// ENABLE_GIFT_EXCHANGE feature flag used to show/hide the module.
export const usePublicSettingsStore = defineStore('publicSettings', () => {
  const settings = ref({});
  const loaded = ref(false);

  async function load() {
    try {
      const { data } = await api.get('/settings/public');
      settings.value = data || {};
    } catch {
      settings.value = {};
    }
    loaded.value = true;
  }

  const featureGiftExchange = computed(
    () => String(settings.value?.ENABLE_GIFT_EXCHANGE) === 'true',
  );

  // Claims are on by default; only an explicit 'false' from the server turns
  // them off globally (older servers / not-yet-loaded settings stay enabled).
  const featureClaims = computed(
    () => String(settings.value?.ALLOW_CLAIMS) !== 'false',
  );

  return { settings, loaded, load, featureGiftExchange, featureClaims };
});
