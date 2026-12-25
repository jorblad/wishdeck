<template>
  <q-card flat bordered class="q-mt-sm">
    <q-list separator>
      <q-item>
        <q-item-section>
          <div class="text-body2 text-weight-medium">{{ t('notices.push') }}</div>
          <div class="text-caption text-grey-7">{{ t(`notices.pushHelp.${state}`) }}</div>
        </q-item-section>
        <q-item-section side>
          <q-toggle
            :model-value="state === 'on'"
            :disable="busy || state === 'unsupported' || state === 'blocked'"
            :aria-label="t('notices.push')"
            @update:model-value="toggle"
          />
        </q-item-section>
      </q-item>
      <q-item>
        <q-item-section>
          <div class="text-body2 text-weight-medium">{{ t('notices.test') }}</div>
          <div class="text-caption text-grey-7">{{ t('notices.testHelp') }}</div>
          <div v-if="results" role="status">
            <div v-if="!results.length" class="text-body2">{{ t('notices.nothingSetUp') }}</div>
            <div v-for="[channel, error] in results" :key="channel" class="text-body2">
              <q-icon :name="error ? 'error' : 'check_circle'" :color="error ? 'negative' : 'positive'" />
              {{ t(`notices.channels.${channel}`) }}:
              {{ error ? t('notices.failed', { error }) : t('notices.sent') }}
            </div>
          </div>
        </q-item-section>
        <q-item-section side>
          <q-btn
            outline
            color="primary"
            :label="t('notices.send')"
            :loading="testing"
            :disable="unsaved"
            @click="sendTest"
          />
        </q-item-section>
      </q-item>
    </q-list>
  </q-card>
</template>

<script setup>
import { onMounted, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { useQuasar } from 'quasar';
import { api } from 'boot/axios';
import { disablePush, enablePush, pushState } from 'src/utils/push';

// A test uses the saved settings, so it has to wait until changes are saved.
defineProps({ unsaved: { type: Boolean, default: false } });

const { t } = useI18n();
const $q = useQuasar();
const state = ref('off');
const busy = ref(false);
const testing = ref(false);
const results = ref(null);

async function toggle(on) {
  busy.value = true;
  try {
    await (on ? enablePush() : disablePush());
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || e.message || t('common.error') });
  } finally {
    state.value = await pushState();
    busy.value = false;
  }
}

async function sendTest() {
  testing.value = true;
  results.value = null;
  try {
    const { data } = await api.post('/notifications/test');
    results.value = Object.entries(data.results);
  } catch (e) {
    $q.notify({ type: 'negative', message: e.response?.data?.detail || t('common.error') });
  } finally {
    testing.value = false;
  }
}

onMounted(async () => {
  state.value = await pushState();
});
</script>
