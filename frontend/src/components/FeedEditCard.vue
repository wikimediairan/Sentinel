<script setup lang="ts">
import { cdxIconArticle, cdxIconUserAvatarOutline } from "@wikimedia/codex-icons";
import { useI18n } from "vue-i18n";

import type { UserEdit } from "@/api/client";
import { formatRelativeTime, formatSizeChange } from "@/utils/format";

const { t } = useI18n();

defineProps<{
  edit: UserEdit;
  isNew?: boolean;
}>();

const emit = defineEmits<{ preview: [] }>();

const sizeLabel = (edit: UserEdit) => formatSizeChange(edit.sizechange);
</script>

<template>
  <li
    class="sentinel-list-item"
    :class="{ 'sentinel-list-item--active sentinel-list-item--new': isNew }"
  >
    <div class="sentinel-flex sentinel-flex--between sentinel-flex--start sentinel-gap-md">
      <div class="sentinel-flex--1">
        <div class="sentinel-chip-row">
          <CdxInfoChip :status="edit.source === 'article' ? 'notice' : 'progressive'">
            <CdxIcon
              :icon="edit.source === 'article' ? cdxIconArticle : cdxIconUserAvatarOutline"
              size="x-small"
            />
            {{ edit.source === "article" ? t("feed.article") : t("feed.user") }}
          </CdxInfoChip>
          <CdxInfoChip v-if="isNew" status="warning">
            {{ t("common.new") }}
          </CdxInfoChip>
        </div>
        <p class="sentinel-mt-sm sentinel-font-medium" style="line-height: 1.5">
          <span class="sentinel-text-muted">{{ edit.username }}</span>
          <span class="sentinel-text-muted" aria-hidden="true"> · </span>
          <span>{{ edit.title }}</span>
        </p>
        <p class="sentinel-mt-sm sentinel-text-xs sentinel-text-muted" :title="edit.timestamp">
          {{ formatRelativeTime(edit.timestamp) }}
        </p>
        <p
          v-if="edit.comment"
          class="sentinel-mt-sm sentinel-text-sm sentinel-text-muted sentinel-line-clamp-2"
          style="line-height: 1.45"
        >
          {{ edit.comment }}
        </p>
        <p v-else class="sentinel-mt-sm sentinel-text-sm sentinel-italic sentinel-text-muted">
          {{ t("common.noSummary") }}
        </p>
      </div>
      <span
        v-if="sizeLabel(edit)"
        class="sentinel-flex--shrink-0"
        :class="(edit.sizechange ?? 0) >= 0 ? 'sentinel-size-positive' : 'sentinel-size-negative'"
      >
        {{ sizeLabel(edit) }}
      </span>
    </div>
    <div class="sentinel-mt-md sentinel-flex sentinel-flex--wrap sentinel-gap-md">
      <CdxButton weight="quiet" size="small" @click="emit('preview')">
        {{ t("feed.previewDiff") }}
      </CdxButton>
      <a :href="edit.diff_url" target="_blank" rel="noopener" class="sentinel-link">
        {{ t("feed.openOnWiki") }}
      </a>
    </div>
  </li>
</template>