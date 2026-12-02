import { test, expect } from "@playwright/test";
import { setLearntPieces } from "./repertoire-fixture";
import { midiFixture } from "./music-fixture";
import { scorePdf } from "./pdf-fixture";

test("Practice opens at the piece start instead of its saved page", async ({
  page,
}) => {
  const settings = await (await page.request.get("/api/settings")).json();
  await page.request.put("/api/settings", {
    data: { ...settings, live_enabled: false },
  });
  await page.request.post("/api/volumes/nocturnes/pdf", {
    multipart: {
      file: {
        name: "opening-pages.pdf",
        mimeType: "application/pdf",
        buffer: scorePdf(6),
      },
    },
  });
  const library = await (await page.request.get("/api/library")).json();
  const piece = library.pieces.find((p: any) => p.id === "n9-1");
  await page.request.put("/api/pieces/n9-1", {
    data: { ...piece, start_page: 2, end_page: 6 },
  });
  await page.request.put("/api/pieces/n9-1/view", {
    data: { page: 5, zoom: 1.25, two_pages: true, crop: 0.05 },
  });
  await setLearntPieces(page, ["n9-1"]);
  await page.goto("/");
  const opening = page.getByLabel("Score PDF page 2", { exact: true });
  await expect(opening).toBeVisible();
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("125%", { exact: true })).toBeVisible();
  await page.getByLabel("First displayed page").fill("5");
  await expect(
    page.getByLabel("Score PDF page 5", { exact: true }),
  ).toBeVisible();
  await expect
    .poll(async () => {
      const saved = await (await page.request.get("/api/library")).json();
      return JSON.parse(saved.pieces.find((p: any) => p.id === "n9-1").view)
        .page;
    })
    .toBe(5);
  await page.reload();
  await expect(opening).toBeVisible();
  await page.getByLabel("First displayed page").fill("5");
  await expect(
    page.getByLabel("Score PDF page 5", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  await page.getByRole("button", { name: "Practice", exact: true }).tap();
  await expect(opening).toBeVisible();
  // No configured range means the whole volume starts at PDF page 1.
  await page.request.put("/api/pieces/n9-1", {
    data: { ...piece, start_page: null, end_page: null },
  });
  await page.reload();
  await expect(
    page.getByLabel("Score PDF page 1", { exact: true }),
  ).toBeVisible();
  await page.request.put("/api/settings", { data: settings });
});

test("touch-only recording survives navigation and requires stop confirmation", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("checkbox", { name: "Record laptop microphone" })
    .uncheck();
  await expect(
    page.getByRole("button", { name: "Record session", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Record session", exact: true }).tap();
  await expect(
    page.getByText("Session recording", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  await expect(
    page.getByRole("button", { name: "Return to practice" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByText("Session recording", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Stop session", exact: true }).tap();
  await page.getByRole("button", { name: "Keep recording" }).tap();
  await expect(
    page.getByText("Session recording", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Stop session", exact: true }).tap();
  await page.getByRole("button", { name: "Stop & save session" }).tap();
  await expect(
    page.getByRole("link", { name: "Export original MIDI" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open session analysis" }).tap();
  await expect(
    page.getByRole("heading", { name: "Choose an activity" }),
  ).toBeVisible();
});

test("touch library filtering, favourites, learning and diagnostics", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  await page.getByRole("button", { name: "Show more filters" }).tap();
  await page.getByRole("button", { name: "Waltzes", exact: true }).tap();
  await expect(
    page.getByRole("heading", { name: "Waltz", exact: true }).first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "Edit Waltz Op. 64 · No. 2" }).tap();
  await page.getByLabel("Practice status").selectOption("Learning");
  await page.getByRole("button", { name: "Save piece", exact: true }).tap();
  await page
    .locator(".piece-card")
    .filter({ hasText: "Op 64 No 2" })
    .getByRole("button", { name: "Open score", exact: true })
    .tap();
  await expect(
    page.getByRole("heading", { name: "Waltz in C-sharp minor" }).first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "Hide practice controls" }).tap();
  await page.getByRole("button", { name: "Show controls" }).tap();
  await page.getByRole("button", { name: "No piano connected" }).tap();
  await expect(
    page.getByRole("heading", { name: "MIDI connection" }),
  ).toBeVisible();
  await expect(page.getByText("Damper · CC64")).toBeVisible();
  await page
    .getByRole("checkbox", { name: "Swipe to turn pages at fit scale" })
    .uncheck();
  await page.getByRole("button", { name: "Save settings" }).tap();
  await page.getByRole("button", { name: "Progress", exact: true }).tap();
  await expect(
    page.getByRole("heading", { name: "Waltz in C-sharp minor" }),
  ).toBeVisible();
  const overflowing = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(overflowing).toBe(false);
});

test("import synthetic MIDI and preserve original bytes", async ({ page }) => {
  const buffer = midiFixture();
  await page.goto("/");
  await page.getByRole("button", { name: "Sessions", exact: true }).tap();
  const chooserPromise = page.waitForEvent("filechooser");
  await page
    .getByRole("button", { name: "Import MIDI / CSV", exact: true })
    .tap();
  const chooser = await chooserPromise;
  await chooser.setFiles({ name: "1.mid", mimeType: "audio/midi", buffer });
  await expect(
    page.getByText("Imported successfully. The original file is preserved."),
  ).toBeVisible();
  await page
    .getByRole("button")
    .filter({ has: page.getByRole("heading", { name: /Imported 1/ }) })
    .first()
    .tap();
  const link = page.getByRole("link", { name: "Export original MIDI" });
  await expect(link).toBeVisible();
  const response = await page.request.get((await link.getAttribute("href"))!);
  expect((await response.body()).equals(buffer)).toBe(true);
  await page.getByRole("button", { name: "Open session analysis" }).tap();
  await expect(
    page.getByRole("heading", { name: "Choose an activity" }),
  ).toBeVisible();
  await page.screenshot({ path: "/tmp/chopin-analysis.png", fullPage: true });
});

test("PDF import, touch pages, pinch, pan, opening page and fullscreen", async ({
  page,
  context,
}) => {
  test.setTimeout(60_000);
  const { scorePdf } = await import("./pdf-fixture");
  // Reset gesture preferences changed by other tests through the public settings API.
  const settings = await (await page.request.get("/api/settings")).json();
  await page.request.put("/api/settings", {
    data: { ...settings, swipe: true, pinch: true, double_tap: true },
  });
  await page.request.put("/api/pieces/n9-1/view", {
    data: { page: 1, zoom: 1, two_pages: false, crop: 0 },
  });
  await setLearntPieces(page, ["n9-1"]);
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  const volume = page
    .locator(".volume-row")
    .filter({ hasText: "Nocturnes · Volume VII" });
  const promise = page.waitForEvent("filechooser");
  await volume.getByRole("button", { name: /Import PDF|Replace PDF/ }).tap();
  await (
    await promise
  ).setFiles({
    name: "navigation.pdf",
    mimeType: "application/pdf",
    buffer: scorePdf(),
  });
  await expect(
    page.getByText(
      "PDF imported. Set the piece page ranges using its edit button.",
    ),
  ).toBeVisible();
  await page.getByRole("button", { name: "Show more filters" }).tap();
  await page.getByRole("button", { name: "Nocturnes", exact: true }).tap();
  await page
    .getByRole("button", { name: "Edit Nocturne Op. 9 · No. 1", exact: true })
    .tap();
  await page.getByLabel("First PDF page (1-based)").fill("1");
  await page.getByLabel("Last PDF page (inclusive)").fill("3");
  await page.getByRole("button", { name: "Save piece", exact: true }).tap();
  await page
    .locator(".piece-card")
    .filter({ hasText: "Op 9 No 1" })
    .getByRole("button", { name: "Open score", exact: true })
    .tap();
  await expect(
    page.getByLabel("Score PDF page 1", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Next page", exact: true }).tap();
  await expect(
    page.getByLabel("Score PDF page 2", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Previous page", exact: true }).tap();
  const stage = page.locator(".score-stage");
  const box = (await stage.boundingBox())!;
  const x = box.x + box.width * 0.65,
    y = box.y + box.height * 0.5;
  const cdp = await context.newCDPSession(page);
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [{ x, y }],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchMove",
    touchPoints: [{ x: x - 130, y }],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchEnd",
    touchPoints: [],
  });
  await expect(
    page.getByLabel("Score PDF page 2", { exact: true }),
  ).toBeVisible();
  // Two-finger pinch expands score, then one-finger drag pans without turning.
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [
      { id: 1, x: x - 70, y },
      { id: 2, x: x + 70, y },
    ],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchMove",
    touchPoints: [
      { id: 1, x: x - 130, y },
      { id: 2, x: x + 130, y },
    ],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchEnd",
    touchPoints: [],
  });
  await expect(page.locator(".paper-pair")).not.toHaveCSS(
    "transform",
    "matrix(1, 0, 0, 1, 0, 0)",
  );
  const transform = await page
    .locator(".paper-pair")
    .evaluate((e) => getComputedStyle(e).transform);
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [{ x, y }],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchMove",
    touchPoints: [{ x: x - 100, y: y + 25 }],
  });
  await cdp.send("Input.dispatchTouchEvent", {
    type: "touchEnd",
    touchPoints: [],
  });
  await expect(
    page.getByLabel("Score PDF page 2", { exact: true }),
  ).toBeVisible();
  expect(
    await page
      .locator(".paper-pair")
      .evaluate((e) => getComputedStyle(e).transform),
  ).not.toBe(transform);
  await page.getByRole("button", { name: "Fit to page", exact: true }).tap();
  await expect(page.getByText("100%", { exact: true })).toBeVisible();
  // Even-numbered left pages and arbitrary spread starts.
  await page.getByRole("button", { name: "Two-page view", exact: true }).tap();
  await expect(
    page.getByLabel("Score PDF page 2", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("First displayed page").fill("1");
  await expect(
    page.getByLabel("Score PDF page 1", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("First displayed page").fill("2");
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible();
  // Multiple pedal commands in one poll must all be applied, in order.
  await page.getByRole("button", { name: "Two-page view", exact: true }).tap();
  await page.getByLabel("First displayed page").fill("1");
  let sent = false;
  await page.route("**/api/page-commands?*", (route) => {
    if (sent) return route.fulfill({ json: [] });
    sent = true;
    return route.fulfill({
      json: [
        { id: 9999991, action: "next" },
        { id: 9999992, action: "next" },
      ],
    });
  });
  await expect.poll(() => sent).toBe(true);
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("First displayed page").fill("2");
  await page
    .getByRole("button", { name: "Enter app fullscreen", exact: true })
    .tap();
  await expect(
    page.getByRole("button", { name: "Exit app fullscreen", exact: true }),
  ).toBeVisible();
  if (
    await page
      .getByRole("button", { name: "Hide practice controls", exact: true })
      .isVisible()
  )
    await page
      .getByRole("button", { name: "Hide practice controls", exact: true })
      .tap();
  await page
    .getByRole("button", { name: "One / two pages", exact: true })
    .tap();
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: `/tmp/chopin-fullscreen-${page.viewportSize()!.width}.png`,
  });
  await page.getByRole("button", { name: "Options", exact: true }).tap();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "Save settings", exact: true }).tap();
  await page
    .getByRole("button", { name: "One / two pages", exact: true })
    .tap();
  await page
    .getByRole("button", { name: "Exit app fullscreen", exact: true })
    .tap();
  await page.waitForTimeout(650);
  await page.reload();
  await expect(
    page.getByLabel("Score PDF page 1", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("100%", { exact: true })).toBeVisible();
  await page.screenshot({ path: "/tmp/chopin-practice.png", fullPage: true });
  let pdfRequests = 0;
  page.on("request", (request) => {
    if (request.url().includes("/api/volumes/nocturnes/pdf")) pdfRequests++;
  });
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  await page.getByRole("button", { name: "Practice", exact: true }).tap();
  await expect(
    page.getByLabel("Score PDF page 1", { exact: true }),
  ).toBeVisible();
  expect(pdfRequests).toBe(0);
  // A manual turn delays an outstanding automatic request, then following resumes.
  const previousSettings = await (
    await page.request.get("/api/settings")
  ).json();
  await page.route("**/api/live", (route) =>
    route.fulfill({
      json: {
        enabled: true,
        stable: true,
        piece_id: "n9-1",
        measure: 5,
        confidence: 1,
        page_request: { id: 12345, piece_id: "n9-1", page: 3 },
      },
    }),
  );
  await page.request.put("/api/settings", {
    data: { ...previousSettings, live_enabled: true, live_auto_turn: true },
  });
  await page.reload();
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("First displayed page").fill("2");
  await expect(
    page.getByLabel("Score PDF page 2", { exact: true }),
  ).toBeVisible();
  await page.waitForTimeout(1100);
  await expect(
    page.getByLabel("Score PDF page 2", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByLabel("Score PDF page 3", { exact: true }),
  ).toBeVisible({ timeout: 12000 });
  await page.request.put("/api/settings", { data: previousSettings });
});

test("closing the frontend preserves recording; shutdown requires confirmation", async ({
  context,
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("checkbox", { name: "Record laptop microphone" })
    .uncheck();
  await page.getByRole("button", { name: "Record session", exact: true }).tap();
  await expect(
    page.getByText("Session recording", { exact: true }),
  ).toBeVisible();
  await page.close();
  const reopened = await context.newPage();
  await reopened.goto("/");
  await expect(
    reopened.getByText("Session recording", { exact: true }),
  ).toBeVisible();
  await reopened
    .getByRole("button", { name: "Shut down Chopin Studio", exact: true })
    .tap();
  await expect(
    reopened.getByRole("dialog", {
      name: "Shut down Chopin Studio",
      exact: true,
    }),
  ).toBeVisible();
  await reopened.screenshot({
    path: `/tmp/chopin-shutdown-${reopened.viewportSize()!.width}.png`,
  });
  await reopened
    .getByRole("button", { name: "Keep running", exact: true })
    .tap();
  await expect(reopened.getByRole("dialog")).toHaveCount(0);
  expect(
    (await (await context.request.get("/api/status")).json()).active,
  ).toBeTruthy();
  // Mock process exit here so the shared test server stays available for other tests.
  await reopened.route("**/api/shutdown", async (route) => {
    expect(route.request().headers()["x-chopin-shutdown"]).toBe("1");
    const saved = await context.request.post("/api/record/stop");
    expect(saved.ok()).toBeTruthy();
    await reopened.route("**/api/status", (route) =>
      route.abort("connectionrefused"),
    );
    await route.fulfill({ json: { ok: true } });
  });
  await reopened
    .getByRole("button", { name: "Shut down Chopin Studio", exact: true })
    .tap();
  await reopened
    .getByRole("button", { name: "Save & shut down", exact: true })
    .tap();
  await expect(
    reopened.getByRole("heading", {
      name: "Chopin Studio is shut down",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    reopened.getByRole("button", { name: "Record session", exact: true }),
  ).toHaveCount(0);
});

test("fullscreen practice keeps recording controls accessible by touch", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("checkbox", { name: "Record laptop microphone" })
    .uncheck();
  await page
    .getByRole("button", { name: "Enter app fullscreen", exact: true })
    .tap();
  await expect(page.locator(".sidebar")).toBeVisible();
  await page
    .getByRole("button", { name: "Hide practice controls", exact: true })
    .tap();
  await expect(page.locator(".floating-status")).toBeVisible();
  await page.getByRole("button", { name: "Record session", exact: true }).tap();
  await expect(page.locator(".floating-status")).toContainText("Recording");
  await page.getByRole("button", { name: "Stop session", exact: true }).tap();
  await page.getByRole("button", { name: "Keep recording", exact: true }).tap();
  await page.getByRole("button", { name: "Stop session", exact: true }).tap();
  await page.getByRole("button", { name: "Stop & save session" }).tap();
  await expect(
    page.getByRole("link", { name: "Export original MIDI" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Exit app fullscreen", exact: true })
    .tap();
});
