<script setup lang="ts">
import { cdxIconAppearance, cdxIconMoon } from "@wikimedia/codex-icons";
import { useI18n } from "vue-i18n";
import { RouterLink, RouterView, useRoute, useRouter } from "vue-router";

import AppFooter from "@/components/AppFooter.vue";
import logoUrl from "@/assets/logo.svg";
import { useAuthStore } from "@/stores/auth";
import { bindCodexToast } from "@/stores/toast";
import { isDark, toggleDark } from "@/theme";

const { t } = useI18n();
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

bindCodexToast();

async function logout() {
  await auth.logout();
  await router.push({ name: "login" });
}

function navClass(path: string): string {
  const active = route.path === path;
  return active ? "sentinel-nav__link sentinel-nav__link--active" : "sentinel-nav__link";
}
</script>

<template>
  <div class="sentinel-layout">
    <header class="sentinel-layout__header">
      <div class="sentinel-layout__header-inner">
        <RouterLink to="/" class="sentinel-layout__brand">
          <img class="sentinel-layout__logo" :src="logoUrl" alt="" width="32" height="32" />
          <span class="sentinel-layout__title">Sentinel</span>
        </RouterLink>
        <nav class="sentinel-layout__nav">
          <RouterLink
            v-if="auth.user?.status === 'active'"
            to="/"
            :class="navClass('/')"
          >
            {{ t("nav.dashboard") }}
          </RouterLink>
          <RouterLink
            v-if="auth.user?.status === 'active'"
            to="/settings"
            :class="navClass('/settings')"
          >
            {{ t("nav.settings") }}
          </RouterLink>
          <RouterLink
            v-if="auth.user?.role === 'admin'"
            to="/admin"
            :class="navClass('/admin')"
          >
            {{ t("nav.admin") }}
          </RouterLink>
          <CdxButton
            weight="quiet"
            size="small"
            :aria-label="isDark ? t('nav.switchToLight') : t('nav.switchToDark')"
            @click="toggleDark"
          >
            <CdxIcon :icon="isDark ? cdxIconAppearance : cdxIconMoon" size="small" />
          </CdxButton>
          <span v-if="auth.user" class="sentinel-user-chip">
            {{ auth.user.username }}
          </span>
          <CdxButton
            v-if="auth.user"
            action="destructive"
            weight="quiet"
            size="small"
            @click="logout"
          >
            {{ t("nav.logout") }}
          </CdxButton>
        </nav>
      </div>
    </header>
    <main class="sentinel-layout__main">
      <RouterView />
    </main>
    <AppFooter />
    <CdxToastContainer />
  </div>
</template>