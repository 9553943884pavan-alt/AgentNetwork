import { defineConfig } from "@playwright/test";
const python = process.env.LAB_PYTHON;
if (!python) throw Error("Set LAB_PYTHON to the absolute test venv python executable");
// The last normal Next server must stay unprivileged even if misconfigured.
const servers = ["guest", "operator", "developer", "operator"].map((role, i) => ({
  command: i === 1 ? "node local-operator.mjs 3211" : "npm run start -- -p " + (3210 + i),
  url: "http://127.0.0.1:" + (3210 + i),
  env: {
    AN_API_PORT: "8124",
    AN_ROLE: role,
    NEXT_PUBLIC_AN_ROLE: "operator",
    DEMO_AUTH_TOKEN: "",
    LAB_PYTHON: python,
  },
  reuseExistingServer: false,
}));
export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  workers: 1,
  timeout: 45000,
  expect: { timeout: 12000 },
  use: {
    baseURL: servers[0].url,
    viewport: { width: 1440, height: 960 },
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: '"' + python + '" -I -B tests/simulator.py',
      url: "http://127.0.0.1:8124/ready",
      reuseExistingServer: false,
    },
    ...servers,
  ],
});
