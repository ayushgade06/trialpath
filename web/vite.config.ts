import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// Production-only Content-Security-Policy: no third-party hosts at all, and connect-src 'self' so the app
// physically cannot send a profile anywhere. (Vite dev needs inline scripts, so dev runs without it.)
const csp = (): Plugin => ({
  name: "trialpath-csp",
  apply: "build",
  transformIndexHtml: (html) => html.replace("<head>", `<head>\n    <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'none'" />`),
});

export default defineConfig({
  base: "./",
  plugins: [react(), csp()],
  server: { fs: { allow: [".."] } }, // queries/*.cypher and profiles/*.json live in the repo root, shared with the CLI and MCP server
  worker: { format: "es" },
  build: { target: "es2022", chunkSizeWarningLimit: 9000 },
  test: { include: ["tests/unit/**/*.test.ts"], testTimeout: 120000, hookTimeout: 120000 },
});
