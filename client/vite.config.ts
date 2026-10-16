import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The browser only ever talks to /api on the same origin; Vite proxies it to Express.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:3001" },
  },
});
