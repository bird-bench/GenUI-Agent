import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { dynamicGuest } from "@local/dynamic-guest/vite";

// https://vite.dev/config/
export default defineConfig({
    define: {
        // Needed because the TypeScript compiler (even when running in the browser) checks process.versions.pnp
        process: { versions: {} },
    },
    build: {
        // Browsers can handle the latest ES features (top-level await in particular)
        target: "esnext",
    },
    plugins: [
        react(),
        dynamicGuest({ currentDir: __dirname }),
    ],
});
