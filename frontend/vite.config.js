import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, /api is proxied to the FastAPI server so the app is same-origin like on Vercel.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": process.env.VITE_DEV_API || "http://localhost:8000" } },
});
