<script setup lang="ts">
import {
  cdxIconAdd,
  cdxIconBookmarkOutline,
  cdxIconBookmarkList,
  cdxIconListBullet,
  cdxIconRecentChanges,
  cdxIconReload,
  cdxIconTable,
  cdxIconTray,
} from "@wikimedia/codex-icons";
import type { TableColumn, TableSort } from "@wikimedia/codex";
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";

import { api, type Bookmark, type Collection, type UserEdit, type WikiOption } from "@/api/client";
import BookmarkDrawer from "@/components/BookmarkDrawer.vue";
import DashboardSidebar from "@/components/DashboardSidebar.vue";
import EmptyState from "@/components/EmptyState.vue";
import DiffModal from "@/components/DiffModal.vue";
import FeedEditCard from "@/components/FeedEditCard.vue";
import { useAuthStore } from "@/stores/auth";
import { useFeedStore } from "@/stores/feed";
import { useToastStore } from "@/stores/toast";
import { formatRelativeTime } from "@/utils/format";

const bookmarks = ref<Bookmark[]>([]);
const collections = ref<Collection[]>([]);
const edits = ref<UserEdit[]>([]);
const loading = ref(false);
const bookmarksLoading = ref(false);
const submitting = ref(false);
const error = ref<string | null>(null);
const selectedCollectionId = ref<string | null>(null);
const selectedTag = ref<string | null>(null);
const feedSourceFilter = ref<"user" | "article" | null>(null);
const sidebarRef = ref<InstanceType<typeof DashboardSidebar> | null>(null);
const searchQuery = ref("");
const showAddForm = ref(false);
const newEditKeys = ref(new Set<string>());
const diffEdit = ref<UserEdit | null>(null);
const diffOpen = ref(false);
const drawerBookmark = ref<Bookmark | null>(null);
const drawerOpen = ref(false);

const feedStore = useFeedStore();
const toast = useToastStore();
const auth = useAuthStore();
const { t } = useI18n();

const supportedWikis = ref<WikiOption[]>([]);
const bookmarkView = ref<"list" | "table">(
  (localStorage.getItem("sentinel-bookmark-view") as "list" | "table") || "list",
);
const ONBOARDING_KEY = "sentinel-onboarding-dismissed";
const showOnboarding = ref(localStorage.getItem(ONBOARDING_KEY) !== "1");

function dismissOnboarding() {
  showOnboarding.value = false;
  localStorage.setItem(ONBOARDING_KEY, "1");
}

const newBookmark = ref({
  bookmark_type: "user" as "user" | "article" | "edit",
  wiki_url: "",
  query: "",
  tags: "",
  collection_ids: [] as string[],
});

const bookmarkViewButtons = computed(() => [
  { label: t("common.list"), value: "list", icon: cdxIconListBullet, ariaLabel: t("common.list") },
  { label: t("common.table"), value: "table", icon: cdxIconTable, ariaLabel: t("common.table") },
]);

const feedFilterValue = computed({
  get: () => feedSourceFilter.value ?? "all",
  set: (value: string) => {
    feedSourceFilter.value = value === "all" ? null : (value as "user" | "article");
    loadFeed();
  },
});

const feedFilterButtons = computed(() => [
  { label: t("common.all"), value: "all" },
  { label: t("common.users"), value: "user" },
  { label: t("common.articles"), value: "article" },
]);

const bookmarkTableColumns = computed<TableColumn[]>(() => [
  { id: "title", label: t("common.title"), allowSort: true, minWidth: "12rem" },
  { id: "type", label: t("dashboard.type"), allowSort: true },
  { id: "wiki", label: t("common.wiki") },
  { id: "tags", label: t("common.tags") },
  { id: "added", label: t("common.added"), allowSort: true },
  { id: "actions", label: "", width: "6rem", textAlign: "end" },
]);

const bookmarkTableSort = ref<TableSort>({ added: "desc" });

const bookmarkTableRows = computed(() =>
  bookmarks.value.map((b) => ({
    id: b.id,
    title: b.title,
    type: t(`bookmarkType.${b.bookmark_type}`),
    wiki: wikiLabel(b.wiki_url),
    tags: b.tags.length ? b.tags.map((tag) => `#${tag}`).join(", ") : "—",
    added: formatRelativeTime(b.created_at),
    actions: b.id,
  })),
);

const bookmarkById = computed(() => new Map(bookmarks.value.map((b) => [b.id, b])));

function openBookmarkById(id: string) {
  const bookmark = bookmarkById.value.get(id);
  if (bookmark) openBookmarkDrawer(bookmark);
}

const wikiOptions = computed(() =>
  supportedWikis.value.map((wiki) => ({ label: wiki.label, value: wiki.url })),
);

const bookmarkTypeOptions = computed(() => [
  { label: t("dashboard.typeUser"), value: "user" },
  { label: t("dashboard.typeArticle"), value: "article" },
  { label: t("dashboard.typeEdit"), value: "edit" },
]);

function defaultWikiUrl(): string {
  return auth.user?.wiki_url || supportedWikis.value[0]?.url || "https://fa.wikipedia.org";
}

function wikiLabel(url: string): string {
  const match = supportedWikis.value.find((w) => w.url === url);
  if (match) return match.label;
  return url.replace("https://", "").split(".")[0];
}

watch(bookmarkView, (mode) => {
  localStorage.setItem("sentinel-bookmark-view", mode);
});

let searchTimer: ReturnType<typeof setTimeout> | undefined;

function editKey(edit: UserEdit): string {
  return `${edit.wiki_url}:${edit.revid}`;
}

function dedupeEdits(list: UserEdit[]): UserEdit[] {
  const seen = new Set<string>();
  return list.filter((edit) => {
    const key = editKey(edit);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function matchesFeedSource(edit: UserEdit): boolean {
  return !feedSourceFilter.value || edit.source === feedSourceFilter.value;
}

function prependEdit(edit: UserEdit) {
  if (!matchesFeedSource(edit)) return;
  const key = editKey(edit);
  newEditKeys.value = new Set([...newEditKeys.value, key]);
  edits.value = dedupeEdits([edit, ...edits.value]).slice(0, 100);
}

function isNewEdit(edit: UserEdit): boolean {
  return newEditKeys.value.has(editKey(edit));
}

async function loadBookmarks() {
  bookmarksLoading.value = true;
  try {
    bookmarks.value = await api.listBookmarks({
      collection_id: selectedCollectionId.value || undefined,
      tag: selectedTag.value || undefined,
      q: searchQuery.value.trim() || undefined,
    });
    syncDrawerBookmark();
  } finally {
    bookmarksLoading.value = false;
  }
}

async function loadFeed(refresh = false) {
  edits.value = await api.userEdits(refresh, feedSourceFilter.value || undefined);
}

function syncDrawerBookmark() {
  if (!drawerBookmark.value) return;
  const updated = bookmarks.value.find((b) => b.id === drawerBookmark.value!.id);
  if (updated) {
    drawerBookmark.value = updated;
  } else {
    drawerOpen.value = false;
    drawerBookmark.value = null;
  }
}

async function loadCollections() {
  collections.value = await api.listCollections();
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const settings = await api.getSettings();
    supportedWikis.value = settings.supported_wikis;
    if (!newBookmark.value.wiki_url) {
      newBookmark.value.wiki_url = settings.wiki_url;
    }
    await Promise.all([loadBookmarks(), loadCollections()]);
    await loadFeed();
    if (bookmarks.value.length === 0) {
      showAddForm.value = true;
    }
    await sidebarRef.value?.load();
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("dashboard.loadFailed");
    toast.error(error.value);
  } finally {
    loading.value = false;
  }
}

async function refreshFeed() {
  try {
    await loadFeed(true);
    newEditKeys.value = new Set();
    feedStore.clearBadge();
    toast.success(t("dashboard.feedRefreshed"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("dashboard.refreshFailed"));
  }
}

async function addBookmark() {
  error.value = null;
  submitting.value = true;
  try {
    const tags = newBookmark.value.tags
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    await api.createBookmark({
      bookmark_type: newBookmark.value.bookmark_type,
      wiki_url: newBookmark.value.wiki_url || defaultWikiUrl(),
      query: newBookmark.value.query,
      tags,
      collection_ids: newBookmark.value.collection_ids,
    });
    newBookmark.value = {
      bookmark_type: "user",
      wiki_url: defaultWikiUrl(),
      query: "",
      tags: "",
      collection_ids: [],
    };
    showAddForm.value = false;
    await load();
    toast.success(t("dashboard.bookmarkAdded"));
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("dashboard.addFailed");
    toast.error(error.value);
  } finally {
    submitting.value = false;
  }
}

function openBookmarkDrawer(bookmark: Bookmark) {
  drawerBookmark.value = bookmark;
  drawerOpen.value = true;
}

function closeBookmarkDrawer() {
  drawerOpen.value = false;
}

async function onDrawerUpdated() {
  await loadBookmarks();
  await sidebarRef.value?.load();
}

async function onDrawerDeleted() {
  drawerBookmark.value = null;
  drawerOpen.value = false;
  await load();
  await sidebarRef.value?.load();
}

function onCollectionSelect(id: string | null) {
  selectedCollectionId.value = id;
  loadBookmarks();
}

function onTagSelect(tag: string | null) {
  selectedTag.value = tag;
  loadBookmarks();
}

function openDiffPreview(edit: UserEdit) {
  diffEdit.value = edit;
  diffOpen.value = true;
}

function closeDiffPreview() {
  diffOpen.value = false;
}

const ownedCollections = computed(() => collections.value.filter((c) => c.is_owner));

const selectedCollectionName = computed(() => {
  if (!selectedCollectionId.value) return null;
  return collections.value.find((c) => c.id === selectedCollectionId.value)?.name ?? null;
});

const activeFilterLabel = computed(() => {
  const parts: string[] = [];
  if (selectedCollectionName.value) parts.push(selectedCollectionName.value);
  if (selectedTag.value) parts.push(`#${selectedTag.value}`);
  return parts.length ? parts.join(" · ") : null;
});

const bookmarkQueryPlaceholder = computed(() => {
  const type = newBookmark.value.bookmark_type;
  if (type === "user") return t("dashboard.placeholderUser");
  if (type === "article") return t("dashboard.placeholderArticle");
  return t("dashboard.placeholderEdit");
});

const emptyBookmarksDescription = computed(() => {
  if (searchQuery.value || activeFilterLabel.value) {
    return t("dashboard.noBookmarksFiltered");
  }
  return t("dashboard.noBookmarksEmpty");
});

function bookmarkChipStatus(type: Bookmark["bookmark_type"]) {
  if (type === "article") return "notice";
  if (type === "edit") return "warning";
  return "progressive";
}

watch(searchQuery, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadBookmarks, 300);
});

onMounted(() => {
  load();
  feedStore.connect(prependEdit);
});

onUnmounted(() => {
  clearTimeout(searchTimer);
  feedStore.disconnect();
});
</script>

<template>
  <div class="sentinel-page">
    <section class="sentinel-flex sentinel-flex--wrap sentinel-flex--between sentinel-flex--start sentinel-gap-lg">
      <div>
        <h1 class="sentinel-page-header__title">{{ t("dashboard.title") }}</h1>
        <p class="sentinel-page-header__subtitle">{{ t("dashboard.subtitle") }}</p>
      </div>
      <div class="sentinel-toolbar__actions">
        <CdxInfoChip :status="feedStore.connected ? 'success' : 'subtle'">
          <CdxIcon :icon="cdxIconRecentChanges" size="x-small" />
          {{ feedStore.connected ? t("dashboard.live") : t("dashboard.offline") }}
        </CdxInfoChip>
        <CdxButton
          v-if="feedStore.newCount > 0"
          action="destructive"
          weight="primary"
          size="small"
          @click="refreshFeed"
        >
          {{ t("dashboard.newRefresh", { count: feedStore.newCount }) }}
        </CdxButton>
        <CdxButton :disabled="loading" @click="refreshFeed">
          <CdxIcon :icon="cdxIconReload" size="small" />
          {{ t("dashboard.refreshFeed") }}
        </CdxButton>
      </div>
    </section>

    <div class="sentinel-grid-stats">
      <div class="sentinel-panel sentinel-stat">
        <div class="sentinel-stat__label-row">
          <CdxIcon :icon="cdxIconBookmarkOutline" size="small" />
          <span>{{ t("dashboard.bookmarks") }}</span>
        </div>
        <div class="sentinel-stat__value-row">
          <span class="sentinel-stat__value">{{ bookmarks.length }}</span>
          <span v-if="activeFilterLabel" class="sentinel-stat__hint">{{ t("common.filtered") }}</span>
        </div>
      </div>
      <div class="sentinel-panel sentinel-stat">
        <div class="sentinel-stat__label-row">
          <CdxIcon :icon="cdxIconBookmarkList" size="small" />
          <span>{{ t("dashboard.collections") }}</span>
        </div>
        <div class="sentinel-stat__value-row">
          <span class="sentinel-stat__value">{{ collections.length }}</span>
        </div>
      </div>
      <div class="sentinel-panel sentinel-stat">
        <div class="sentinel-stat__label-row">
          <CdxIcon :icon="cdxIconRecentChanges" size="small" />
          <span>{{ t("dashboard.recentEdits") }}</span>
        </div>
        <div class="sentinel-stat__value-row">
          <span class="sentinel-stat__value">{{ edits.length }}</span>
        </div>
      </div>
    </div>

    <CdxMessage v-if="error" type="error">{{ error }}</CdxMessage>

    <div
      v-if="showOnboarding && !bookmarks.length && !loading && auth.user"
      class="sentinel-panel sentinel-onboarding"
    >
      <div class="sentinel-panel__body">
        <div class="sentinel-flex sentinel-flex--wrap sentinel-flex--between sentinel-flex--start sentinel-gap-lg">
          <div class="sentinel-flex--1 sentinel-stack-sm">
            <h2 class="sentinel-font-semibold sentinel-text-blue">
              {{ t("dashboard.onboardingTitle", { name: auth.user.username }) }}
            </h2>
            <p class="sentinel-text-sm sentinel-text-muted">{{ t("dashboard.onboardingBody") }}</p>
            <ul class="sentinel-stack-xs sentinel-text-sm sentinel-text-muted">
              <li class="sentinel-flex sentinel-gap-sm">
                <span class="sentinel-text-teal">•</span>
                {{ t("dashboard.onboardingTipBookmarks") }}
              </li>
              <li class="sentinel-flex sentinel-gap-sm">
                <span class="sentinel-text-teal">•</span>
                {{ t("dashboard.onboardingTipCollections") }}
              </li>
              <li class="sentinel-flex sentinel-gap-sm">
                <span class="sentinel-text-teal">•</span>
                {{ t("dashboard.onboardingTipNotes") }}
              </li>
            </ul>
          </div>
          <CdxButton class="sentinel-flex--shrink-0" @click="dismissOnboarding">
            {{ t("dashboard.onboardingDismiss") }}
          </CdxButton>
        </div>
      </div>
    </div>

    <section class="sentinel-dashboard-grid">
      <aside class="sentinel-sidebar-sticky">
        <DashboardSidebar
          ref="sidebarRef"
          :selected-collection-id="selectedCollectionId"
          :selected-tag="selectedTag"
          @select-collection="onCollectionSelect"
          @select-tag="onTagSelect"
          @refresh="load"
        />
      </aside>

      <div class="sentinel-flex--1 sentinel-stack-md">
        <div class="sentinel-panel">
          <div class="sentinel-panel__body">
            <div class="sentinel-toolbar">
              <div class="sentinel-toolbar__search">
                <CdxSearchInput
                  v-model="searchQuery"
                  :placeholder="t('dashboard.searchPlaceholder')"
                  :aria-label="t('dashboard.searchAria')"
                />
              </div>
              <div class="sentinel-toolbar__actions">
                <CdxButton action="progressive" weight="primary" @click="showAddForm = !showAddForm">
                  <CdxIcon v-if="!showAddForm" :icon="cdxIconAdd" size="small" />
                  {{ showAddForm ? t("common.cancel") : t("dashboard.addBookmark") }}
                </CdxButton>
              </div>
            </div>
          </div>
        </div>

        <div v-if="showAddForm" class="sentinel-panel">
          <div class="sentinel-panel__header">
            <h2 class="sentinel-font-semibold">{{ t("dashboard.newBookmark") }}</h2>
          </div>
          <form class="sentinel-panel__body sentinel-stack-md" @submit.prevent="addBookmark">
            <CdxField :label="t('common.wiki')">
              <CdxSelect v-model:selected="newBookmark.wiki_url" :menu-items="wikiOptions" />
            </CdxField>
            <div class="sentinel-form-grid sentinel-form-grid--2">
              <CdxField :label="t('dashboard.type')">
                <CdxSelect
                  v-model:selected="newBookmark.bookmark_type"
                  :menu-items="bookmarkTypeOptions"
                />
              </CdxField>
              <CdxField :label="t('dashboard.target')">
                <CdxTextInput
                  v-model="newBookmark.query"
                  :placeholder="bookmarkQueryPlaceholder"
                  required
                />
              </CdxField>
            </div>
            <CdxField :label="t('common.tags')">
              <CdxTextInput
                v-model="newBookmark.tags"
                :placeholder="t('dashboard.tagsPlaceholder')"
              />
            </CdxField>
            <div v-if="ownedCollections.length">
              <p class="sentinel-text-xs sentinel-font-medium sentinel-text-muted sentinel-mb-sm">
                {{ t("dashboard.addToCollections") }}
              </p>
              <div class="sentinel-flex sentinel-flex--wrap sentinel-gap-md">
                <label
                  v-for="c in ownedCollections"
                  :key="c.id"
                  class="sentinel-checkbox-card"
                >
                  <CdxCheckbox v-model="newBookmark.collection_ids" :input-value="c.id" />
                  {{ c.name }}
                </label>
              </div>
            </div>
            <div class="sentinel-flex sentinel-gap-sm">
              <CdxButton action="progressive" weight="primary" type="submit" :disabled="submitting">
                {{ submitting ? t("common.adding") : t("dashboard.addBookmarkBtn") }}
              </CdxButton>
              <CdxButton weight="quiet" @click="showAddForm = false">{{ t("common.cancel") }}</CdxButton>
            </div>
          </form>
        </div>

        <div class="sentinel-panel">
          <div class="sentinel-panel__header sentinel-panel__header--wrap">
            <div>
              <h2 class="sentinel-font-semibold">{{ t("dashboard.bookmarks") }}</h2>
              <p v-if="activeFilterLabel" class="sentinel-text-xs sentinel-text-muted">
                {{ t("dashboard.filteredBy", { label: activeFilterLabel }) }}
              </p>
            </div>
            <div class="sentinel-panel-header-tools">
              <span v-if="bookmarksLoading" class="sentinel-text-xs sentinel-text-muted">
                {{ t("dashboard.searching") }}
              </span>
              <CdxToggleButtonGroup v-model="bookmarkView" :buttons="bookmarkViewButtons" />
            </div>
          </div>

          <div v-if="loading" class="sentinel-panel__body sentinel-stack-md">
            <div v-for="n in 3" :key="n" class="sentinel-skeleton sentinel-skeleton--h16 sentinel-skeleton--w-full" />
          </div>

          <ul
            v-else-if="bookmarks.length && bookmarkView === 'list'"
            class="sentinel-panel__body sentinel-list-divider"
          >
            <li v-for="b in bookmarks" :key="b.id" class="sentinel-bookmark-item">
              <button
                type="button"
                class="sentinel-bookmark-item__line"
                @click="openBookmarkDrawer(b)"
              >
                <span class="sentinel-bookmark-item__type">
                  {{ t(`bookmarkType.${b.bookmark_type}`) }}
                </span>
                <span class="sentinel-bookmark-item__sep" aria-hidden="true">·</span>
                <span class="sentinel-bookmark-item__title">{{ b.title }}</span>
                <span class="sentinel-bookmark-item__sep" aria-hidden="true">·</span>
                <span class="sentinel-bookmark-item__wiki">{{ wikiLabel(b.wiki_url) }}</span>
                <template v-for="tag in b.tags.slice(0, 2)" :key="tag">
                  <span class="sentinel-bookmark-item__sep" aria-hidden="true">·</span>
                  <span class="sentinel-bookmark-item__tag">#{{ tag }}</span>
                </template>
                <span v-if="b.tags.length > 2" class="sentinel-bookmark-item__more-tags">
                  +{{ b.tags.length - 2 }}
                </span>
              </button>
              <CdxButton
                action="default"
                weight="normal"
                size="small"
                class="sentinel-bookmark-item__open"
                @click="openBookmarkDrawer(b)"
              >
                {{ t("common.open") }}
              </CdxButton>
            </li>
          </ul>

          <div
            v-else-if="bookmarks.length && bookmarkView === 'table'"
            class="sentinel-panel__body sentinel-bookmarks-table"
          >
            <CdxTable
              v-model:sort="bookmarkTableSort"
              :caption="t('dashboard.bookmarks')"
              hide-caption
              :columns="bookmarkTableColumns"
              :data="bookmarkTableRows"
              show-vertical-borders
            >
              <template #item-title="{ item }">
                <span class="sentinel-bookmark-item__title sentinel-bookmark-item__title--table">{{ item }}</span>
              </template>
              <template #item-type="{ item, row }">
                <CdxInfoChip
                  :status="bookmarkChipStatus(bookmarkById.get(String(row.id))?.bookmark_type ?? 'user')"
                >
                  {{ item }}
                </CdxInfoChip>
              </template>
              <template #item-actions="{ row }">
                <CdxButton
                  action="default"
                  weight="normal"
                  size="small"
                  class="sentinel-bookmark-item__open"
                  @click="openBookmarkById(String(row.id))"
                >
                  {{ t("common.open") }}
                </CdxButton>
              </template>
            </CdxTable>
          </div>

          <EmptyState
            v-else
            :codex-icon="cdxIconBookmarkOutline"
            :title="t('dashboard.noBookmarksTitle')"
            :description="emptyBookmarksDescription"
          >
            <template v-if="!searchQuery && !activeFilterLabel" #action>
              <CdxButton action="progressive" weight="primary" @click="showAddForm = true">
                {{ t("dashboard.addFirst") }}
              </CdxButton>
            </template>
          </EmptyState>
        </div>
      </div>

      <aside class="sentinel-sidebar-sticky">
        <div class="sentinel-panel">
          <div class="sentinel-panel__header sentinel-panel__header--wrap">
            <div class="sentinel-feed-meta">
              <h2 class="sentinel-font-semibold">{{ t("dashboard.recentEdits") }}</h2>
              <span class="sentinel-text-xs sentinel-text-muted">
                {{ t("dashboard.shown", { count: edits.length }) }}
              </span>
            </div>
            <CdxToggleButtonGroup v-model="feedFilterValue" :buttons="feedFilterButtons" />
          </div>
          <div v-if="loading" class="sentinel-panel__body sentinel-stack-md">
            <div v-for="n in 4" :key="n" class="sentinel-skeleton sentinel-skeleton--h24 sentinel-skeleton--w-full" />
          </div>
          <ul v-else-if="edits.length" class="sentinel-panel__body sentinel-feed-scroll sentinel-feed-list">
            <FeedEditCard
              v-for="edit in edits"
              :key="editKey(edit)"
              :edit="edit"
              :is-new="isNewEdit(edit)"
              @preview="openDiffPreview(edit)"
            />
          </ul>
          <EmptyState
            v-else
            :codex-icon="cdxIconTray"
            :title="t('dashboard.noEditsTitle')"
            :description="t('dashboard.noEditsDesc')"
          />
        </div>
      </aside>
    </section>

    <BookmarkDrawer
      :bookmark="drawerBookmark"
      :open="drawerOpen"
      :edits="edits"
      :owned-collections="ownedCollections"
      @close="closeBookmarkDrawer"
      @updated="onDrawerUpdated"
      @deleted="onDrawerDeleted"
      @preview-diff="openDiffPreview"
    />
    <DiffModal :edit="diffEdit" :open="diffOpen" @close="closeDiffPreview" />
  </div>
</template>