import { createApp } from "vue";
import { createPinia } from "pinia";

import App from "./App.vue";
import { i18n } from "./i18n";
import router from "./router";
import codexPlugin from "./plugins/codex";
import { useAuthStore } from "./stores/auth";
import "@/codex/styles";
import "@/assets/sentinel.css";
import "@/assets/dark-mode.css";
import { initTheme } from "@/theme";

initTheme();

async function bootstrap() {
  const app = createApp(App);
  const pinia = createPinia();
  app.use(pinia);
  app.use(i18n);
  app.use(router);
  app.use(codexPlugin);

  const auth = useAuthStore(pinia);
  await auth.ensureAuth();
  await router.isReady();

  app.mount("#app");
}

bootstrap();