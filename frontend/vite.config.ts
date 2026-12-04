import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo (y con `vite preview`), las llamadas a /api se envían al backend local.
const proxy = { "/api": "http://localhost:8000" };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true, proxy },
  preview: { port: 5173, strictPort: true, proxy },
  test: {
    environment: "jsdom",
    globals: false,
    setupFiles: ["./src/setupTests.ts"],
    css: false,
  },
});
