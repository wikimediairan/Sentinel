<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";

import { api, type Bookmark, type Collection, type UserEdit } from "@/api/client";
import BookmarkNotes from "@/components/BookmarkNotes.vue";
import FeedEditCard from "@/components/FeedEditCard.vue";
import { editsForBookmark } from "@/utils/bookmarkEdits";
import { formatRelativeTime } from "@/utils/format";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{
  bookmark: Bookmark | null;
  open: boolean;
  edits: UserEdit[];
  ownedCollections: Collection[];
}>();

const emit = defineEmits<{
  close: [];
  updated: [];
  deleted: [];
  "preview-diff": [edit: UserEdit];
}>();

const toast = useToastStore();
const { t } = useI18n();
const tab = ref<"notes" | "activity" | "manage">("notes");
const tagInput = ref("");
const editingTags = ref(false);
const confirmingDelete = ref(false);
const saving = ref(false);

const bookmarkEdits = computed(() =>
  props.bookmark ? editsForBookmark(props.bookmark, props.edits) : [],
);

const collectionNames = computed(() => {
  if (!props.bookmark) return [];
  return props.ownedCollections
    .filter((c) => props.bookmark!.collection_ids.includes(c.id))
    .map((c) => c.name);
});

watch(
  () => props.bookmark?.id,
  () => {
    tab.value = "notes";
    editingTags.value = false;
    confirmingDelete.value = false;
    tagInput.value = props.bookmark?.tags.join(", ") ?? "";
  },
);

function onKeydown(event: KeyboardEvent) {
  if (event.key === "Escape" && props.open) emit("close");
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      document.addEventListener("keydown", onKeydown);
      tagInput.value = props.bookmark?.tags.join(", ") ?? "";
    } else {
      document.removeEventListener("keydown", onKeydown);
    }
  },
);

async function saveTags() {
  if (!props.bookmark) return;
  saving.value = true;
  try {
    const tags = tagInput.value
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    await api.updateBookmark(props.bookmark.id, { tags });
    editingTags.value = false;
    emit("updated");
    toast.success(t("drawer.tagsUpdated"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("drawer.tagsFailed"));
  } finally {
    saving.value = false;
  }
}

async function toggleCollection(collectionId: string) {
  if (!props.bookmark) return;
  saving.value = true;
  try {
    const current = new Set(props.bookmark.collection_ids);
    if (current.has(collectionId)) {
      current.delete(collectionId);
    } else {
      current.add(collectionId);
    }
    await api.updateBookmark(props.bookmark.id, { collection_ids: [...current] });
    emit("updated");
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("drawer.collectionsFailed"));
  } finally {
    saving.value = false;
  }
}

async function deleteBookmark() {
  if (!props.bookmark) return;
  if (!confirmingDelete.value) {
    confirmingDelete.value = true;
    return;
  }
  try {
    await api.deleteBookmark(props.bookmark.id);
    emit("deleted");
    emit("close");
    toast.success(t("drawer.removed"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("drawer.removeFailed"));
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open && bookmark"
      class="sentinel-drawer-backdrop"
      role="dialog"
      aria-modal="true"
      :aria-label="t('drawer.ariaLabel', { title: bookmark.title })"
      @click.self="emit('close')"
    >
      <aside class="sentinel-drawer" @click.stop>
        <div class="sentinel-drawer__header">
          <div class="sentinel-flex sentinel-flex--between sentinel-flex--start sentinel-gap-md">
            <div class="sentinel-flex--1">
              <CdxInfoChip :status="bookmark.bookmark_type === 'article' ? 'notice' : 'progressive'">
                {{ t(`bookmarkType.${bookmark.bookmark_type}`) }}
              </CdxInfoChip>
              <h2 class="sentinel-mt-sm sentinel-text-lg sentinel-font-semibold" style="line-height: 1.4">
                {{ bookmark.title }}
              </h2>
              <p class="sentinel-mt-sm sentinel-text-xs sentinel-text-muted">
                {{ t("drawer.added", { time: formatRelativeTime(bookmark.created_at) }) }}
              </p>
            </div>
            <CdxButton weight="quiet" :aria-label="t('common.close')" @click="emit('close')">
              ✕
            </CdxButton>
          </div>
          <a
            :href="bookmark.target_url"
            target="_blank"
            rel="noopener"
            class="sentinel-link sentinel-mt-md"
          >
            {{ t("drawer.openOnWiki") }}
          </a>
          <div v-if="bookmark.tags.length" class="sentinel-chip-row sentinel-mt-md">
            <span v-for="tag in bookmark.tags" :key="tag" class="sentinel-tag">#{{ tag }}</span>
          </div>
          <p v-if="collectionNames.length" class="sentinel-mt-sm sentinel-text-xs sentinel-text-muted">
            {{ t("drawer.collectionsLabel", { names: collectionNames.join(", ") }) }}
          </p>
        </div>

        <div class="sentinel-drawer__body">
          <CdxTabs v-model:active="tab" framed>
            <CdxTab name="notes" :label="t('common.notes')">
              <BookmarkNotes :bookmark="bookmark" embedded />
            </CdxTab>
            <CdxTab
              name="activity"
              :label="bookmarkEdits.length ? `${t('common.activity')} (${bookmarkEdits.length})` : t('common.activity')"
            >
              <p v-if="!bookmarkEdits.length" class="sentinel-text-sm sentinel-text-muted">
                {{ t("drawer.noActivity") }}
              </p>
              <ul v-else class="sentinel-stack-sm">
                <FeedEditCard
                  v-for="edit in bookmarkEdits"
                  :key="`${edit.wiki_url}-${edit.revid}`"
                  :edit="edit"
                  @preview="emit('preview-diff', edit)"
                />
              </ul>
            </CdxTab>
            <CdxTab name="manage" :label="t('common.manage')">
              <div class="sentinel-stack-lg">
                <div>
                  <CdxField :label="t('common.tags')">
                    <template v-if="editingTags">
                      <CdxTextInput
                        v-model="tagInput"
                        :placeholder="t('drawer.tagsPlaceholder')"
                        @keydown.enter.prevent="saveTags"
                      />
                      <div class="sentinel-flex sentinel-gap-sm sentinel-mt-sm">
                        <CdxButton action="progressive" weight="primary" size="small" :disabled="saving" @click="saveTags">
                          {{ t("common.save") }}
                        </CdxButton>
                        <CdxButton weight="quiet" size="small" @click="editingTags = false">
                          {{ t("common.cancel") }}
                        </CdxButton>
                      </div>
                    </template>
                    <CdxButton v-else size="small" @click="editingTags = true">
                      {{ t("drawer.editTags") }}
                    </CdxButton>
                  </CdxField>
                </div>

                <div v-if="ownedCollections.length">
                  <p class="sentinel-text-xs sentinel-font-medium sentinel-text-muted sentinel-mb-sm">
                    {{ t("common.collections") }}
                  </p>
                  <div class="sentinel-flex sentinel-flex--wrap sentinel-gap-sm">
                    <label
                      v-for="c in ownedCollections"
                      :key="c.id"
                      class="sentinel-checkbox-card"
                      :class="{ 'sentinel-checkbox-card--selected': bookmark.collection_ids.includes(c.id) }"
                      @click.prevent="!saving && toggleCollection(c.id)"
                    >
                      <CdxCheckbox
                        :model-value="bookmark.collection_ids.includes(c.id)"
                        :disabled="saving"
                        inline
                      />
                      {{ c.name }}
                    </label>
                  </div>
                </div>
              </div>
            </CdxTab>
          </CdxTabs>
        </div>

        <div class="sentinel-drawer__footer">
          <template v-if="confirmingDelete">
            <CdxButton action="destructive" weight="primary" @click="deleteBookmark">
              {{ t("drawer.confirmDelete") }}
            </CdxButton>
            <CdxButton weight="quiet" @click="confirmingDelete = false">
              {{ t("common.cancel") }}
            </CdxButton>
          </template>
          <CdxButton v-else action="destructive" weight="quiet" @click="deleteBookmark">
            {{ t("drawer.deleteBookmark") }}
          </CdxButton>
          <CdxButton weight="quiet" class="sentinel-ms-auto" @click="emit('close')">
            {{ t("common.close") }}
          </CdxButton>
        </div>
      </aside>
    </div>
  </Teleport>
</template>