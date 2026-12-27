<template>
  <q-page class="q-pa-md">
    <div class="row items-center q-mb-md">
      <q-btn
        flat
        round
        dense
        icon="arrow_back"
        :aria-label="t('common.back')"
        @click="goBack"
      />
      <div class="text-h5">{{ t('settings.profileTitle') }}</div>
    </div>

    <q-card flat bordered class="q-mb-lg" style="max-width: 520px">
      <q-card-section>
        <div class="text-subtitle1 text-weight-medium q-mb-sm">
          {{ t('settings.profileTitle') }}
        </div>
        <div class="row q-col-gutter-md items-end">
          <div class="col-12 col-sm-8">
            <q-input
              v-model="profileName"
              :label="t('login.fullName')"
              dense
              outlined
              :disable="profileSaving"
            />
          </div>
          <div class="col-auto">
            <q-btn
              :label="t('settings.save')"
              color="primary"
              icon="save"
              :loading="profileSaving"
              :disable="!profileChanged"
              @click="saveProfile"
            />
          </div>
        </div>
      </q-card-section>
    </q-card>

    <q-card v-if="auth.user?.auth_provider === 'local'" flat bordered style="max-width: 520px">
      <q-card-section>
        <div class="text-subtitle1 text-weight-medium q-mb-sm">
          {{ t('settings.changePassword') }}
        </div>
        <q-form @submit.prevent="changePassword">
          <q-input
            v-model="currentPassword"
            :label="t('settings.currentPassword')"
            type="password"
            autocomplete="current-password"
            dense
            outlined
            class="q-mb-sm"
          />
          <q-input
            v-model="newPassword"
            :label="t('settings.newPassword')"
            :hint="t('login.passwordHint')"
            type="password"
            autocomplete="new-password"
            dense
            outlined
          />
          <div v-if="passwordError" class="bg-negative text-white rounded-borders q-pa-sm q-mt-sm" role="alert">
            {{ passwordError }}
          </div>
          <q-btn
            type="submit"
            class="q-mt-md"
            color="primary"
            :label="t('settings.changePassword')"
            :loading="passwordSaving"
            :disable="!currentPassword || !newPassword"
          />
        </q-form>
      </q-card-section>
    </q-card>
  </q-page>
</template>

<script setup>
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';
import { useQuasar } from 'quasar';
import { api } from 'boot/axios';
import { useAuthStore } from 'stores/auth';
import { authErrorMessage } from 'src/utils/authErrors';
import { errorMessage } from 'src/utils/errorMessage';

const { t } = useI18n();
const $q = useQuasar();
const router = useRouter();
const auth = useAuthStore();

const profileName = ref(auth.user?.full_name || '');
const profileSaving = ref(false);
const profileChanged = computed(
  () => (profileName.value || '') !== (auth.user?.full_name || '')
);

async function saveProfile() {
  profileSaving.value = true;
  try {
    await api.put('/auth/me', { full_name: profileName.value || null });
    await auth.fetchMe();
    profileName.value = auth.user?.full_name || '';
    $q.notify({ type: 'positive', message: t('settings.profileSaved') });
  } catch (e) {
    $q.notify({ type: 'negative', message: errorMessage(e, t) });
  } finally {
    profileSaving.value = false;
  }
}

const currentPassword = ref('');
const newPassword = ref('');
const passwordSaving = ref(false);
const passwordError = ref('');

async function changePassword() {
  passwordSaving.value = true;
  passwordError.value = '';
  try {
    await api.put('/auth/me/password', {
      current_password: currentPassword.value,
      new_password: newPassword.value,
    });
    currentPassword.value = '';
    newPassword.value = '';
    $q.notify({ type: 'positive', message: t('settings.passwordChanged') });
  } catch (e) {
    passwordError.value = authErrorMessage(e, t);
  } finally {
    passwordSaving.value = false;
  }
}

function goBack() {
  if (window.history.length > 1) router.back();
  else router.push('/');
}
</script>
