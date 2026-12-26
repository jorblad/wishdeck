import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import { api } from 'boot/axios';
import { pageSize } from 'src/utils/paging';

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

  const featurePublicClaims = computed(
    () => String(settings.value?.ALLOW_PUBLIC_CLAIMS) !== 'false',
  );

  // Needs email and the site's address, so older or unconfigured servers don't have it.
  const passwordReset = computed(() => settings.value?.PASSWORD_RESET_AVAILABLE === true);

  const appName = computed(() => settings.value?.APP_NAME || 'WishDeck');

  // The server refuses new accounts anyway, so offer it unless it says no.
  const registrationOpen = computed(
    () => String(settings.value?.ENABLE_REGISTRATION) !== 'false',
  );

  const defaultVisibility = computed(() =>
    ['private', 'unlisted', 'public'].includes(settings.value?.DEFAULT_VISIBILITY)
      ? settings.value.DEFAULT_VISIBILITY
      : 'private',
  );

  const itemsPerPage = computed(() => pageSize(settings.value?.ITEMS_PER_PAGE));

  return {
    settings,
    loaded,
    load,
    appName,
    registrationOpen,
    defaultVisibility,
    itemsPerPage,
    featureGiftExchange,
    featureClaims,
    featurePublicClaims,
    passwordReset,
  };
});
