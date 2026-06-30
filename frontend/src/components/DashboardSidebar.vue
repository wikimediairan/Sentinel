<script setup lang="ts">
import { cdxIconBookmarkList, cdxIconTag } from "@wikimedia/codex-icons";
import { computed, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";

import { api, type Bookmark, type Collection } from "@/api/client";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{
  selectedCollectionId?: string | null;
  selectedTag?: string | null;
}>();

const emit = defineEmits<{
  refresh: [];
  selectCollection: [id: string | null];
  selectTag: [tag: string | null];
}>();

const collections = ref<Collection[]>([]);
const allBookmarks = ref<Bookmark[]>([]);
const newName = ref("");
const newDescription = ref("");
const newShared = ref(false);
const showCreateForm = ref(false);
const submitting = ref(false);
const confirmingDeleteId = ref<string | null>(null);

const toast = useToastStore();
const { t } = useI18n();

const tagCounts = computed(() => {
  const counts = new Map<string, number>();
  for (const bookmark of allBookmarks.value) {
    for (const tag of bookmark.tags) {
      counts.set(tag, (counts.get(tag) ?? 0) + 1);
    }
  }
  return [...counts.entries()].sort(([a], [b]) => a.localeCompare(b));
});

async function loadCollections() {
  collections.value = await api.listCollections();
}

async function loadAllBookmarks() {
  allBookmarks.value = await api.listBookmarks();
}

async function load() {
  await Promise.all([loadCollections(), loadAllBookmarks()]);
}

async function createCollection() {
  submitting.value = true;
  try {
    await api.createCollection({
      name: newName.value,
      description: newDescription.value,
      is_shared: newShared.value,
    });
    newName.value = "";
    newDescription.value = "";
    newShared.value = false;
    showCreateForm.value = false;
    await load();
    emit("refresh");
    toast.success(t("sidebar.collectionCreated"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("sidebar.createFailed"));
  } finally {
    submitting.value = false;
  }
}

async function removeCollection(id: string) {
  if (confirmingDeleteId.value !== id) {
    confirmingDeleteId.value = id;
    return;
  }
  try {
    await api.deleteCollection(id);
    if (props.selectedCollectionId === id) {
      emit("selectCollection", null);
    }
    confirmingDeleteId.value = null;
    await load();
    emit("refresh");
    toast.success(t("sidebar.collectionDeleted"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("sidebar.deleteFailed"));
  }
}

function selectCollection(id: string | null) {
  confirmingDeleteId.value = null;
  emit("selectCollection", props.selectedCollectionId === id ? null : id);
}

function selectTag(tag: string | null) {
  emit("selectTag", props.selectedTag === tag ? null : tag);
}

onMounted(load);

defineExpose({ load });
</script>

<template>
  <div class="sentinel-panel">
    <div class="sentinel-panel__header">
      <h2 class="sentinel-font-semibold sentinel-filter-btn__label">
        <CdxIcon :icon="cdxIconBookmarkList" size="small" />
        {{ t("sidebar.filters") }}
      </h2>
    </div>

    <div class="sentinel-section-divider">
      <div class="sentinel-flex sentinel-flex--between sentinel-mb-sm">
        <h3 class="sentinel-text-xs sentinel-font-medium sentinel-uppercase sentinel-text-muted">
          {{ t("sidebar.collections") }}
        </h3>
        <CdxButton weight="quiet" size="small" @click="showCreateForm = !showCreateForm">
          {{ showCreateForm ? t("common.cancel") : t("sidebar.new") }}
        </CdxButton>
      </div>

      <form v-if="showCreateForm" class="sentinel-stack-sm sentinel-mb-sm" @submit.prevent="createCollection">
        <CdxField>
          <CdxTextInput v-model="newName" :placeholder="t('sidebar.collectionName')" required />
        </CdxField>
        <CdxField optional>
          <CdxTextInput v-model="newDescription" :placeholder="t('sidebar.descriptionOptional')" />
        </CdxField>
        <CdxCheckbox v-model="newShared">
          {{ t("sidebar.sharedWithAll") }}
        </CdxCheckbox>
        <CdxButton action="progressive" weight="primary" class="sentinel-w-full" type="submit" :disabled="submitting">
          {{ submitting ? t("common.creating") : t("sidebar.create") }}
        </CdxButton>
      </form>

      <ul class="sentinel-stack-xs">
        <li>
          <button
            type="button"
            class="sentinel-filter-btn"
            :class="{ 'sentinel-filter-btn--active': selectedCollectionId == null }"
            @click="selectCollection(null)"
          >
            <span class="sentinel-filter-btn__label">{{ t("sidebar.allBookmarks") }}</span>
            <span class="sentinel-filter-btn__count">{{ allBookmarks.length }}</span>
          </button>
        </li>
        <li
          v-for="c in collections"
          :key="c.id"
          class="sentinel-filter-row"
          :class="{ 'sentinel-filter-row--active': selectedCollectionId === c.id }"
        >
          <button type="button" class="sentinel-filter-btn sentinel-flex--1" @click="selectCollection(c.id)">
            <span class="sentinel-filter-btn__label">
              <span :class="selectedCollectionId === c.id ? 'sentinel-text-blue sentinel-font-medium' : ''">
                {{ c.name }}
              </span>
              <CdxInfoChip v-if="c.is_shared" status="success">
                {{ t("common.shared") }}
              </CdxInfoChip>
            </span>
            <span class="sentinel-filter-btn__count">{{ c.bookmark_count }}</span>
          </button>
          <template v-if="c.is_owner">
            <CdxButton
              v-if="confirmingDeleteId === c.id"
              action="destructive"
              weight="primary"
              size="small"
              @click.stop="removeCollection(c.id)"
            >
              {{ t("common.confirm") }}
            </CdxButton>
            <CdxButton
              v-else
              action="destructive"
              weight="quiet"
              size="small"
              @click.stop="removeCollection(c.id)"
            >
              {{ t("common.delete") }}
            </CdxButton>
          </template>
        </li>
      </ul>
    </div>

    <div class="sentinel-panel__body">
      <h3 class="sentinel-mb-sm sentinel-text-xs sentinel-font-medium sentinel-uppercase sentinel-text-muted">
        <CdxIcon :icon="cdxIconTag" size="x-small" />
        {{ t("sidebar.tags") }}
      </h3>
      <ul v-if="tagCounts.length" class="sentinel-flex sentinel-flex--wrap sentinel-gap-sm">
        <li v-for="[tag, count] in tagCounts" :key="tag">
          <button
            type="button"
            class="sentinel-tag-btn"
            :class="{ 'sentinel-tag-btn--active': selectedTag === tag }"
            @click="selectTag(tag)"
          >
            #{{ tag }}
            <span class="sentinel-tag-btn__count">{{ count }}</span>
          </button>
        </li>
      </ul>
      <p v-else class="sentinel-text-xs sentinel-text-muted">{{ t("sidebar.noTags") }}</p>
      <CdxButton
        v-if="selectedTag"
        weight="quiet"
        size="small"
        class="sentinel-mt-sm"
        @click="selectTag(null)"
      >
        {{ t("sidebar.clearTagFilter") }}
      </CdxButton>
    </div>
  </div>
</template>