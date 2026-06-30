<script setup lang="ts">
import { useRouter } from "vue-router";
import { useI18n } from "vue-i18n";

import { useAuthStore } from "@/stores/auth";

const auth = useAuthStore();
const router = useRouter();
const { t } = useI18n();

async function logout() {
  await auth.logout();
  await router.push("/login");
}
</script>

<template>
  <div class="sentinel-page sentinel-page--narrow">
    <div class="sentinel-panel sentinel-overflow-hidden">
      <div class="sentinel-panel__body sentinel-text-center">
        <div class="sentinel-status-icon sentinel-status-icon--error" aria-hidden="true">!</div>
        <h1 class="sentinel-text-xl sentinel-font-bold">{{ t("suspended.title") }}</h1>
        <p v-if="auth.user" class="sentinel-mt-sm sentinel-text-lg sentinel-font-medium sentinel-text-muted">
          {{ auth.user.username }}
        </p>
        <p class="sentinel-mt-md sentinel-text-sm sentinel-text-muted" style="line-height: 1.6">
          {{ t("suspended.body") }}
        </p>
        <CdxButton weight="quiet" class="sentinel-mt-xl" @click="logout">
          {{ t("nav.logout") }}
        </CdxButton>
      </div>
    </div>
  </div>
</template>