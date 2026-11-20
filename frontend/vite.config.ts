import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// hmr: false — сайт открывают через прокси (relay), где WebSocket для автоперезагрузки не работает.
// После правок кода страницу нужно обновлять вручную (F5).
// proxy: /api уходит на Python-бэкенд (8000), /video на видео-сервер (8081).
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
