import { bindings, defineConfig } from "cf/config";

export default defineConfig({
  worker: {
    name: "dev-url-queue-ingress",
    compatibilityDate: "2026-12-01",
    entrypoint: "./src/worker.ts",
    env: {
      EVENTS_QUEUE: bindings.queue({ name: "dev-url-events" }),
      INGRESS_TOKEN: bindings.secret(),
    },
  },
});
