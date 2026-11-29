import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The application and its API share one origin (`OPS-R04`): in the built image Nginx serves the files
// and proxies /api to the backend. `vite dev` does the same through this proxy, with no rewrite, so a
// request to /api behaves identically in development and in the image. Change the target here for a
// development server that is not the API's default loopback address.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
