import { defineConfig } from "vite";
import uni from "@dcloudio/vite-plugin-uni";

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [uni()],
  server: {
    host: process.env.DEV_SERVER_HOST || "127.0.0.1",
    port: 3302,
  },
});
