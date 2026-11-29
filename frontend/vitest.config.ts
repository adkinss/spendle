import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Component and logic tests run in jsdom (PLAN.md section 4). Pixel work is checked by the mocks and
// by the responsive scenario, never by a screenshot test.
//
// The tokens of this application are held against the approved mock's by
// `backend/tests/unit/test_tokens.py`: a stylesheet cannot be read as text inside a test here, so that
// comparison lives where a file can be read as a file.
export default defineConfig({
  plugins: [react()],
  test: {
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"],
    environment: "jsdom",
    // `describe`, `it`, `expect` and `vi` are global, which is what `tsconfig.json`'s
    // `types: ["vitest/globals"]` declares. Without this the suite fails on `describe is not defined`.
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
  },
});
