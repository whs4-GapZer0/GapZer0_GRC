import vinext from "vinext";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vinext()],
  server: { proxy: { "/api": { target: process.env.GRC_API_ORIGIN ?? "http://127.0.0.1:5000", changeOrigin: false } } },
});
