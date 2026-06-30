<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";

import { api, type AuditLog, type Note, type User } from "@/api/client";
import EmptyState from "@/components/EmptyState.vue";
import { useToastStore } from "@/stores/toast";
import { formatRelativeTime } from "@/utils/format";

type Tab = "pending" | "users" | "notes" | "audit";

const tab = ref<Tab>("pending");
const pending = ref<User[]>([]);
const users = ref<User[]>([]);
const flagged = ref<Note[]>([]);
const audit = ref<AuditLog[]>([]);
const loading = ref(false);
const rejectingId = ref<string | null>(null);
const rejectReason = ref("");
const suspendingId = ref<string | null>(null);
const suspendReason = ref("");

const toast = useToastStore();
const { t } = useI18n();

const pendingCount = computed(() => pending.value.length);
const flaggedCount = computed(() => flagged.value.length);

const pendingTabLabel = computed(() =>
  pendingCount.value ? `${t("admin.pending")} (${pendingCount.value})` : t("admin.pending"),
);
const flaggedTabLabel = computed(() =>
  flaggedCount.value ? `${t("admin.flaggedNotes")} (${flaggedCount.value})` : t("admin.flaggedNotes"),
);

async function loadPending() {
  pending.value = await api.pendingUsers();
}

async function loadUsers() {
  users.value = await api.listUsers();
}

async function loadFlagged() {
  flagged.value = await api.flaggedNotes();
}

async function loadAudit() {
  audit.value = await api.auditLogs(100);
}

async function loadTab() {
  loading.value = true;
  try {
    if (tab.value === "pending") await loadPending();
    else if (tab.value === "users") await loadUsers();
    else if (tab.value === "notes") await loadFlagged();
    else await loadAudit();
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.loadFailed"));
  } finally {
    loading.value = false;
  }
}

async function refreshCounts() {
  try {
    await Promise.all([loadPending(), loadFlagged()]);
  } catch {
    /* sidebar badges are best-effort */
  }
}

async function approve(id: string) {
  try {
    await api.approveUser(id);
    await loadTab();
    await refreshCounts();
    toast.success(t("admin.userApproved"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.approveFailed"));
  }
}

function startReject(id: string) {
  rejectingId.value = id;
  rejectReason.value = "";
}

function cancelReject() {
  rejectingId.value = null;
  rejectReason.value = "";
}

async function confirmReject(id: string) {
  try {
    await api.rejectUser(id, rejectReason.value);
    rejectingId.value = null;
    rejectReason.value = "";
    await loadTab();
    await refreshCounts();
    toast.success(t("admin.userRejected"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.rejectFailed"));
  }
}

function startSuspend(id: string) {
  suspendingId.value = id;
  suspendReason.value = "";
}

function cancelSuspend() {
  suspendingId.value = null;
  suspendReason.value = "";
}

async function confirmSuspend(id: string) {
  try {
    await api.suspendUser(id, suspendReason.value);
    suspendingId.value = null;
    suspendReason.value = "";
    await loadTab();
    toast.success(t("admin.userSuspended"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.suspendFailed"));
  }
}

async function reinstate(id: string) {
  try {
    await api.reinstateUser(id);
    await loadTab();
    toast.success(t("admin.userReinstated"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.reinstateFailed"));
  }
}

async function restoreNote(id: string) {
  try {
    await api.restoreNote(id);
    await loadTab();
    await refreshCounts();
    toast.success(t("admin.noteRestored"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.restoreFailed"));
  }
}

async function removeNote(id: string) {
  try {
    await api.removeNote(id);
    await loadTab();
    await refreshCounts();
    toast.success(t("admin.noteRemoved"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("admin.removeFailed"));
  }
}

function actionLabel(action: string): string {
  return t(`admin.audit.${action}`);
}

onMounted(async () => {
  await refreshCounts();
  await loadTab();
});

watch(tab, loadTab);
</script>

<template>
  <div class="sentinel-page">
    <div>
      <h1 class="sentinel-page-header__title">{{ t("admin.title") }}</h1>
      <p class="sentinel-page-header__subtitle">{{ t("admin.subtitle") }}</p>
    </div>

    <CdxTabs v-model:active="tab" framed>
      <CdxTab name="pending" :label="pendingTabLabel">
        <CdxProgressIndicator v-if="loading" />
        <ul v-else-if="pending.length" class="sentinel-stack-md">
          <li v-for="user in pending" :key="user.id" class="sentinel-panel">
            <div class="sentinel-panel__body">
              <div class="sentinel-flex sentinel-flex--wrap sentinel-flex--between sentinel-flex--start sentinel-gap-lg">
                <div>
                  <div class="sentinel-font-semibold">{{ user.username }}</div>
                  <div class="sentinel-mt-sm sentinel-text-sm sentinel-text-muted">
                    {{ t("admin.registered", { time: formatRelativeTime(user.created_at) }) }}
                  </div>
                </div>
                <div v-if="rejectingId !== user.id" class="sentinel-flex sentinel-gap-sm">
                  <CdxButton action="progressive" weight="primary" @click="approve(user.id)">
                    {{ t("admin.approve") }}
                  </CdxButton>
                  <CdxButton action="destructive" weight="primary" @click="startReject(user.id)">
                    {{ t("admin.reject") }}
                  </CdxButton>
                </div>
              </div>
              <div v-if="rejectingId === user.id" class="sentinel-stack-md sentinel-border-top">
                <CdxField optional>
                  <CdxTextInput v-model="rejectReason" :placeholder="t('admin.rejectPlaceholder')" />
                </CdxField>
                <div class="sentinel-flex sentinel-gap-sm">
                  <CdxButton action="destructive" weight="primary" @click="confirmReject(user.id)">
                    {{ t("admin.confirmReject") }}
                  </CdxButton>
                  <CdxButton weight="quiet" @click="cancelReject">{{ t("common.cancel") }}</CdxButton>
                </div>
              </div>
            </div>
          </li>
        </ul>
        <div v-else class="sentinel-panel">
          <EmptyState icon="✅" :title="t('admin.allCaughtUp')" :description="t('admin.noPending')" />
        </div>
      </CdxTab>

      <CdxTab name="users" :label="t('admin.users')">
        <CdxProgressIndicator v-if="loading" />
        <ul v-else-if="users.length" class="sentinel-stack-md">
          <li v-for="user in users" :key="user.id" class="sentinel-panel">
            <div class="sentinel-panel__body">
              <div class="sentinel-flex sentinel-flex--wrap sentinel-flex--between sentinel-flex--start sentinel-gap-lg">
                <div>
                  <div class="sentinel-flex sentinel-gap-sm sentinel-flex--center">
                    <span class="sentinel-font-semibold">{{ user.username }}</span>
                    <CdxInfoChip :status="user.status === 'active' ? 'success' : 'error'">
                      {{ user.status }}
                    </CdxInfoChip>
                  </div>
                  <div class="sentinel-mt-sm sentinel-text-sm sentinel-text-muted">
                    {{ t("admin.joined", { time: formatRelativeTime(user.created_at) }) }}
                  </div>
                </div>
                <div v-if="user.status === 'active' && suspendingId !== user.id">
                  <CdxButton action="destructive" weight="primary" @click="startSuspend(user.id)">
                    {{ t("admin.suspend") }}
                  </CdxButton>
                </div>
                <div v-else-if="user.status === 'suspended'">
                  <CdxButton action="progressive" weight="primary" @click="reinstate(user.id)">
                    {{ t("admin.reinstate") }}
                  </CdxButton>
                </div>
              </div>
              <div v-if="suspendingId === user.id" class="sentinel-stack-md sentinel-border-top">
                <CdxField optional>
                  <CdxTextInput v-model="suspendReason" :placeholder="t('admin.suspendPlaceholder')" />
                </CdxField>
                <div class="sentinel-flex sentinel-gap-sm">
                  <CdxButton action="destructive" weight="primary" @click="confirmSuspend(user.id)">
                    {{ t("admin.confirmSuspend") }}
                  </CdxButton>
                  <CdxButton weight="quiet" @click="cancelSuspend">{{ t("common.cancel") }}</CdxButton>
                </div>
              </div>
            </div>
          </li>
        </ul>
        <div v-else class="sentinel-panel">
          <EmptyState icon="👥" :title="t('admin.noUsers')" :description="t('admin.noUsersDesc')" />
        </div>
      </CdxTab>

      <CdxTab name="notes" :label="flaggedTabLabel">
        <CdxProgressIndicator v-if="loading" />
        <ul v-else-if="flagged.length" class="sentinel-stack-md">
          <li v-for="note in flagged" :key="note.id" class="sentinel-panel">
            <div class="sentinel-panel__body sentinel-stack-md">
              <p class="sentinel-text-sm">{{ note.content }}</p>
              <p class="sentinel-text-xs sentinel-text-muted">
                {{ note.author_username }} · {{ note.target_type }} {{ note.target_id }} ·
                {{ formatRelativeTime(note.updated_at) }}
              </p>
              <div class="sentinel-flex sentinel-gap-sm">
                <CdxButton action="progressive" weight="primary" size="small" @click="restoreNote(note.id)">
                  {{ t("admin.restore") }}
                </CdxButton>
                <CdxButton action="destructive" weight="primary" size="small" @click="removeNote(note.id)">
                  {{ t("admin.remove") }}
                </CdxButton>
              </div>
            </div>
          </li>
        </ul>
        <div v-else class="sentinel-panel">
          <EmptyState icon="📝" :title="t('admin.noFlagged')" :description="t('admin.noFlaggedDesc')" />
        </div>
      </CdxTab>

      <CdxTab name="audit" :label="t('admin.auditLog')">
        <CdxProgressIndicator v-if="loading" />
        <ul v-else-if="audit.length" class="sentinel-panel sentinel-audit-list">
          <li v-for="entry in audit" :key="entry.id" class="sentinel-panel__body">
            <div class="sentinel-flex sentinel-flex--wrap sentinel-flex--between sentinel-gap-sm">
              <span class="sentinel-text-sm sentinel-font-medium">{{ actionLabel(entry.action) }}</span>
              <span class="sentinel-text-xs sentinel-text-muted">{{ formatRelativeTime(entry.created_at) }}</span>
            </div>
            <p class="sentinel-mt-sm sentinel-text-xs sentinel-text-muted">
              {{ entry.admin_username }} · {{ entry.target_type }} {{ entry.target_id }}
            </p>
          </li>
        </ul>
        <div v-else class="sentinel-panel">
          <EmptyState icon="📋" :title="t('admin.noAudit')" :description="t('admin.noAuditDesc')" />
        </div>
      </CdxTab>
    </CdxTabs>
  </div>
</template>