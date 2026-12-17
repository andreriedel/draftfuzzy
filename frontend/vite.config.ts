import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Em desenvolvimento, /api é encaminhado para o backend FastAPI
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  preview: { proxy: { "/api": "http://127.0.0.1:8000" } },
  test: { environment: "jsdom", setupFiles: ["./src/setupTests.ts"] },
});
