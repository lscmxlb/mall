import { createSSRApp } from "vue";
import App from "./App.vue";
import { i18n, initI18n } from "./i18n";

export function createApp() {
  const app = createSSRApp(App);
  app.use(i18n);
  initI18n();
  return {
    app,
  };
}
