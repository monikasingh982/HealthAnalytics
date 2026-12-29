/** Smoke-test only the local synthetic dashboard with an isolated headless browser context. */
import assert from "node:assert/strict";
import { chromium } from "playwright-core";
import { mkdir } from "node:fs/promises";

const pages=process.env.HA_PAGES==="1";
const root = "http://127.0.0.1:" + (Number(process.env.PORT) || 5000) + (pages?"/HealthAnalytics/#/":"/#/");
const browser = await chromium.launch({ channel: process.env.HA_BROWSER || "chrome", headless: true });
const context = await browser.newContext({ viewport: { width: 1420, height: 960 }, acceptDownloads: true });
const page = await context.newPage();
const errors = [];
page.on("console", msg=>{if(msg.type()==="error")console.log("browser",msg.text().slice(0,1400))})
if(pages)page.setDefaultTimeout(120000);
page.on("pageerror", (e) => errors.push(e.message));
page.on("response", (r) => {
  if (r.status() >= 400) errors.push([r.status(), r.url()]);
});
const btn = (name) => page.getByRole("button", { name, exact: true });
const see = async (text) => page.getByText(text, { exact: true }).first().waitFor({ timeout: pages?120000:15000 });
const visit = async (route, text) => {
  await page.goto(root + route);
  await see(text);
  console.log("ok", route);
};
const snap = async (name) => {
  if (process.env.HA_SCREENSHOTS) {
    await mkdir("../tmp/screens", { recursive: true });
    await page.screenshot({ path: "../tmp/screens/" + name + ".png" });
  }
};
try {
  await visit("overview", "1,500");
  await see("10.91 days");
  await see("21.27%");
  await see("55.53%");
  await snap("overview");
  await visit("custom-analysis", "Select all");
  await btn("Select all").click();
  await btn("Run Analysis").click();
  for (const name of ["PDF Report", "CSV Results", "Save JSON"]) {
    const pending = page.waitForEvent("download", { timeout: pages?90000:25000 });
    await btn(name).click();
    const download = await pending;
    assert.equal(await download.failure(), null);
    console.log("download", download.suggestedFilename());
  }
  await visit("quality", "Quality profile");
  await visit("explorer", "1,500 matching records");
  await page.getByPlaceholder("Find records").fill("Diabetes");
  await page.getByText("1,500 matching records").waitFor({ state: "hidden" });
  await visit("population", "Indicators");
  await btn("Run analysis").click();
  await see("Analysis results");
  await visit("studio", "Figure settings");
  await page.getByAltText("Horizontal bar preview").waitFor();
  await snap("studio");
  await visit("models", "Configure analysis");
  await page.getByLabel("Method family").selectOption("Held-out prediction");
  await btn("Run analysis").click();
  await see("Analysis results");
  await see("Baseline brier");
  await btn("Try follow-up study").click();
  await see("Synthetic follow-up study");
  await page.getByLabel("Method family").selectOption("Time to event");
  await btn("Run analysis").click();
  await see("Analysis results");
  await see("Curves");
  await visit("assistant", "Propose analysis");
  await btn("Propose analysis").click();
  await btn("Use proposed settings").click();
  await btn("Approve and run").click();
  await see("Analysis results");
  await visit("workflows", "Build a workflow");
  await btn("Run workflow").click();
  await see("Download run JSON");
  await visit("reports", "Generate and archive");
  await visit("guide", "Explore in five minutes");
  await visit("settings", "Light workspace");
  await btn("Toggle light workspace").click();
  await visit("overview", "1,500");
  await snap("light");
  await visit("settings", "Light workspace");
  await btn("Toggle light workspace").click();
  await visit("projects", process.env.HA_PUBLIC ? "Explore without an account" : "A project for each study");
  if (process.env.HA_TEST_WORKSPACE === "1") {
    // Only for scripts/verify_runtime.py with disposable local data.
    await btn("Register").click();
    await page.getByLabel("Email address").fill("study@example.invalid");
    await page.getByLabel("Password", { exact: true }).fill(crypto.randomUUID());
    await btn("Register").click();
    await see("My projects");
    await page.getByPlaceholder("Study name").fill("Pilot");
    await btn("Create project").click();
    await see("Add your first dataset");
    await btn("Add your first dataset").click();
    await btn("Use follow-up sample").click();
    await btn("Preview changes").click();
    await btn("Approve and activate version").click();
    await see("Uploaded dataset active");
    await visit("explorer", "480 matching records");
    await visit("quality", "Prepare a new version");
    await btn("Add transformation").click();
    await page.getByPlaceholder("Replace in copy").fill("masked_key");
    await btn("Preview changes").click();
    await btn("Approve and save new version").click();
    await see("masked_key");
    await visit("models", "Configure analysis");
    await page.getByText("Save or reuse settings").click();
    await page.getByPlaceholder("analysis").fill("Study summary");
    await btn("Save to project").click();
    await page.getByLabel("Saved settings").waitFor();
    await page.getByLabel("Save result in project").check();
    await btn("Run analysis").click();
    await see("Analysis results");
    await btn("Archive report").click();
    await page.getByText("Saved in project history.").first().waitFor();
    await visit("projects", "Collaborators");
    await btn("Sign out everywhere").click();
    await see("A project for each study");
    console.log("Isolated project lifecycle passed.");
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await visit("models", "Configure analysis");
  await snap("mobile");
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
  await btn("Open navigation").click();
  await btn("Visualization Studio").click();
  await see("Figure settings");
  assert.deepEqual(errors, []);
  console.log("Browser checks passed.");
} catch (e) {
  console.log(errors);
  console.log((await page.locator("body").innerText()).slice(-1600));
  await snap("failure");
  throw e;
} finally {
  await browser.close();
}
