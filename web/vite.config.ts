/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5174,
    // `jax export static` swaps public/data in whole; a watcher holding it open makes
    // Windows refuse the swap.
    watch: { ignored: ["**/public/data/**", "**/public/data.*/**"] },
  },
  test: { environment: "jsdom", setupFiles: ["src/test-setup.ts"] },
});
