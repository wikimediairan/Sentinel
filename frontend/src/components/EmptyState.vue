<script setup lang="ts">
import type { Icon } from "@wikimedia/codex-icons";

defineProps<{
  title: string;
  description?: string;
  icon?: string;
  codexIcon?: Icon;
}>();
</script>

<template>
  <div class="sentinel-empty">
    <div v-if="codexIcon" class="sentinel-empty__icon" aria-hidden="true">
      <CdxIcon :icon="codexIcon" size="medium" />
    </div>
    <div v-else-if="icon" class="sentinel-empty__icon" aria-hidden="true">
      {{ icon }}
    </div>
    <p class="sentinel-empty__title">{{ title }}</p>
    <p v-if="description" class="sentinel-empty__desc">
      {{ description }}
    </p>
    <div v-if="$slots.action" class="sentinel-mt-lg">
      <slot name="action" />
    </div>
  </div>
</template>