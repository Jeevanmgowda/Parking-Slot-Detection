import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, forward API + video calls to Flask on :5000 so the browser sees a single origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:5000",
      "/video": "http://localhost:5000",
      "/frame.jpg": "http://localhost:5000",
    },
  },
});
