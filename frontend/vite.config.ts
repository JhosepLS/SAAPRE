import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo (y con `vite preview`), las llamadas a /api se envían al backend local.
// 127.0.0.1 y no «localhost»: Node podría intentar IPv6 (::1) y uvicorn escucha solo en IPv4.
const proxy = { "/api": "http://127.0.0.1:8000" };

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy },
  preview: { host: "127.0.0.1", port: 5173, strictPort: true, proxy },
  test: {
    environment: "jsdom",
    globals: false,
    setupFiles: ["./src/setupTests.ts"],
    css: false,
  },
});
