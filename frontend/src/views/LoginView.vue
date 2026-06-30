<script setup lang="ts">
import { useI18n } from "vue-i18n";

import logoUrl from "@/assets/logo.svg";
import { useAuthStore } from "@/stores/auth";

const { t } = useI18n();
const auth = useAuthStore();
</script>

<template>
  <div class="sentinel-page--center">
    <div class="sentinel-panel sentinel-w-full" style="max-width: 28rem; overflow: hidden">
      <div class="sentinel-login-hero">
        <img class="sentinel-login-hero__logo" :src="logoUrl" alt="Sentinel" width="48" height="48" />
        <h1>Sentinel</h1>
        <p>{{ t("login.tagline") }}</p>
      </div>
      <div class="sentinel-panel__body">
        <ul class="sentinel-feature-list">
          <li>
            <span class="sentinel-text-blue">✓</span>
            {{ t("login.featureWatch") }}
          </li>
          <li>
            <span class="sentinel-text-blue">✓</span>
            {{ t("login.featureFeed") }}
          </li>
          <li>
            <span class="sentinel-text-blue">✓</span>
            {{ t("login.featureOrganize") }}
          </li>
        </ul>
        <div class="sentinel-login-actions sentinel-stack-md">
          <CdxButton action="progressive" weight="primary" class="sentinel-w-full" @click="auth.login()">
            {{ t("login.loginButton") }}
          </CdxButton>
          <CdxMessage v-if="auth.error" type="error">
            {{ auth.error }}
          </CdxMessage>
          <p class="sentinel-text-xs sentinel-text-muted sentinel-text-center">
            {{ t("login.accessNote") }}
          </p>
          <p class="sentinel-text-xs sentinel-text-muted sentinel-text-center">
            {{ t("login.oauthPrivacy") }}
          </p>
        </div>
      </div>
    </div>
  </div>
</template>