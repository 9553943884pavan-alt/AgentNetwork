import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import { scenarios } from "./domain";

let busy = false;
export async function runScenario(key: string) {
  const scenario = scenarios.find((s) => s.key === key);
  const python = process.env.LAB_PYTHON;
  if (!scenario || !python || busy) return null;
  busy = true;
  try {
    const cwd = await mkdtemp(join(tmpdir(), "agent-lab-"));
    try {
      // No inherited app environment, .env, network provider or workspace database.
      const root = resolve(process.cwd(), "..");
      const { stdout } = await promisify(execFile)(
        python,
        [
          "-I",
          "-B",
          "-c",
          "import sys; sys.path.insert(0,sys.argv[1]); import pytest; sys.exit(pytest.main(sys.argv[2:]))",
          root,
          "-q",
          "-p",
          "no:cacheprovider",
          "--disable-warnings",
          resolve(root, "tests/test_backend.py") + "::" + scenario.test,
        ],
        {
          cwd,
          env: {
            NODE_ENV: "test",
            SystemRoot: process.env.SystemRoot,
            TEMP: cwd,
            TMP: cwd,
            PYTEST_DISABLE_PLUGIN_AUTOLOAD: "1",
            LLM_MODE: "SIMULATOR",
            APP_ENV: "test",
            DATABASE_URL: "sqlite:///:memory:",
          },
          windowsHide: true,
          timeout: 30000,
          maxBuffer: 65536,
        },
      );
      if (!/\b1 passed\b/.test(stdout)) throw Error();
      return { run: crypto.randomUUID(), test: scenario.test, at: new Date().toISOString() };
    } finally {
      await rm(cwd, { recursive: true, force: true });
    }
  } finally {
    busy = false;
  }
}
