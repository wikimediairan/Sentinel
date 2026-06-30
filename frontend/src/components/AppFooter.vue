<script setup lang="ts">
import { useI18n } from "vue-i18n";

const { t } = useI18n();

const LINKS = {
  author: "https://meta.wikimedia.org/wiki/User:Arian",
  gitlab: "https://gitlab.wikimedia.org/toolforge-repos/sentinel",
  toolforge: "https://wikitech.wikimedia.org/wiki/Portal:Toolforge",
  license: "https://www.gnu.org/licenses/gpl-3.0.html",
} as const;
</script>

<template>
  <footer class="sentinel-footer">
    <div class="sentinel-footer__inner">
      <p class="sentinel-footer__line">
        <i18n-t keypath="footer.attribution" tag="span">
          <template #arian>
            <a :href="LINKS.author" target="_blank" rel="noopener noreferrer">Arian</a>
          </template>
          <template #gitlab>
            <a :href="LINKS.gitlab" target="_blank" rel="noopener noreferrer">{{ t("footer.gitlab") }}</a>
          </template>
          <template #toolforge>
            <a :href="LINKS.toolforge" target="_blank" rel="noopener noreferrer">{{ t("footer.toolforge") }}</a>
          </template>
        </i18n-t>
      </p>
      <p class="sentinel-footer__line">
        <i18n-t keypath="footer.license" tag="span">
          <template #license>
            <a :href="LINKS.license" target="_blank" rel="noopener noreferrer">{{ t("footer.licenseName") }}</a>
          </template>
        </i18n-t>
      </p>
    </div>
  </footer>
</template>