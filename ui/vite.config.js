import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `npm run dev` for working on the page itself, beside a studio that is already running.
const studio = `http://127.0.0.1:${process.env.MSTUDIO_PORT ?? 12290}`;

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": { target: studio, changeOrigin: true }, "/files": studio } },
});
