<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useI18n } from "vue-i18n";

import { api, type PendingStatus } from "@/api/client";
import { useAuthStore } from "@/stores/auth";
import { useToastStore } from "@/stores/toast";

const auth = useAuthStore();
const router = useRouter();
const toast = useToastStore();
const { t } = useI18n();
const checking = ref(false);
const queue = ref<PendingStatus | null>(null);

let pollTimer: ReturnType<typeof setInterval> | undefined;

async function loadQueue() {
  try {
    queue.value = await api.pendingStatus();
  } catch {
    queue.value = null;
  }
}

async function checkStatus() {
  checking.value = true;
  try {
    await Promise.all([auth.fetchUser(), loadQueue()]);
    if (auth.user?.status === "active") {
      toast.success(t("pending.approved"));
      await router.push("/");
    } else if (auth.user?.status === "rejected") {
      toast.error(t("pending.rejected"));
      await auth.logout();
      await router.push("/login");
    }
  } finally {
    checking.value = false;
  }
}

onMounted(() => {
  checkStatus();
  pollTimer = setInterval(checkStatus, 30_000);
});

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer);
});

async function logout() {
  await auth.logout();
  await router.push("/login");
}
</script>

<template>
  <div class="sentinel-page sentinel-page--narrow">
    <div class="sentinel-panel sentinel-overflow-hidden">
      <div class="sentinel-panel__body sentinel-text-center">
        <div class="sentinel-status-icon sentinel-status-icon--success" aria-hidden="true">✓</div>
        <h1 class="sentinel-text-xl sentinel-font-bold">{{ t("pending.title") }}</h1>
        <p v-if="auth.user" class="sentinel-mt-sm sentinel-text-lg sentinel-font-medium sentinel-text-blue">
          {{ t("pending.welcome", { name: auth.user.username }) }}
        </p>
        <p class="sentinel-mt-md sentinel-text-sm sentinel-text-muted" style="line-height: 1.6">
          {{ t("pending.body") }}
        </p>
        <CdxMessage
          v-if="queue?.queue_position && queue.pending_count > 1"
          type="notice"
          class="sentinel-mt-md"
        >
          {{
            t("pending.queuePosition", {
              position: queue.queue_position,
              count: queue.pending_count,
            })
          }}
        </CdxMessage>

        <ul class="sentinel-mt-lg sentinel-stack-sm sentinel-text-sm sentinel-text-muted sentinel-text-start">
          <li class="sentinel-flex sentinel-gap-sm">
            <span class="sentinel-text-teal">•</span>
            {{ t("pending.bulletReview") }}
          </li>
          <li class="sentinel-flex sentinel-gap-sm">
            <span class="sentinel-text-teal">•</span>
            {{ t("pending.bulletPoll") }}
          </li>
          <li class="sentinel-flex sentinel-gap-sm">
            <span class="sentinel-text-teal">•</span>
            {{ t("pending.bulletRedirect") }}
          </li>
        </ul>

        <div class="sentinel-mt-xl sentinel-flex sentinel-flex--wrap sentinel-flex--center sentinel-gap-md">
          <CdxButton action="progressive" weight="primary" :disabled="checking" @click="checkStatus">
            {{ checking ? t("common.checking") : t("pending.checkStatus") }}
          </CdxButton>
          <CdxButton weight="quiet" @click="logout">
            {{ t("nav.logout") }}
          </CdxButton>
        </div>
      </div>
    </div>
  </div>
</template>