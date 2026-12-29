/** Disposable fixture only. No remote service, external identities or patient data. */
import { chromium } from "playwright-core";
import assert from "node:assert/strict";

assert.ok(process.env.HA_TEST_INVITE);
const base = "https://127.0.0.1:" + Number(process.env.PORT) + "/";
const browser = await chromium.launch({channel: process.env.HA_BROWSER || "chrome", headless: true});
const context = await browser.newContext({ignoreHTTPSErrors: true});
const page = await context.newPage();
const errors = [];
const password = crypto.randomUUID();
const button = name => page.getByRole("button", {name, exact:true});
const see = text => page.getByText(text, {exact:true}).first().waitFor();
const credentials = async () => {
  await page.getByLabel("Email address").fill("test@example.invalid");
  await page.getByLabel("Password", {exact:true}).fill(password);
};
page.on("pageerror", err => errors.push(err.message));
page.on("response", res => {
  if (res.status() >= 400 && res.status() !== 422) errors.push([res.url(),res.status()]);
});
try {
  await page.goto(base);
  await button("Register").click();
  await credentials();
  await page.getByLabel("One-time registration code").fill(process.env.HA_TEST_INVITE);
  await button("Register").click();
  await see("My projects");
  const cookie = (await context.cookies()).find(c => c.name === "__Host-ha_session");
  assert.ok(cookie?.secure && cookie.httpOnly && cookie.sameSite === "Lax");
  await page.getByPlaceholder("Study name").fill("Pilot");
  await button("Create project").click();
  await button("Add your first dataset").click();
  let transfers = 0;
  page.on("request", req => {
    if(req.method()==="POST" && req.url().endsWith("/api/datasets/inspect"))transfers++;
  });
  await page.locator('input[type="file"]').setInputFiles({
    name:"observations.csv", mimeType:"text/csv",
    buffer:Buffer.from("measure,site\n11,East\n24,West\n42,West\n")
  });
  await button("Upload to project").waitFor();
  assert.equal(transfers,0);
  await button("Upload to project").click();
  await button("Preview changes").click();
  assert.equal(transfers,1);
  await button("Approve and activate version").click();
  await see("Uploaded dataset active");
  await page.goto(base+"#/models");
  await see("Configure analysis");
  await page.getByLabel("Save result in project").check();
  await button("Run analysis").click();
  await see("Analysis results");
  await page.goto(base+"#/projects");
  await see("Collaborators");
  await button("Sign out everywhere").click();
  await see("A project for each study");
  await page.setViewportSize({width:390,height:844});
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),390);
  await credentials();
  await button("Sign in").click();
  await page.getByRole("button",{name:/Pilot .*administrator/}).click();
  await page.locator("summary").filter({hasText:"result · science.json"}).waitFor();
  await page.locator("summary").filter({hasText:"dataset · observations.csv"}).click();
  await button("Use version").click();
  await page.locator("summary").filter({hasText:"Active · dataset · observations.csv"}).waitFor();
  await page.goto(base+"#/explorer");
  await see("3 matching records");
  assert.deepEqual(errors,[]);
  console.log("Private HTTPS registration, file upload, saved analysis, sign-out, mobile sign-in and project restore passed.");
} catch (error) {
  console.log(errors, (await page.locator("body").innerText()).slice(-850));
  throw error;
} finally {
  await browser.close();
}
