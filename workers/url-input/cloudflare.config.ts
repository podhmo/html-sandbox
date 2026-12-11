import { bindings, defineConfig } from "cf/config";

const kvNamespaceId = process.env.URL_INPUT_KV_ID;

export default defineConfig({
  worker: {
    name: "url-input",
    compatibilityDate: "2026-12-01",
    entrypoint: "./src/worker.ts",
    env: {
      EVENTS_QUEUE: bindings.queue({ name: "url-events" }),
      AUTH_KV: kvNamespaceId ? bindings.kv({ id: kvNamespaceId }) : bindings.kv(),
      SESSION_SECRET: bindings.secret(),
      SETUP_TOKEN: bindings.secret(),
    },
  },
});
