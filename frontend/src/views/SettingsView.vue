<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";

import { api, type WikiOption } from "@/api/client";
import { availableLocales, currentLocale, localeLabel, setAppLocale, type AppLocale } from "@/i18n";
import { useAuthStore } from "@/stores/auth";
import { useToastStore } from "@/stores/toast";

const auth = useAuthStore();
const toast = useToastStore();
const { t } = useI18n();

const locale = ref<AppLocale>(currentLocale());
const wikiUrl = ref("");
const supportedWikis = ref<WikiOption[]>([]);
const loading = ref(true);
const saving = ref(false);

const localeOptions = computed(() =>
  availableLocales.map((code) => ({
    label: localeLabel(code),
    value: code,
  })),
);

const wikiOptions = computed(() =>
  supportedWikis.value.map((wiki) => ({
    label: `${wiki.label} (${wiki.url.replace("https://", "")})`,
    value: wiki.url,
  })),
);

async function persistLocale() {
  setAppLocale(locale.value);
  if (auth.user?.status !== "active") return;
  try {
    await api.updateSettings({ locale: locale.value });
    if (auth.user) auth.user.locale = locale.value;
  } catch {
    // Locale still applied locally; server sync can retry on next save
  }
}

async function load() {
  loading.value = true;
  try {
    const settings = await api.getSettings();
    wikiUrl.value = settings.wiki_url;
    supportedWikis.value = settings.supported_wikis;
    if (availableLocales.includes(settings.locale)) {
      locale.value = settings.locale;
      setAppLocale(settings.locale);
    }
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("settings.loadFailed"));
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    const updated = await api.updateSettings({ wiki_url: wikiUrl.value, locale: locale.value });
    wikiUrl.value = updated.wiki_url;
    if (auth.user) {
      auth.user.wiki_url = updated.wiki_url;
      auth.user.locale = updated.locale;
    }
    toast.success(t("settings.saved"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("settings.saveFailed"));
  } finally {
    saving.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="sentinel-page sentinel-page--narrow">
    <div>
      <h1 class="sentinel-page-header__title">{{ t("settings.title") }}</h1>
      <p class="sentinel-page-header__subtitle">{{ t("settings.subtitle") }}</p>
    </div>

    <div v-if="loading" class="sentinel-panel">
      <div class="sentinel-panel__body sentinel-stack-md">
        <div class="sentinel-skeleton sentinel-skeleton--h10 sentinel-skeleton--w-full" />
        <div class="sentinel-skeleton sentinel-skeleton--h10 sentinel-skeleton--w-full" />
      </div>
    </div>

    <template v-else>
      <div class="sentinel-panel">
        <div class="sentinel-panel__header">
          <h2 class="sentinel-font-semibold">{{ t("settings.language") }}</h2>
        </div>
        <div class="sentinel-panel__body sentinel-stack-md">
          <p class="sentinel-text-sm sentinel-text-muted">{{ t("settings.languageHint") }}</p>
          <CdxField :label="t('settings.language')">
            <CdxSelect
              v-model:selected="locale"
              :menu-items="localeOptions"
              @update:selected="persistLocale"
            />
          </CdxField>
        </div>
      </div>

      <form class="sentinel-panel" @submit.prevent="save">
        <div class="sentinel-panel__header">
          <h2 class="sentinel-font-semibold">{{ t("settings.defaultWiki") }}</h2>
        </div>
        <div class="sentinel-panel__body sentinel-stack-md">
          <p class="sentinel-text-sm sentinel-text-muted">{{ t("settings.defaultWikiHint") }}</p>
          <CdxField :label="t('common.wiki')">
            <CdxSelect v-model:selected="wikiUrl" :menu-items="wikiOptions" />
          </CdxField>
          <CdxButton action="progressive" weight="primary" type="submit" :disabled="saving">
            {{ saving ? t("common.saving") : t("settings.saveChanges") }}
          </CdxButton>
        </div>
      </form>
    </template>
  </div>
</template>