import { defineStore } from "pinia";
import { ref } from "vue";

import { api, type User } from "@/api/client";
import { i18n, setAppLocale, type AppLocale } from "@/i18n";

export const useAuthStore = defineStore("auth", () => {
  const user = ref<User | null>(null);
  const loading = ref(false);
  const initialized = ref(false);
  const error = ref<string | null>(null);

  let initPromise: Promise<void> | null = null;

  async function fetchUser(): Promise<void> {
    loading.value = true;
    error.value = null;
    try {
      user.value = await api.me();
      if (user.value?.status === "active" && (user.value.locale === "en" || user.value.locale === "fa")) {
        setAppLocale(user.value.locale as AppLocale);
      }
    } catch (e) {
      user.value = null;
      error.value = e instanceof Error ? e.message : i18n.global.t("errors.authFailed");
    } finally {
      loading.value = false;
      initialized.value = true;
    }
  }

  async function ensureAuth(): Promise<void> {
    if (initialized.value) return;
    if (!initPromise) {
      initPromise = fetchUser().finally(() => {
        initPromise = null;
      });
    }
    await initPromise;
  }

  async function login() {
    const { authorization_url } = await api.oauthStart();
    window.location.href = authorization_url;
  }

  async function logout() {
    await api.logout();
    user.value = null;
    initialized.value = true;
  }

  return { user, loading, initialized, error, fetchUser, ensureAuth, login, logout };
});