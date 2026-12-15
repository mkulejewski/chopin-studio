import { expect, test } from "@playwright/test";

const endpoint = "/api/usage-study";
const learning = "/api/learning/e25-1";

test("opt in, measure Learning controls and completed paths, pause and clear", async ({
  page,
}) => {
  const state = await (await page.request.get(learning)).json();
  state.ready = true;
  state.history = [];
  state.pending_at = null;
  state.review.active = false;
  state.review.learned_passages = [[0, 2]];
  state.review.learned_last_page = [0, 2];
  state.manual_chunks[0].learnt = true;
  const assignment = state.target;
  let rejectReview = true;
  await page.route("**" + learning + "{,/**}", async (route) => {
    const path = new URL(route.request().url()).pathname.slice(learning.length);
    if (path === "/review") {
      if (rejectReview) {
        rejectReview = false;
        await route.fulfill({
          status: 400,
          json: { detail: "Synthetic review failure" },
        });
        return;
      }
      state.review.active = true;
      state.target = { ...assignment, kind: "review" };
      state.active = { id: "generated", target: state.target, assisted: false };
    } else if (path === "/review/leave") {
      state.review.active = false;
      state.target = assignment;
      state.active = null;
    } else if (path !== "" && path !== "/open") {
      return route.continue();
    }
    await route.fulfill({ json: state });
  });

  await page.goto("/");
  await expect(page).toHaveTitle("Chopin Studio");
  await page.getByRole("button", { name: "Library", exact: true }).click();
  expect(await (await page.request.get(endpoint + "/report")).json()).toEqual({
    actions: {},
    panels: {},
    tasks: {},
  });
  const settings = () =>
    page.getByRole("button", { name: "Settings & devices" }).click();
  const close = () =>
    page.getByRole("button", { name: "Close dialog" }).click();
  const study = page.getByRole("region", { name: "Local usage study" });
  const toggle = study.getByRole("switch", { name: "Collect usage analytics" });
  const openReport = () =>
    study.getByText("Usage report", { exact: true }).click();
  await settings();
  await expect(study.getByText("Collection off")).toBeVisible();
  await expect(toggle).not.toBeChecked();
  await toggle.tap();
  await expect(toggle).toBeChecked();
  await expect(study.getByText("Collecting on this device")).toBeVisible();
  await page.reload();
  await settings();
  await expect(toggle).toBeChecked();
  await close();

  await page.getByRole("button", { name: "Learning", exact: true }).tap();
  await page.getByText("Review selected chunks", { exact: true }).click();
  await page
    .getByRole("group", { name: "Choose learned chunks" })
    .getByRole("checkbox")
    .first()
    .check();
  const start = page.getByRole("button", { name: "Start selected review" });
  await start.tap();
  await expect(page.getByText("Synthetic review failure")).toBeVisible();
  await start.tap();
  await page
    .getByRole("button", { name: "Return to learning", exact: true })
    .tap();
  await expect(
    page.getByRole("button", { name: "Start attempt", exact: true }),
  ).toBeVisible();
  await settings();
  await expect(toggle).toBeEnabled();
  await openReport();
  await expect(
    study.getByText("Return to the lesson", { exact: true }),
  ).toBeVisible();
  const report = await (await page.request.get(endpoint + "/report")).json();
  expect(report.actions).toMatchObject({
    "nav-learning": 1,
    "review-selected": 2,
    "review-return": 1,
  });
  expect(report.panels.learning).toBeGreaterThan(0);
  expect(report.panels["learning-review"]).toBeGreaterThan(0);
  expect(report.tasks["open-review"]).toMatchObject({
    completed: 1,
    median_presses: 4,
    median_changes: 1,
  });
  expect(report.tasks["return-to-learning"].paths).toEqual([
    {
      screens: ["learning-review", "learning"],
      controls: ["review-return"],
      count: 1,
    },
  ]);

  await page.setViewportSize({ width: 820, height: 1000 });
  await toggle.tap();
  await expect(toggle).not.toBeChecked();
  await expect(study.getByText("Collection off")).toBeVisible();
  await page.reload();
  await settings();
  await expect(toggle).toBeEnabled();
  await expect(toggle).not.toBeChecked();
  await close();
  await page.getByRole("button", { name: "Progress", exact: true }).click();
  await settings();
  await expect(toggle).toBeEnabled();
  await openReport();
  await expect(
    study.getByRole("button", { name: "Clear history" }),
  ).toBeEnabled();
  const paused = await (await page.request.get(endpoint + "/report")).json();
  expect(paused.actions["nav-progress"]).toBeUndefined();
  await study.getByRole("button", { name: "Clear history" }).tap();
  await study.getByRole("button", { name: "Clear usage history" }).tap();
  await expect(study.getByText("No completed tasks yet.")).toBeVisible();
  expect(await (await page.request.get(endpoint + "/report")).json()).toEqual({
    actions: {},
    panels: {},
    tasks: {},
  });
});
