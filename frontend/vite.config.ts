import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo, las llamadas a /api se envían al backend local.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
  test: {
    environment: "jsdom",
    globals: false,
    setupFiles: ["./src/setupTests.ts"],
    css: false,
  },
});
