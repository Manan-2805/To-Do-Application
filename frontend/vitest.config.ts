import { defineConfig, mergeConfig } from "vitest/config";

import viteConfig from "./vite.config";

export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      globals: true,
      environment: "jsdom",
      setupFiles: "./src/test/setup.ts",
      exclude: ["node_modules", "dist", "tests/e2e"],
      coverage: {
        include: ["src/**/*.{ts,tsx}"],
        provider: "v8",
        reporter: ["text", "json", "html"],
        reportsDirectory: "../reports/frontend-coverage",
        exclude: ["**/*.test.*", "src/test/**"],
      },
    },
  })
);
