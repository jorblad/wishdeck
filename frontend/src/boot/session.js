import { boot } from 'quasar/wrappers';
import { api } from 'boot/axios';
import { i18n } from 'boot/i18n';
import { useAuthStore } from 'stores/auth';
import { isExpiredLogin } from 'src/utils/session';

// When the login has expired, send people to the login page and back again
// afterwards, instead of leaving them on a page where nothing can be saved.
export default boot(({ router }) => {
  api.interceptors.response.use(undefined, (error) => {
    const auth = useAuthStore();
    if (isExpiredLogin(error, auth.isAuthenticated)) {
      auth.user = null;
      // Pages show this text as the reason why saving failed.
      error.response.data = { detail: i18n.global.t('login.sessionExpired') };
      router.push({
        name: 'login',
        query: { redirect: router.currentRoute.value.fullPath, expired: '1' },
      });
    }
    return Promise.reject(error);
  });
});
