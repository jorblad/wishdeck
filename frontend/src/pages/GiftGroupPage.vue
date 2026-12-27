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
      <div class="text-h5 col" v-if="group">{{ group.name }}</div>
      <q-btn
        v-if="isOwner && group"
        flat
        color="negative"
        :label="t('giftExchange.deleteGroup')"
        @click="removeGroup"
      />
    </div>

    <q-inner-loading :showing="loading" />

    <template v-if="group && isOwner">
      <div class="text-subtitle1 q-mt-md">{{ t('giftExchange.participants') }}</div>
      <q-list bordered separator>
        <q-item v-for="p in members" :key="p.id">
          <q-item-section>
            <q-item-label>{{ p.name }}</q-item-label>
            <q-item-label caption v-if="p.family">
              {{ t('giftExchange.family') }}: {{ p.family }}
            </q-item-label>
            <q-item-label caption v-if="p.user_id">
              <q-badge color="green" :label="t('giftExchange.linked')" />
            </q-item-label>
          </q-item-section>
          <q-item-section side>
            <div class="row q-gutter-xs">
              <q-btn v-if="p.can_edit" dense flat round icon="edit" :aria-label="t('giftExchange.editPerson')" @click="openEditPerson(p)" />
              <q-btn
                dense
                flat
                round
                icon="person_remove"
                color="negative"
                :aria-label="t('giftExchange.removeParticipant')"
                @click="removeMember(p)"
              />
            </div>
          </q-item-section>
        </q-item>
      </q-list>

      <div class="row q-gutter-sm q-mt-xs">
        <q-btn
          color="primary"
          icon="add"
          :label="t('giftExchange.addMember')"
          @click="openAdd"
        />
        <q-btn
          color="secondary"
          icon="casino"
          :label="t('giftExchange.runDraw')"
          :disable="members.length < 2"
          @click="runDraw"
        />
      </div>

      <q-toggle
        class="q-mt-md"
        :model-value="group.show_assignments"
        :disable="savingVisibility"
        :label="t('giftExchange.showAssignments')"
        @update:model-value="setShowAssignments"
      />
      <div class="text-caption text-grey-7">
        {{ t('giftExchange.showAssignmentsHint') }}
      </div>

      <div class="text-subtitle1 q-mt-lg" v-if="assignments.length">
        {{ t('giftExchange.assignments') }}
      </div>
      <div
        v-if="problems.length"
        class="bg-amber-1 text-dark rounded-borders q-pa-sm q-my-sm"
        role="status"
      >
        <div v-for="p in problems" :key="p.type + p.name">
          {{ t(`giftExchange.drawProblems.${p.type}`, { name: p.name }) }}
        </div>
        <div class="q-mt-xs">{{ t('giftExchange.drawProblems.hint', { year: currentYear }) }}</div>
      </div>
       <q-list bordered separator v-if="assignments.length">
        <q-item v-for="a in assignments" :key="a.giver_id">
          <q-item-section>
            <q-item-label>
              {{ t('giftExchange.givesTo', { giver: a.giver_name, receiver: a.receiver_name }) }}
            </q-item-label>
            <q-item-label caption v-if="a.receiver_wishlist_slug">
              <q-btn
                flat
                dense
                no-caps
                icon="open_in_new"
                color="primary"
                :label="t('giftExchange.viewWishlist')"
                :to="`/wishlists/${a.receiver_wishlist_slug}`"
                class="q-px-xs"
              />
            </q-item-label>
          </q-item-section>
        </q-item>
      </q-list>
      <q-banner
        v-else-if="!drawError"
        class="bg-grey-2 text-dark dark:bg-grey-9 dark:text-white rounded-borders q-mt-sm"
      >
        {{ t('giftExchange.noAssignments') }}
      </q-banner>
      <q-banner
        v-if="drawError"
        class="bg-amber-1 text-amber-10 q-mb-md rounded-borders dark:bg-amber-10 dark:text-blue-1"
      >
        {{ drawError }}
      </q-banner>

      <div class="text-subtitle1 q-mt-lg">{{ t('giftExchange.history') }}</div>
      <div v-if="historyYears.length" class="q-gutter-xs">
        <q-chip
          v-for="y in historyYears"
          :key="y"
          clickable
          color="primary"
          text-color="white"
          @click="openHistory(y)"
        >
          {{ y }}
        </q-chip>
      </div>
      <div v-else class="text-caption text-grey-7 q-mb-xs">
        {{ t('giftExchange.noHistory') }}
      </div>
      <q-btn
        flat
        color="primary"
        icon="add"
        :label="t('giftExchange.addHistory')"
        @click="openHistory()"
      />
    </template>

    <template v-else-if="group && !isOwner">
      <q-banner class="bg-blue-1 text-blue-10 q-mb-md rounded-borders dark:bg-blue-10 dark:text-blue-1">
        {{ t('giftExchange.participantView') }}
      </q-banner>
      <q-card flat bordered v-if="myAssignment">
        <q-card-section>
          {{ t('giftExchange.myAssignment', { name: myAssignment.receiver_name }) }}
          <div v-if="myAssignment.receiver_wishlist_slug" class="q-mt-sm">
            <q-btn
              flat
              dense
              no-caps
              icon="open_in_new"
              color="primary"
              :label="t('giftExchange.viewWishlist')"
              :to="`/wishlists/${myAssignment.receiver_wishlist_slug}`"
            />
          </div>
        </q-card-section>
      </q-card>
      <q-banner
        v-else-if="!loading && !assignments.length"
        class="bg-grey-2 text-dark dark:bg-grey-9 dark:text-white rounded-borders"
      >
        {{ t('giftExchange.noAssignments') }}
      </q-banner>

      <template v-if="assignments.length">
        <div class="text-subtitle1 q-mt-lg">{{ t('giftExchange.assignments') }}</div>
        <q-list bordered separator>
          <q-item v-for="a in assignments" :key="a.giver_id">
            <q-item-section>
              {{ t('giftExchange.givesTo', { giver: a.giver_name, receiver: a.receiver_name }) }}
            </q-item-section>
          </q-item>
        </q-list>
      </template>
    </template>

    <!-- Add member dialog -->
    <q-dialog v-model="addOpen">
      <q-card style="width: 400px; max-width: 92vw">
        <q-card-section>
          <div class="text-h6">{{ t('giftExchange.addMember') }}</div>
        </q-card-section>
        <q-card-section>
          <q-select
            v-model="selectedPersonId"
            :options="peopleOptions"
            :label="t('giftExchange.person')"
            dense
            outlined
            use-input
            emit-value
            map-options
            clearable
            :input-debounce="200"
            @filter="filterPeople"
            class="q-mb-sm"
          />
          <q-input
            v-model="newPersonName"
            :label="t('giftExchange.newPerson')"
            dense
            outlined
            class="q-mb-sm"
          />
          <FamilySelect
            v-model="personFamily"
            :label="t('giftExchange.family')"
            :hint="t('giftExchange.familyHint')"
            class="q-mb-sm"
          />
          <UserLinkSelect v-model="linkUserId" :label="t('giftExchange.linkUser')" />
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat :label="t('common.cancel')" @click="addOpen = false" />
          <q-btn color="primary" :label="t('common.save')" @click="saveMember" />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Edit person dialog -->
    <q-dialog v-model="editOpen">
      <q-card style="width: 400px; max-width: 92vw">
        <q-card-section>
          <div class="text-h6">{{ t('giftExchange.editPerson') }}</div>
        </q-card-section>
        <q-card-section>
          <q-input
            v-model="personForm.name"
            :label="t('giftExchange.name')"
            dense
            outlined
            class="q-mb-sm"
          />
          <FamilySelect
            v-model="personForm.family"
            :label="t('giftExchange.family')"
            :hint="t('giftExchange.familyHint')"
            class="q-mb-sm"
          />
          <UserLinkSelect
            v-model="personForm.user_id"
            :label="t('giftExchange.linkUser')"
          />
          <q-select
            v-model="selectedWishlistId"
            :options="wishlistOptions"
            :label="t('giftExchange.linkedWishlist')"
            dense
            outlined
            emit-value
            map-options
            clearable
            class="q-mt-sm"
          />
          <div class="text-caption text-grey-7 q-mt-xs">
            {{ t('giftExchange.linkedWishlistHint') }}
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat :label="t('common.cancel')" @click="editOpen = false" />
          <q-btn color="primary" :label="t('common.save')" @click="savePerson" />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- Previous-year gifts dialog -->
    <q-dialog v-model="historyOpen">
      <q-card style="width: 460px; max-width: 92vw">
        <q-card-section>
          <div class="text-h6">{{ t('giftExchange.editHistory') }}</div>
        </q-card-section>
        <q-card-section>
          <q-input
            v-model.number="historyYear"
            :label="t('giftExchange.year')"
            type="number"
            dense
            outlined
            class="q-mb-md"
          />
          <div
            v-for="row in historyRows"
            :key="row.giver_id"
            class="row items-center q-mb-xs"
          >
            <div class="col-5">{{ row.giver_name }}</div>
            <div class="col">
              <q-select
                v-model="row.receiver_id"
                :options="receiverOptions(row.giver_id)"
                :label="t('giftExchange.givesToReceiver')"
                dense
                outlined
                emit-value
                map-options
                clearable
              />
            </div>
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat :label="t('common.cancel')" @click="historyOpen = false" />
          <q-btn color="primary" :label="t('common.save')" @click="saveHistory" />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </q-page>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useI18n } from 'vue-i18n';
import { api } from 'boot/axios';
import { useAuthStore } from 'stores/auth';
import { Dialog, useQuasar } from 'quasar';
import { drawProblems } from 'src/utils/drawProblems';
import { personErrorMessage } from 'src/utils/personErrors';
import FamilySelect from 'components/FamilySelect.vue';
import UserLinkSelect from 'components/UserLinkSelect.vue';

const { t } = useI18n();
const $q = useQuasar();
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const group = ref(null);
const loading = ref(false);
const members = ref([]);
const assignments = ref([]);
const myAssignment = ref(null);
const drawError = ref('');
const savingVisibility = ref(false);

const historyOpen = ref(false);
const historyYear = ref(new Date().getFullYear() - 1);
const historyRows = ref([]);
const historyYears = ref([]);

const isOwner = computed(
  () => group.value && group.value.owner_id === auth.user?.id,
);

const currentYear = new Date().getFullYear();
// Last year's draw may still be shown after New Year. That one is history, so
// changes to the group do not concern it.
const drawIsCurrent = computed(
  () => assignments.value.length > 0 && historyYears.value.includes(currentYear),
);
const problems = computed(() =>
  drawIsCurrent.value ? drawProblems(members.value, assignments.value) : [],
);

const addOpen = ref(false);
const editOpen = ref(false);
const selectedPersonId = ref(null);
const newPersonName = ref('');
const personFamily = ref('');
const linkUserId = ref(null);
const peopleOptions = ref([]);
const editingPersonId = ref(null);
const personForm = ref({ name: '', family: '', user_id: null });
const wishlists = ref([]);
const selectedWishlistId = ref(null);

const wishlistOptions = computed(() => [
  { label: t('wishlist.personNone'), value: null },
  ...wishlists.value.map((w) => ({ label: w.title, value: w.id })),
]);

async function loadWishlists() {
  try {
    const { data } = await api.get('/wishlists');
    wishlists.value = Array.isArray(data) ? data : [];
  } catch {
    wishlists.value = [];
  }
}

async function load() {
  loading.value = true;
  drawError.value = '';
  try {
    const { data } = await api.get(`/gift-exchange/groups/${route.params.id}`);
    group.value = data;
    if (isOwner.value || data.show_assignments) {
      const { data: a } = await api.get(
        `/gift-exchange/groups/${route.params.id}/assignments`,
      );
      assignments.value = a || [];
    } else {
      assignments.value = [];
    }
    if (isOwner.value) {
      members.value = data.members || [];
      await loadHistoryYears();
    } else {
      members.value = [];
      myAssignment.value = data.my_assignment || null;
    }
  } finally {
    loading.value = false;
  }
}

async function loadHistoryYears() {
  try {
    const { data } = await api.get(
      `/gift-exchange/groups/${route.params.id}/history`,
    );
    historyYears.value = data || [];
  } catch {
    historyYears.value = [];
  }
}

function receiverOptions(giverId) {
  return (members.value || [])
    .filter((m) => m.id !== giverId)
    .map((m) => ({
      label: m.name + (m.family ? ` (${m.family})` : ''),
      value: m.id,
    }));
}

function openHistory(year) {
  historyYear.value = year || new Date().getFullYear() - 1;
  historyRows.value = (members.value || []).map((m) => ({
    giver_id: m.id,
    giver_name: m.name,
    receiver_id: null,
  }));
  historyOpen.value = true;
  if (year) {
    api
      .get(`/gift-exchange/groups/${route.params.id}/assignments`, {
        params: { year },
      })
      .then(({ data }) => {
        const byGiver = {};
        for (const a of data || []) byGiver[a.giver_id] = a.receiver_id;
        historyRows.value = historyRows.value.map((r) => ({
          ...r,
          receiver_id: byGiver[r.giver_id] || null,
        }));
      });
  }
}

async function saveHistory() {
  const assignments = historyRows.value
    .filter((r) => r.receiver_id)
    .map((r) => ({ giver_id: r.giver_id, receiver_id: r.receiver_id }));
  if (!assignments.length) {
    historyOpen.value = false;
    return;
  }
  await api.post(`/gift-exchange/groups/${route.params.id}/assignments`, {
    year: historyYear.value,
    assignments,
  });
  historyOpen.value = false;
  // Also shows this year's draw again, in case that is the one that was changed.
  await load();
}

async function filterPeople(val, update) {
  const { data } = await api.get('/people', { params: { q: val || '' } });
  const taken = new Set(members.value.map((m) => m.id));
  update(() => {
    peopleOptions.value = data
      .filter((p) => !taken.has(p.id))
      .map((p) => ({
        label: p.name + (p.family ? ` (${p.family})` : ''),
        value: p.id,
      }));
  });
}

function openAdd() {
  selectedPersonId.value = null;
  newPersonName.value = '';
  personFamily.value = '';
  linkUserId.value = null;
  peopleOptions.value = [];
  addOpen.value = true;
}

async function saveMember() {
  let payload;
  if (selectedPersonId.value) {
    payload = { person_id: selectedPersonId.value };
  } else if (newPersonName.value.trim()) {
    payload = {
      name: newPersonName.value.trim(),
      family: personFamily.value?.trim() || null,
      user_id: linkUserId.value || null,
    };
  } else {
    return;
  }
  try {
    await api.post(`/gift-exchange/groups/${route.params.id}/members`, payload);
  } catch (e) {
    $q.notify({ type: 'negative', message: personErrorMessage(e, t) });
    return;
  }
  addOpen.value = false;
  await load();
}

function openEditPerson(p) {
  editingPersonId.value = p.id;
  personForm.value = {
    name: p.name,
    family: p.family || '',
    user_id: p.user_id || null,
  };
  loadWishlists().then(() => {
    const linked = wishlists.value.find((w) => w.person_id === p.id);
    selectedWishlistId.value = linked ? linked.id : null;
  });
  editOpen.value = true;
}

async function savePerson() {
  try {
    await updatePerson();
  } catch (e) {
    $q.notify({ type: 'negative', message: personErrorMessage(e, t) });
    return;
  }
  editOpen.value = false;
  await load();
}

async function updatePerson() {
  await api.put(`/people/${editingPersonId.value}`, {
    name: personForm.value.name,
    family: personForm.value.family || null,
    user_id: personForm.value.user_id || null,
  });
  // Sync the linked wishlist for this person (one wishlist per person).
  const newId = selectedWishlistId.value || null;
  const currentLinked = wishlists.value.find((w) => w.person_id === editingPersonId.value);
  const currentId = currentLinked ? currentLinked.id : null;
  if (newId && newId !== currentId) {
    await api.put(`/wishlists/${newId}`, { person_id: editingPersonId.value });
  } else if (!newId && currentId) {
    await api.put(`/wishlists/${currentId}`, { person_id: null });
  }
}

async function removeMember(p) {
  const inDraw =
    drawIsCurrent.value &&
    assignments.value.some((a) => a.giver_id === p.id || a.receiver_id === p.id);
  Dialog.create({
    title: t('giftExchange.removeParticipant'),
    message: p.name,
    ...(inDraw && {
      options: {
        type: 'checkbox',
        model: ['draw'],
        items: [{ label: t('giftExchange.updateDraw', { name: p.name }), value: 'draw' }],
      },
    }),
    cancel: true,
  }).onOk(async (chosen) => {
    try {
      await api.delete(`/gift-exchange/groups/${route.params.id}/members/${p.id}`, {
        params: { update_draw: inDraw && chosen.includes('draw') },
      });
    } catch {
      $q.notify({ type: 'negative', message: t('common.error') });
    }
    await load();
  });
}

async function runDraw() {
  Dialog.create({
    title: t('giftExchange.runDraw'),
    message: t(assignments.value.length ? 'giftExchange.redrawConfirm' : 'giftExchange.drawConfirm'),
    cancel: true,
  }).onOk(async () => {
    const { data } = await api.post(`/gift-exchange/groups/${route.params.id}/draw`);
    if (data.unsolvable) {
      drawError.value = data.message || t('giftExchange.unsolvable');
      assignments.value = [];
      return;
    }
    drawError.value = '';
    assignments.value = data.assignments || [];
    await load();
  });
}

async function setShowAssignments(value) {
  savingVisibility.value = true;
  try {
    const { data } = await api.put(`/gift-exchange/groups/${route.params.id}`, {
      show_assignments: value,
    });
    group.value.show_assignments = data.show_assignments;
  } finally {
    savingVisibility.value = false;
  }
}

async function removeGroup() {
  Dialog.create({
    title: t('giftExchange.deleteGroup'),
    cancel: true,
  }).onOk(async () => {
    await api.delete(`/gift-exchange/groups/${route.params.id}`);
    router.push('/gift-exchange');
  });
}

function goBack() {
  router.push('/gift-exchange');
}

onMounted(load);
</script>
