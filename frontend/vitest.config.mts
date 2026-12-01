import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

/**
 * Unit and component tests (Module 6 of the frontend course).
 *
 * - environment "jsdom": a simulated browser (DOM, events) inside Node, so components can
 *   render and be clicked without a real browser. Fast, but no layout: nothing has a size.
 * - JSX: Vite reads "jsx": "react-jsx" from tsconfig.json, the same transform Next.js uses,
 *   so test files need no React import.
 * - the "@/…" alias mirrors tsconfig.json, so tests import exactly like the app does.
 */
export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL(".", import.meta.url)) } },
  test: {
    environment: "jsdom",
    include: ["**/*.test.{ts,tsx}"],
    exclude: ["node_modules/**", ".next/**"],
    setupFiles: ["./vitest.setup.ts"],
  },
});
