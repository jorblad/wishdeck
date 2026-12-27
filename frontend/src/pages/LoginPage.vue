<template>
  <q-layout view="hHh lpR fFf">
    <q-page-container>
      <q-page class="q-pa-md flex flex-center">
        <q-card style="width: 380px; max-width: 90vw">
          <q-card-section>
            <div class="text-h6">{{ mode === 'login' ? t('login.signIn') : t('login.createAccount') }}</div>
          </q-card-section>

          <q-card-section>
            <div
              v-if="route.query.expired && !errorMessage"
              class="bg-blue-1 text-blue-10 rounded-borders q-pa-sm q-mb-md"
              role="status"
            >
              {{ t('login.sessionExpired') }}
            </div>
            <q-form @submit.prevent="mode === 'login' ? localLogin() : localRegister()">
              <q-input v-model="email" :label="t('login.email')" type="email" autofocus />
              <q-input v-if="mode === 'register'" v-model="fullName" :label="t('login.fullName')" class="q-mt-sm" />
              <q-input
                v-if="mode === 'register'"
                v-model="username"
                :label="t('login.usernameOptional')"
                class="q-mt-sm"
              />
              <q-input v-model="password" :label="t('login.password')" type="password" class="q-mt-sm" />
              <div v-if="mode === 'register'" class="text-caption text-grey q-mt-xs">
                {{ t('login.passwordHint') }}
              </div>
              <div v-if="errorMessage" class="bg-negative text-white rounded-borders q-pa-sm q-mt-md" role="alert">
                {{ errorMessage }}
              </div>
              <q-btn
                type="submit"
                color="primary"
                class="full-width q-mt-md"
                :label="mode === 'login' ? t('login.login') : t('login.createAccount')"
                :loading="loading"
              />
            </q-form>

            <div class="text-center q-mt-sm">
              <q-btn
                v-if="mode === 'login' && publicSettings.passwordReset"
                flat
                dense
                class="full-width"
                :label="t('resetPassword.forgot')"
                to="/reset-password"
              />
              <q-btn
                v-if="publicSettings.registrationOpen"
                flat
                dense
                :label="mode === 'login' ? t('login.createAnAccount') : t('login.haveAccount')"
                @click="toggleMode"
              />
            </div>

            <template v-if="oidc.enabled">
              <q-separator class="q-my-md" />
              <q-btn
                outline
                color="secondary"
                class="full-width"
                :label="t('login.continueWith', { provider: oidc.name || t('login.sso') })"
                @click="startOidc"
              />
            </template>
          </q-card-section>
        </q-card>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useI18n } from 'vue-i18n';
import { useQuasar } from 'quasar';
import { api } from 'boot/axios';
import { useAuthStore } from 'stores/auth';
import { usePublicSettingsStore } from 'stores/publicSettings';
import { authErrorMessage } from 'src/utils/authErrors';

const { t } = useI18n();
const $q = useQuasar();

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();
const publicSettings = usePublicSettingsStore();
const mode = ref(route.query.register ? 'register' : 'login');
const email = ref('');
const password = ref('');
const fullName = ref('');
const username = ref('');
const loading = ref(false);
const errorMessage = ref('');
const oidc = ref({ enabled: false, name: '', issuer_url: '', client_id: '', scopes: '' });

onMounted(async () => {
  try {
    const { data } = await api.get('/auth/oidc/config');
    oidc.value = data;
  } catch {
    oidc.value = { enabled: false, name: '', issuer_url: '', client_id: '', scopes: '' };
  }
});

async function afterAuth() {
  await auth.fetchMe();
  const redirect = route.query.redirect;
  if (typeof redirect === 'string' && redirect.startsWith('/')) {
    router.push(redirect);
  } else {
    router.push('/');
  }
}

function toggleMode() {
  mode.value = mode.value === 'login' ? 'register' : 'login';
  errorMessage.value = '';
}

async function localLogin() {
  loading.value = true;
  errorMessage.value = '';
  try {
    await api.post('/auth/login', { username: email.value, password: password.value });
    await afterAuth();
  } catch (e) {
    // Without password reset, the text tells people to ask the administrator.
    errorMessage.value = publicSettings.passwordReset && e.response?.status === 401
      ? t('login.errors.wrongLogin')
      : authErrorMessage(e, t);
  } finally {
    loading.value = false;
  }
}

async function localRegister() {
  loading.value = true;
  errorMessage.value = '';
  try {
    await api.post('/auth/register', {
      email: email.value,
      password: password.value,
      full_name: fullName.value || null,
      username: username.value || null,
    });
    await localLogin(); // first user is promoted to admin automatically
  } catch (e) {
    errorMessage.value = authErrorMessage(e, t);
  } finally {
    loading.value = false;
  }
}

async function startOidc() {
  try {
    const issuer = (oidc.value.issuer_url || '').replace(/\/$/, '');
    const clientId = oidc.value.client_id;
    const scopes = oidc.value.scopes || 'openid email profile';
    const redirect = `${window.location.origin}/oidc/callback`;

    // Use the issuer's OpenID Connect discovery document so this works for any
    // provider (Entra ID, Keycloak, Google, etc.) without hardcoded paths.
    const discovery = await fetch(`${issuer}/.well-known/openid-configuration`).then((r) => r.json());
    const authEndpoint = discovery.authorization_endpoint;
    if (!authEndpoint) {
      throw new Error('OIDC authorization_endpoint not found in discovery document');
    }

    const state = Math.random().toString(36).slice(2) + Date.now().toString(36);
    sessionStorage.setItem('oidc_state', state);

    const params = new URLSearchParams({
      response_type: 'code',
      client_id: clientId,
      redirect_uri: redirect,
      scope: scopes,
      state,
    });
    window.location.href = `${authEndpoint}?${params.toString()}`;
  } catch (error) {
    console.error(error);
    $q.notify({ type: 'negative', message: t('login.oidcStartFailed') });
  }
}
</script>
