import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// hmr: false — the site is opened through a proxy (relay) where the hot-reload WebSocket does not work.
// Reload the page manually (F5) after code changes.
// proxy: /api goes to the Python backend (8000), /video to the video server (8081).
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    hmr: false,
    allowedHosts: true,
    proxy: {
      "/api": "http://localhost:8000",
      "/video": "http://localhost:8081",
    },
  },
});
