import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { generateKeyPairSync, sign } from "node:crypto";
import { resolve } from "node:path";
const operator = "http://127.0.0.1:3211";
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
async function shot(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: "playwright-report/" + name + ".png",
    fullPage: true,
    animations: "disabled",
  });
}
async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target)])).toEqual([]);
}
async function fits(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
}
async function launch(page: Page) {
  for (const step of ["Validate dataset", "Choose workflow", "Review launch", "Start verified analysis"])
    await button(page, step).click();
  await expect(page.getByRole("heading", { name: "Mission Control" })).toBeVisible();
}
test("guest discovery, filters, comparison and profile", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Beacon", { exact: true })).toHaveCount(2);
  await shot(page, "marketplace");
  await accessible(page);
  await page.keyboard.press("Control+k");
  await page.keyboard.type("Analyst");
  await page.keyboard.press("Enter");
  await expect(page.locator("article")).toHaveCount(3);
  await page.getByLabel("Status").selectOption("ACTIVE");
  await expect(page.locator("article")).toHaveCount(2);
  await page.getByLabel("Compare Beacon").check();
  await expect(page.getByText("Compare · 1/3")).toBeVisible();
  await page.getByRole("article").filter({ hasText: "Beacon" }).getByText("View profile").click();
  await expect(page.getByRole("heading", { name: "Skill reputation" })).toBeVisible();
  await expect(page.getByText(/FICTIONAL_SEED/)).toBeVisible();
  await button(page, "Receipts").click();
  await expect(page.getByRole("heading", { name: /Trust receipts/ })).toBeVisible();
});
test("graph inspection, accessible list and mobile navigation", async ({ page }) => {
  await page.goto("/network");
  await page.locator(".react-flow__node").first().click();
  await expect(page.getByText("View profile")).toBeVisible();
  await page.locator(".react-flow__edge-text").first().click({ force: true });
  await expect(page.getByText(/Event #8/)).toBeVisible();
  await shot(page, "network");
  await accessible(page);
  await page.getByLabel("Candidate role").selectOption("verifier");
  await expect(page.getByText("OWNER_CONFLICT")).toBeVisible();
  await page.getByLabel("Eligible only").check();
  await expect(page.getByText("OWNER_CONFLICT")).toHaveCount(0);
  await expect(page.getByText("verifier-vela")).toBeVisible();
  await button(page, "Show list").click();
  const edge = page.getByRole("button", { name: /Delegates/ });
  await edge.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText(/Event #8/)).toBeVisible();
  await accessible(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(button(page, "Show graph")).toBeVisible();
  await fits(page);
  await button(page, "Open menu").click();
  await page.getByRole("link", { name: "Marketplace" }).click();
  await expect(page.locator("article")).toHaveCount(3);
  await shot(page, "mobile");
  for (const width of [320, 390, 640, 768, 1280, 1600]) {
    await page.setViewportSize({ width, height: 844 });
    await fits(page);
  }
});
test("simulated task through real worker, incremental events, result and history", async ({ page }) => {
  const cursors: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/events?")) cursors.push(r.url());
  });
  await page.goto("/");
  await page.getByText("Run guided demo").click();
  await expect(page.getByText(/Upload CSV/)).toBeDisabled();
  await launch(page);
  await expect(page.getByText(/OWNER_CONFLICT/)).toBeVisible();
  await shot(page, "mission");
  await expect(page.getByText("View result")).toBeVisible();
  await expect(page.getByText("Activity · 21")).toBeVisible();
  expect(cursors.some((url) => !url.endsWith("after=0"))).toBeTruthy();
  const count = cursors.length;
  await page.waitForTimeout(2300);
  expect(cursors).toHaveLength(count);
  await page.getByText("View result").click();
  await expect(page.getByRole("heading", { name: "Verified result" })).toBeVisible();
  await expect(page.getByText("Pass", { exact: true })).toHaveCount(2);
  await expect(page.getByText("Trust receipts · 3")).toBeVisible();
  await expect(page.locator("tbody tr:visible")).toHaveCount(3);
  await shot(page, "results");
  await accessible(page);
  await page.getByText(/Excluded rows/).click();
  await expect(page.locator("details tbody tr")).toHaveCount(20);
  await page.setViewportSize({ width: 390, height: 844 });
  await fits(page);
  await page.getByText(/Task history/).click();
  await expect(page.getByText("Verified result")).toBeVisible();
});
test("mobile Human Stop and isolation", async ({ page, browser }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/tasks/new");
  await launch(page);
  const url = page.url();
  await fits(page);
  await expect(button(page, "Stop task")).toBeInViewport();
  await button(page, "Stop task").click();
  await page.keyboard.press("Escape");
  await button(page, "Stop task").click();
  await button(page, "Confirm stop").press("Enter");
  await expect(page.getByRole("status").filter({ hasText: "Cancelled" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("status").getByText("Cancelled", { exact: true })).toBeVisible();
  const stranger = await browser.newPage();
  await stranger.goto(url);
  await expect(stranger.locator("main").getByRole("alert")).toContainText("unavailable in this session");
  await stranger.close();
});
test("guest denies operator actions, arbitrary forwarding and cross-origin mutations", async ({
  page,
}) => {
  await page.goto("/defense");
  await expect(button(page, "Run isolated simulation").first()).toBeDisabled();
  const request = page.context().request;
  for (const path of ["agents", "upload", "lab/identity", "arbitrary"]) {
    const res = await request.post("/api/" + path, {
      headers: { "x-agent-ui": "1", origin: "http://127.0.0.1:3210" },
      data: {},
    });
    expect(res.status()).toBe(403);
  }
  expect(
    (
      await request.post("/api/tasks", {
        headers: { "x-agent-ui": "1", origin: "https://other.invalid" },
        data: {},
      })
    ).status(),
  ).toBe(403);
});
test("operator validates CSV errors and completes uploaded analysis", async ({ page }) => {
  await page.goto(operator + "/tasks/new");
  await button(page, "Upload CSV").click();
  const file = page.getByLabel(/CSV file/);
  await file.setInputFiles({ name: "bad.csv", mimeType: "text/csv", buffer: Buffer.from("invalid") });
  await button(page, "Validate dataset").click();
  await expect(page.locator("main").getByRole("alert")).toBeVisible();
  await file.setInputFiles(resolve("../examples/placement-demo.csv"));
  await launch(page);
  await page.getByText("View result").click();
  await expect(page.getByText("Verified result")).toBeVisible();
});
test("developer registers and signs exact bytes offline", async ({ page }) => {
  const { privateKey, publicKey } = generateKeyPairSync("ed25519");
  await page.goto(operator + "/developer");
  await page.getByText("Register agent").click();
  await page.getByLabel("Agent name").fill("Browser Analyst");
  await page
    .getByLabel(/public key/)
    .fill(publicKey.export({ type: "spki", format: "der" }).subarray(-32).toString("base64"));
  await button(page, "Register agent").click();
  await button(page, "Request challenge").click();
  const bytes = await page.getByLabel("Canonical challenge").inputValue();
  await page
    .getByLabel("Signature (Base64)")
    .fill(sign(null, Buffer.from(bytes), privateKey).toString("base64"));
  await button(page, "Verify ownership").click();
  await expect(page.getByText("Key possession verified")).toBeVisible();
  await page.getByText("Return to Studio").click();
  await expect(page.getByText("Browser Analyst")).toBeVisible();
});
test("operator runs only the three allowlisted isolated tests", async ({ page }) => {
  await page.goto(operator + "/defense");
  const runs = button(page, "Run isolated simulation");
  await expect(runs).toHaveCount(3);
  for (const run of await runs.all()) {
    await run.click();
    await expect(run.locator("..").getByRole("status")).toContainText("Simulation passed", {
      timeout: 25000,
    });
  }
  await shot(page, "defense");
});
test("loading, reconnect and empty search", async ({ page }) => {
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    "**/api/agents",
    async (route) => {
      await held;
      await route.fulfill({ status: 503, json: {} });
    },
    { times: 1 },
  );
  await page.goto("/agents?skill=missing");
  await expect(page.getByText("Loading…")).toBeVisible();
  release();
  await expect(page.locator("main").getByRole("alert")).toContainText("unavailable");
  await button(page, "Retry").click();
  await expect(page.getByText("No matching agents")).toBeVisible();
  await button(page, "Clear filters").click();
  await expect(page.locator("article")).toHaveCount(7);
});
test("idempotent retry, concurrent guest cap and owned stop", async ({ page }) => {
  await page.goto("/tasks/new");
  await expect(button(page, "Validate dataset")).toBeEnabled();
  const ctx = page.context().request;
  const headers = { "x-agent-ui": "1", origin: "http://127.0.0.1:3210" };
  const { dataset_id } = await (await ctx.get("/api/demo", { headers })).json();
  const data = { key: crypto.randomUUID(), dataset_id };
  const create = () => ctx.post("/api/tasks", { headers, data });
  const first = await create();
  expect(first.status()).toBe(202);
  const { task_id } = await first.json();
  expect((await (await create()).json()).task_id).toBe(task_id);
  expect(
    (await ctx.post("/api/tasks", { headers, data: { ...data, key: crypto.randomUUID() } })).status(),
  ).toBe(409);
  expect(await (await ctx.get("/api/history", { headers })).json()).toHaveLength(1);
  expect((await ctx.post("/api/tasks/" + task_id + "/stop", { headers, data: {} })).ok()).toBeTruthy();
});
test("offline preview and About remain readable without backend login", async ({ page }) => {
  await page.route("**/api/session", (route) => route.fulfill({ status: 503, json: {} }));
  await page.goto("/");
  await expect(page.getByText("Recorded preview")).toBeVisible();
  await page.locator("main").getByText("About & Evidence").click();
  await expect(page.getByRole("heading", { name: "Recorded validation" })).toBeVisible();
});
test("developer API refuses self-assigned trust and non-allowlisted scenarios", async ({ page }) => {
  await page.goto(operator + "/developer");
  await expect(page.getByText("Register agent")).toBeVisible();
  const headers = { "x-agent-ui": "1", origin: operator };
  const ctx = page.context().request;
  const { publicKey } = generateKeyPairSync("ed25519");
  const data = {
    name: "Other",
    skill_key: "statistics_analysis",
    public_key_b64: publicKey.export({ type: "spki", format: "der" }).subarray(-32).toString("base64"),
    C: 100,
  };
  expect((await ctx.post(operator + "/api/agents", { headers, data })).status()).toBe(422);
  expect((await ctx.post(operator + "/api/lab/unknown", { headers, data: {} })).status()).toBe(409);
});
