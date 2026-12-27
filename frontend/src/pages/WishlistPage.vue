<template>
  <q-page class="q-pa-md">
    <div v-if="loading" class="text-center q-pa-xl"><q-spinner size="40px" /></div>
    <template v-else-if="wishlist">
      <div class="row items-start q-mb-xs">
        <div class="text-h5">{{ wishlist.title }}</div>
        <q-space />
        <q-btn
          v-if="canEdit"
          color="primary"
          dense
          :round="!showButtonLabels"
          icon="edit"
          :label="actionLabel('edit')"
          data-testid="edit-wishlist"
          @click="openEdit"
        />
        <q-btn
          flat
          dense
          :round="!showButtonLabels"
          icon="share"
          :label="actionLabel('share')"
          :disable="wishlist.visibility === 'private'"
          @click="openShare"
        >
          <q-tooltip v-if="!showButtonLabels">{{ t('wishlist.share') }}</q-tooltip>
        </q-btn>
        <q-btn
          v-if="canManage"
          flat
          dense
          :round="!showButtonLabels"
          icon="group_add"
          :label="actionLabel('collaborators')"
          @click="collaboratorsOpen = true"
        >
          <q-tooltip v-if="!showButtonLabels">{{ t('collaborators.title') }}</q-tooltip>
        </q-btn>
        <q-btn
          v-if="canEdit"
          flat
          dense
          :round="!showButtonLabels"
          icon="add"
          :label="actionLabel('add')"
          @click="quickAddOpen = true"
        >
          <q-tooltip v-if="!showButtonLabels">{{ t('quickAdd.add') }}</q-tooltip>
        </q-btn>
        <q-btn
          v-if="canEdit"
          flat
          dense
          :round="!showButtonLabels"
          icon="playlist_add"
          :label="actionLabel('import')"
          @click="bulkImportOpen = true"
        >
          <q-tooltip v-if="!showButtonLabels">{{ t('bulkImport.title') }}</q-tooltip>
        </q-btn>
        <q-btn
          v-if="canEdit"
          flat
          dense
          :round="!showButtonLabels"
          :icon="showArchived ? 'unarchive' : 'archive'"
          :label="actionLabel(showArchived ? 'hideArchived' : 'showArchived')"
          :color="showArchived ? 'warning' : ''"
          @click="showArchived = !showArchived"
        >
          <q-tooltip v-if="!showButtonLabels">{{ showArchived ? t('item.hideArchived') : t('item.showArchived') }}</q-tooltip>
        </q-btn>
        <q-btn
          v-if="canManage"
          flat
          dense
          :round="!showButtonLabels"
          icon="more_vert"
          :label="actionLabel('more')"
        >
          <q-menu>
            <q-list style="min-width: 180px">
              <q-item
                clickable
                v-close-popup
                @click="toggleArchive"
              >
                <q-item-section avatar>
                  <q-icon :name="wishlist.archived ? 'unarchive' : 'archive'" />
                </q-item-section>
                <q-item-section>
                  {{ wishlist.archived ? t('index.unarchiveList') : t('index.archiveList') }}
                </q-item-section>
              </q-item>
              <q-item
                clickable
                v-close-popup
                class="text-negative"
                @click="removeWishlist"
              >
                <q-item-section avatar>
                  <q-icon name="delete" />
                </q-item-section>
                <q-item-section>{{ t('index.deleteList') }}</q-item-section>
              </q-item>
            </q-list>
          </q-menu>
        </q-btn>
      </div>
      <div v-if="wishlist.visibility === 'private' && !wishlist.shared_with_me" class="text-caption text-negative q-mb-md">
        {{ t('wishlist.privateShareHint') }}
      </div>
      <div v-if="wishlist.shared_with_me" class="text-caption text-grey q-mb-md">
        <template v-if="canManage">{{ t('collaborators.youManage') }}</template>
        <template v-else-if="canEdit">{{ t('collaborators.youCanEdit') }}</template>
        <template v-else>{{ t('collaborators.youViewOnly') }}</template>
      </div>
      <div class="text-caption q-mb-md">{{ wishlist.description }}</div>

      <div class="row q-col-gutter-sm q-mb-md">
        <div class="col-12" :class="showClaims ? 'col-sm-4' : 'col-sm-6'">
          <q-select
            v-model="itemSortBy"
            :options="itemSortOptions"
            :label="t('wishlist.sort.label')"
            dense
            outlined
            emit-value
            map-options
          />
        </div>
        <div class="col-12" :class="showClaims ? 'col-sm-4' : 'col-sm-6'">
          <q-select
            v-model="itemFilterCategory"
            :options="categoryFilterOptions"
            :label="t('wishlist.filter.category')"
            dense
            outlined
            emit-value
            map-options
            clearable
          />
        </div>
        <div v-if="showClaims" class="col-12 col-sm-4">
          <q-select
            v-model="itemFilterStatus"
            :options="statusFilterOptions"
            :label="t('wishlist.filter.status')"
            dense
            outlined
            emit-value
            map-options
            clearable
          />
        </div>
      </div>

      <q-expansion-item
        v-for="cat in visibleGroups"
        :key="cat.name"
        :label="cat.name"
        icon="label"
        default-opened
      >
        <q-list separator>
          <q-item
            v-for="item in cat.items"
            :key="item.id"
            clickable
            @click="openItem(item)"
          >
            <q-item-section avatar v-if="item.image_url">
              <q-avatar size="48px"><img :src="item.image_url" /></q-avatar>
            </q-item-section>
            <q-item-section>
              <q-item-label>{{ item.title }}</q-item-label>
              <q-item-label v-if="item.removed" caption class="text-weight-bold">
                {{ t('wishlist.removedItem') }}
              </q-item-label>
              <q-item-label v-if="item.price != null || item.quantity != null" caption>
                <span v-if="item.price != null" class="q-mr-sm">{{ formatPrice(item.price, item.currency, locale) }}</span>
                <span v-if="item.quantity != null">×{{ item.quantity }}</span>
              </q-item-label>
              <q-item-label v-if="showClaims && item.claimed_by_name && !item.claimed_by_me" caption>
                {{ t('wishlist.claimedBy', { name: item.claimed_by_name }) }}
              </q-item-label>
            </q-item-section>
            <q-item-section side>
              <template v-if="canEdit && !item.removed">
                <q-btn
                  v-if="!item.archived"
                  size="sm"
                  flat
                  round
                  icon="archive"
                  @click.stop="archiveItem(item)"
                >
                  <q-tooltip>{{ t('item.archive') }}</q-tooltip>
                </q-btn>
                <q-btn
                  v-else
                  size="sm"
                  flat
                  round
                  icon="unarchive"
                  color="warning"
                  @click.stop="unarchiveItem(item)"
                >
                  <q-tooltip>{{ t('item.unarchive') }}</q-tooltip>
                </q-btn>
                <q-btn
                  size="sm"
                  flat
                  round
                  icon="delete"
                  color="negative"
                  :aria-label="t('item.delete')"
                  @click.stop="deleteItem(item)"
                >
                  <q-tooltip>{{ t('item.delete') }}</q-tooltip>
                </q-btn>
              </template>
              <q-btn
                v-if="showClaims && item.claimed_by_me"
                size="sm"
                color="teal"
                icon-right="arrow_drop_down"
                data-testid="my-claim"
                :label="t(item.status === 'purchased' ? 'wishlist.boughtByMe' : 'wishlist.claimedByMe')"
                @click.stop
              >
                <q-menu>
                  <q-list style="min-width: 200px">
                    <q-item
                      v-if="item.status !== 'purchased'"
                      v-close-popup
                      clickable
                      @click="markPurchased(item)"
                    >
                      <q-item-section avatar><q-icon name="shopping_bag" /></q-item-section>
                      <q-item-section>{{ t('wishlist.markPurchased') }}</q-item-section>
                    </q-item>
                    <q-item v-close-popup clickable @click="releaseClaim(item)">
                      <q-item-section avatar><q-icon name="undo" /></q-item-section>
                      <q-item-section>{{ t('wishlist.releaseClaim') }}</q-item-section>
                    </q-item>
                  </q-list>
                </q-menu>
              </q-btn>
              <q-btn
                v-else-if="showClaims && item.claim_abandoned"
                size="sm"
                color="grey-8"
                icon-right="arrow_drop_down"
                data-testid="abandoned-claim"
                :label="t('wishlist.status.' + item.status)"
                @click.stop
              >
                <q-menu>
                  <q-list style="min-width: 200px">
                    <q-item v-close-popup clickable @click="releaseAbandoned(item)">
                      <q-item-section avatar><q-icon name="undo" /></q-item-section>
                      <q-item-section>{{ t('wishlist.releaseAbandoned') }}</q-item-section>
                    </q-item>
                  </q-list>
                </q-menu>
              </q-btn>
              <q-btn
                v-else-if="showClaims && (canClaim || item.status !== 'open')"
                size="sm"
                :color="item.status === 'open' ? 'primary' : 'grey'"
                :label="item.status === 'open' ? t('wishlist.claim') : t('wishlist.status.' + item.status)"
                :disable="item.status !== 'open'"
                @click.stop="claim(item)"
              />
            </q-item-section>
          </q-item>
        </q-list>
      </q-expansion-item>
      <div v-if="hiddenCount" class="text-center q-mt-md">
        <q-btn
          outline
          color="primary"
          data-testid="show-more"
          :label="t('wishlist.showMore', { count: hiddenCount })"
          @click="pagesShown += 1"
        />
      </div>
    </template>
    <div v-else class="text-center">
      <div class="text-grey">{{ t(isPrivate ? 'wishlist.privateList' : 'wishlist.notFound') }}</div>
      <template v-if="isPrivate && !auth.isAuthenticated">
        <div class="q-mt-md">{{ t('wishlist.privateSignIn') }}</div>
        <q-btn
          color="primary"
          class="q-mt-sm"
          :label="t('login.signIn')"
          :to="{ name: 'login', query: { redirect: route.fullPath } }"
        />
      </template>
    </div>

    <WishlistEditDialog
      v-model="editDialog.open"
      :wishlist="editDialog.wishlist"
      @saved="onSaved"
    />

    <QuickAddDialog
      v-model="quickAddOpen"
      :wishlist-id="wishlist ? wishlist.id : ''"
      :categories="wishlist ? wishlist.categories : []"
      @added="onItemAdded"
      @category-created="onCategoryCreated"
    />

    <BulkImportDialog
      v-model="bulkImportOpen"
      :wishlist-id="wishlist ? wishlist.id : ''"
      :categories="wishlist ? wishlist.categories : []"
      @imported="onItemsImported"
    />

    <ItemInfoDialog
      v-model="itemDialog.open"
      :item="itemDialog.item"
      :is-owner="canEdit && !itemDialog.item?.removed"
      :allow-claims="showClaims"
      :categories="wishlist ? wishlist.categories : []"
      :wishlist-slug="wishlist ? wishlist.slug : ''"
      @saved="onItemSaved"
      @deleted="onItemDeleted"
      @archived="onItemArchived"
      @category-created="onCategoryCreated"
    />

    <q-dialog v-model="shareOpen">
      <q-card style="width: 520px; max-width: 92vw">
        <q-card-section class="text-h6">{{ t('wishlist.share') }}</q-card-section>
        <q-card-section>
          <q-input
            :model-value="shareUrl"
            readonly
            outlined
            dense
            class="q-mb-sm"
          >
            <template #append>
              <q-btn flat round dense icon="content_copy" @click="copyLink" />
            </template>
          </q-input>
          <div class="text-caption text-grey">
            {{ t('wishlist.shareHint') }}
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat :label="t('common.close')" @click="shareOpen = false" />
          <q-btn
            v-if="canManage && wishlist.visibility === 'private'"
            color="primary"
            :label="t('wishlist.changeVisibility')"
            @click="openShareThenEdit"
          />
          <q-btn color="primary" :label="t('wishlist.copyLink')" @click="copyLink" />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <CollaboratorsDialog
      v-model="collaboratorsOpen"
      :wishlist-id="wishlist ? wishlist.id : ''"
      @changed="onCollaboratorsChanged"
    />
  </q-page>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useI18n } from 'vue-i18n';
import { useQuasar } from 'quasar';
import { copyToClipboard } from 'quasar';
import { api } from 'boot/axios';
import { useAuthStore } from 'stores/auth';
import { usePublicSettingsStore } from 'stores/publicSettings';
import { getClaimToken, removeClaimToken, saveClaimToken } from 'src/utils/claimTokens';
import { firstItems } from 'src/utils/paging';
import { formatPrice } from 'src/utils/price';
import WishlistEditDialog from 'components/WishlistEditDialog.vue';
import QuickAddDialog from 'components/QuickAddDialog.vue';
import BulkImportDialog from 'components/BulkImportDialog.vue';
import ItemInfoDialog from 'components/ItemInfoDialog.vue';
import CollaboratorsDialog from 'components/CollaboratorsDialog.vue';

const route = useRoute();
const router = useRouter();
const { t, locale } = useI18n();
const $q = useQuasar();
const auth = useAuthStore();
const publicSettings = usePublicSettingsStore();
const wishlist = ref(null);
const loading = ref(true);
const isPrivate = ref(false);
const editDialog = ref({ open: false, wishlist: null });
const quickAddOpen = ref(false);
const bulkImportOpen = ref(false);
const itemDialog = ref({ open: false, item: null });
const shareOpen = ref(false);
const collaboratorsOpen = ref(false);
const showArchived = ref(false);
const itemSortBy = ref('priority');
const itemFilterCategory = ref(null);
const itemFilterStatus = ref(null);
const pagesShown = ref(1);

// The person the list is for must not see what is reserved.
const showClaims = computed(
  () =>
    !!wishlist.value?.allow_claims &&
    publicSettings.featureClaims &&
    !wishlist.value.is_recipient
);

const canClaim = computed(() => auth.isAuthenticated || publicSettings.featurePublicClaims);

// Short labels on desktop/laptop widths; phones and tablets keep icon-only
// buttons with tooltips so the header row stays compact.
const showButtonLabels = computed(() => $q.screen.gt.sm);
function actionLabel(key) {
  return showButtonLabels.value ? t(`wishlist.actions.${key}`) : undefined;
}

watch(showClaims, (enabled) => {
  if (!enabled) itemFilterStatus.value = null;
});

const itemSortOptions = computed(() => [
  { label: t('wishlist.sort.priority'), value: 'priority' },
  { label: t('wishlist.sort.priceAsc'), value: 'priceAsc' },
  { label: t('wishlist.sort.priceDesc'), value: 'priceDesc' },
  { label: t('wishlist.sort.title'), value: 'title' },
]);

const categoryFilterOptions = computed(() => [
  { label: t('wishlist.filter.allCategories'), value: null },
  ...(wishlist.value?.categories || []).map((c) => ({ label: c.name, value: c.id })),
]);

const statusFilterOptions = computed(() => [
  { label: t('wishlist.filter.allStatuses'), value: null },
  { label: t('wishlist.status.open'), value: 'open' },
  { label: t('wishlist.status.claimed'), value: 'claimed' },
  { label: t('wishlist.status.purchased'), value: 'purchased' },
]);

const isOwner = computed(
  () => !!wishlist.value && wishlist.value.owner_id === auth.user?.id
);
const canEdit = computed(() => !!wishlist.value && wishlist.value.can_edit);
const canManage = computed(() => !!wishlist.value && wishlist.value.can_manage);

function onCollaboratorsChanged() {
  load();
}

async function toggleArchive() {
  try {
    await api.put(`/wishlists/${wishlist.value.id}`, { archived: !wishlist.value.archived });
    wishlist.value.archived = !wishlist.value.archived;
    $q.notify({ type: 'positive', message: wishlist.value.archived ? t('index.listArchived') : t('index.listUnarchived') });
  } catch (e) {
    $q.notify({ type: 'negative', message: e?.response?.data?.detail || t('common.error') });
  }
}

function removeWishlist() {
  $q.dialog({
    title: t('index.deleteList'),
    message: t('index.confirmDeleteList', { title: wishlist.value.title }),
    cancel: true,
    persistent: true,
  }).onOk(async () => {
    try {
      await api.delete(`/wishlists/${wishlist.value.id}`);
      $q.notify({ type: 'positive', message: t('index.listDeleted') });
      router.push('/');
    } catch (e) {
      $q.notify({ type: 'negative', message: e?.response?.data?.detail || t('common.error') });
    }
  });
}

const shareUrl = computed(() => {
  if (!wishlist.value?.slug) return '';
  return `${window.location.origin}/wishlists/${wishlist.value.slug}`;
});

function openShare() {
  shareOpen.value = true;
}
async function copyLink() {
  try {
    await copyToClipboard(shareUrl.value);
    $q.notify({ type: 'positive', message: t('wishlist.linkCopied') });
  } catch {
    $q.notify({ type: 'negative', message: t('wishlist.copyFailed') });
  }
}
function openShareThenEdit() {
  shareOpen.value = false;
  openEdit();
}

function openEdit() {
  editDialog.value = { open: true, wishlist: wishlist.value };
}
function onSaved(data) {
  // Visitors can no longer open the link of a list made private, so move to the
  // owner view, whose address nobody would think of passing on.
  if (route.name === 'public-wishlist' && data?.visibility === 'private') {
    router.push({ name: 'owner-wishlist', params: { id: data.id } });
    return;
  }
  load();
}
function onItemAdded() {
  load();
}
function onItemsImported() {
  load();
}
function onCategoryCreated(cat) {
  if (wishlist.value && !wishlist.value.categories.find((c) => c.id === cat.id)) {
    wishlist.value.categories.push(cat);
  }
}
function openItem(item) {
  const cat = wishlist.value?.categories?.find((c) => c.id === item.category_id);
  itemDialog.value = {
    open: true,
    item: { ...item, categoryName: cat ? cat.name : undefined },
  };
}
function onItemSaved() {
  load();
}
function onItemDeleted(item) {
  if (wishlist.value?.items) {
    wishlist.value.items = wishlist.value.items.filter((i) => i.id !== item.id);
  }
  $q.notify({ type: 'positive', message: t('item.deleted') });
}
function onItemArchived(item) {
  const local = wishlist.value?.items?.find((i) => i.id === item.id);
  if (local) local.archived = true;
  $q.notify({ type: 'positive', message: t('item.archived') });
}

const grouped = computed(() => {
  if (!wishlist.value) return [];
  let items = (wishlist.value.items || []).filter((item) => {
    if (item.archived && !item.removed && !showArchived.value) return false;
    if (itemFilterCategory.value && item.category_id !== itemFilterCategory.value) return false;
    if (showClaims.value && itemFilterStatus.value && item.status !== itemFilterStatus.value) return false;
    return true;
  });
  items = [...items].sort((a, b) => {
    switch (itemSortBy.value) {
      case 'priceAsc':
        return (a.price ?? Infinity) - (b.price ?? Infinity);
      case 'priceDesc':
        return (b.price ?? -Infinity) - (a.price ?? -Infinity);
      case 'title':
        return a.title.localeCompare(b.title);
      case 'priority':
      default:
        return (b.priority ?? 0) - (a.priority ?? 0);
    }
  });
  const map = {};
  for (const item of items) {
    const cat = wishlist.value.categories.find((c) => c.id === item.category_id);
    const name = cat ? cat.name : t('wishlist.uncategorized');
    (map[name] ||= { name, items: [] }).items.push(item);
  }
  return Object.values(map);
});
const visibleGroups = computed(() =>
  firstItems(grouped.value, pagesShown.value * publicSettings.itemsPerPage)
);
const hiddenCount = computed(() => {
  const count = (groups) => groups.reduce((sum, g) => sum + g.items.length, 0);
  return count(grouped.value) - count(visibleGroups.value);
});

function claim(item) {
  if (auth.isAuthenticated) {
    submitClaim(item);
    return;
  }
  // Visitors without an account can tell the others who they are.
  $q.dialog({
    title: t('wishlist.claimAs'),
    message: t('wishlist.claimAsHint'),
    prompt: { model: '', type: 'text', label: t('wishlist.claimerName'), maxlength: 255 },
    cancel: true,
  }).onOk((name) => submitClaim(item, name));
}
async function submitClaim(item, claimerName) {
  await runClaimAction(async () => {
    const { data } = await api.post(`/wishlists/items/${item.id}/claim`, null, {
      params: claimerName ? { claimer_name: claimerName } : {},
    });
    if (data.claim_token) saveClaimToken(item.id, data.claim_token);
  });
}
async function releaseClaim(item) {
  await runClaimAction(async () => {
    await api.delete(`/wishlists/items/${item.id}/claim`, { headers: claimHeaders(item.id) });
    removeClaimToken(item.id);
  });
}
function releaseAbandoned(item) {
  $q.dialog({
    title: t('wishlist.releaseAbandoned'),
    message: t('wishlist.releaseAbandonedHint', {
      name: item.claimed_by_name || t('wishlist.somebody'),
    }),
    cancel: true,
  }).onOk(() => releaseClaim(item));
}
async function markPurchased(item) {
  await runClaimAction(() =>
    api.post(`/wishlists/items/${item.id}/purchase`, null, { headers: claimHeaders(item.id) })
  );
}
async function runClaimAction(action) {
  try {
    await action();
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e?.response?.status === 409 ? t('wishlist.alreadyClaimed') : t('wishlist.claimFailed'),
    });
  }
  // Also after a failure: somebody else may have changed the item.
  await load();
}
function claimHeaders(itemId) {
  const token = getClaimToken(itemId);
  return token ? { 'X-Claim-Token': token } : {};
}
async function deleteItem(item) {
  $q.dialog({
    title: t('item.deleteConfirmTitle'),
    message: t('item.deleteConfirmMessage', { title: item.title }),
    cancel: true,
    persistent: true,
  }).onOk(async () => {
    try {
      await api.delete(`/wishlists/items/${item.id}`);
      onItemDeleted(item);
    } catch (e) {
      $q.notify({
        type: 'negative',
        message: e?.response?.data?.detail || t('item.deleteFailed'),
      });
    }
  });
}
async function archiveItem(item) {
  try {
    await api.put(`/wishlists/items/${item.id}`, { archived: true });
    onItemArchived(item);
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e?.response?.data?.detail || t('item.archiveFailed'),
    });
  }
}
async function unarchiveItem(item) {
  try {
    await api.put(`/wishlists/items/${item.id}`, { archived: false });
    item.archived = false;
    $q.notify({ type: 'positive', message: t('item.unarchived') });
  } catch (e) {
    $q.notify({
      type: 'negative',
      message: e?.response?.data?.detail || t('item.unarchiveFailed'),
    });
  }
}

async function load(attempt = 1) {
  // Replacing the list with a spinner on every reload would lose the scroll position.
  loading.value = !wishlist.value;
  try {
    const params = showArchived.value ? { include_archived: true } : {};
    const data =
      route.name === 'owner-wishlist'
        ? (await api.get(`/wishlists/${route.params.id}`, { params })).data
        : (await api.get(`/wishlists/public/${route.params.slug}`, { params })).data;
    // The server cannot recognise a visitor without an account; their token can.
    for (const item of data.items) {
      if (publicSettings.featureClaims && !data.is_recipient && item.status !== 'open' && getClaimToken(item.id)) {
        item.claimed_by_me = true;
      }
    }
    wishlist.value = data;
  } catch (e) {
    console.error('Wishlist load failed:', e);
    isPrivate.value = e?.response?.status === 403;
    if (isPrivate.value) {
      wishlist.value = null;
      return;
    }
    $q.notify({
      type: 'negative',
      message: e?.response?.data?.detail || t('wishlist.loadFailed'),
    });
    // Retry once after a short delay to handle transient races (e.g. service
    // worker or DB replication lag right after creation).
    if (attempt === 1) {
      setTimeout(() => load(attempt + 1), 300);
      return;
    }
    wishlist.value = null;
  } finally {
    loading.value = false;
  }
}
// Archived items are only sent when asked for, so fetch again when toggled.
watch(showArchived, () => load());
onMounted(() => load());
</script>
