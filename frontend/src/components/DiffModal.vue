<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";

import { api, type DiffPreview, type UserEdit } from "@/api/client";
import { formatRelativeTime } from "@/utils/format";

const props = defineProps<{
  edit: UserEdit | null;
  open: boolean;
}>();

const emit = defineEmits<{ close: []; "update:open": [value: boolean] }>();
const { t } = useI18n();

const loading = ref(false);
const error = ref<string | null>(null);
const preview = ref<DiffPreview | null>(null);

const dialogOpen = computed({
  get: () => props.open,
  set: (value: boolean) => {
    if (!value) emit("close");
    emit("update:open", value);
  },
});

const dialogTitle = computed(() => props.edit?.title ?? t("diff.editDiff"));

const dialogSubtitle = computed(() => {
  if (!props.edit) return "";
  let sub = `${props.edit.username} · ${formatRelativeTime(props.edit.timestamp)}`;
  if (props.edit.comment) sub += ` · ${props.edit.comment}`;
  return sub;
});

function diffSrcdoc(html: string): string {
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
    body { font-family: system-ui, sans-serif; font-size: 13px; margin: 8px; color: #134252; }
    table.diff { width: 100%; border-collapse: collapse; }
    td { vertical-align: top; padding: 2px 4px; }
    .diff-deletedline, .diff-side-deleted { background: #fde8e8; }
    .diff-addedline, .diff-side-added { background: #e8f5e8; }
    .diffchange { color: #c01547; font-weight: 600; }
  </style></head><body>${html}</body></html>`;
}

async function loadDiff() {
  if (!props.edit) return;
  loading.value = true;
  error.value = null;
  preview.value = null;
  try {
    preview.value = await api.getDiff(
      props.edit.revid,
      props.edit.wiki_url,
      props.edit.parent_revid,
    );
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("diff.failed");
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.open, props.edit?.revid] as const,
  ([open]) => {
    if (open && props.edit) loadDiff();
  },
);

function openOnWiki() {
  if (props.edit) window.open(props.edit.diff_url, "_blank", "noopener");
}
</script>

<template>
  <CdxDialog
    v-if="edit"
    v-model:open="dialogOpen"
    :title="dialogTitle"
    :subtitle="dialogSubtitle"
    use-close-button
    :close-button-label="t('common.close')"
    :primary-action="{ label: t('diff.openOnWiki'), actionType: 'progressive' }"
    :default-action="{ label: t('common.close') }"
    @primary="openOnWiki"
    @default="emit('close')"
  >
    <CdxProgressIndicator v-if="loading" />
    <CdxMessage v-else-if="error" type="error">{{ error }}</CdxMessage>
    <iframe
      v-else-if="preview?.diff_html"
      class="sentinel-diff-frame"
      sandbox=""
      :srcdoc="diffSrcdoc(preview.diff_html)"
      :title="t('diff.editDiff')"
    />
    <p v-else class="sentinel-text-sm sentinel-text-muted">{{ t("diff.noContent") }}</p>
  </CdxDialog>
</template>