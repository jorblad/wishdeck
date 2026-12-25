<template>
  <q-layout view="hHh lpR fFf">
    <q-page-container>
      <q-page class="q-pa-md flex flex-center">
        <q-card style="width: 380px; max-width: 90vw">
          <q-card-section>
            <div class="text-h6">{{ t('resetPassword.title') }}</div>
          </q-card-section>
          <q-card-section>
            <div v-if="done" role="status">{{ t(token ? 'resetPassword.changed' : 'resetPassword.sent') }}</div>
            <q-form v-else @submit.prevent="submit">
              <template v-if="token">
                <q-input
                  v-model="password"
                  :label="t('settings.newPassword')"
                  :hint="t('login.passwordHint')"
                  type="password"
                  autocomplete="new-password"
                  autofocus
                />
              </template>
              <template v-else>
                <div class="q-mb-sm">{{ t('resetPassword.intro') }}</div>
                <q-input v-model="email" :label="t('login.email')" type="email" autocomplete="email" autofocus />
              </template>
              <div v-if="errorMessage" class="bg-negative text-white rounded-borders q-pa-sm q-mt-md" role="alert">
                {{ errorMessage }}
              </div>
              <q-btn
                type="submit"
                color="primary"
                class="full-width q-mt-md"
                :label="t(token ? 'settings.changePassword' : 'resetPassword.send')"
                :loading="loading"
                :disable="token ? !password : !email"
              />
            </q-form>
            <div class="text-center q-mt-sm">
              <q-btn v-if="linkFailed" flat dense :label="t('resetPassword.newLink')" @click="startOver" />
              <q-btn flat dense :label="t('login.backToLogin')" to="/login" />
            </div>
          </q-card-section>
        </q-card>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRoute, useRouter } from 'vue-router';
import { api } from 'boot/axios';
import { authErrorMessage } from 'src/utils/authErrors';

const { t } = useI18n();
const route = useRoute();
const router = useRouter();

// The link in the email carries the token after the #. Without one, ask for the email.
const token = ref(route.hash.slice(1));
const email = ref('');
const password = ref('');
const loading = ref(false);
const done = ref(false);
const linkFailed = ref(false);
const errorMessage = ref('');

async function submit() {
  loading.value = true;
  errorMessage.value = '';
  try {
    if (token.value) {
      await api.post('/auth/password-reset/confirm', { token: token.value, new_password: password.value });
    } else {
      await api.post('/auth/password-reset/request', { email: email.value });
    }
    done.value = true;
  } catch (e) {
    linkFailed.value = !!token.value && e.response?.status === 400;
    errorMessage.value = authErrorMessage(e, t);
  } finally {
    loading.value = false;
  }
}

function startOver() {
  token.value = '';
  linkFailed.value = false;
  errorMessage.value = '';
  router.replace('/reset-password');
}
</script>
