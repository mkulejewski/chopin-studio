import { expect, test } from "@playwright/test";

test("Learning toggles a manual hand flag and previews a portable import without advancing", async ({
  page,
  request,
}) => {
  await request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
  await request.put("/api/learning/e25-1/hand", { data: { hand: "right" } });
  await request.put("/api/learning/e25-1/manual/0", {
    data: { learnt: false },
  });
  const initial = await (await request.get("/api/learning/e25-1")).json();
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  const { start, end } = initial.profile.chunks[0];
  const mark = page.getByRole("button", {
    name: `Mark as learnt for measures ${start}–${end}`,
    exact: true,
  });
  const reverse = page.getByRole("button", {
    name: `Mark as unlearnt for measures ${start}–${end}`,
    exact: true,
  });
  const tiles = page.locator(".learning-chunk-card");
  const card = tiles.first();
  await expect(page.getByText("Mark as learnt", { exact: true })).toHaveCount(
    1,
  );
  await expect(page.getByText("Mark as unlearnt", { exact: true })).toHaveCount(
    1,
  );
  await mark.scrollIntoViewIfNeeded();
  const action = (await mark.boundingBox())!;
  const tile = (await card.boundingBox())!;
  const nextTile = (await tiles.nth(1).boundingBox())!;
  expect(action.width).toBeGreaterThanOrEqual(44);
  expect(action.height).toBeGreaterThanOrEqual(44);
  expect(tile.height).toBeLessThanOrEqual(52);
  const grid = (await page.locator(".learning-chunks").boundingBox())!;
  expect(action.x + action.width).toBeLessThanOrEqual(grid.x + grid.width);
  if (grid.width >= 230) expect(nextTile.y).toBe(tile.y);
  await mark.tap();
  await expect(reverse).toBeVisible();
  await expect(card.locator("small")).toHaveText("Learnt");
  const progress = await (
    await request.get("/api/learning/progress/export")
  ).json();
  expect(progress.changes.at(-1).target.hand).toBe("right");
  expect(progress.changes.at(-1).learnt).toBe(true);
  await reverse.press("Enter");
  await expect(mark).toBeVisible();
  await page.getByText("Learning progress import and export").click();
  await page
    .locator('input[type="file"][accept="application/json,.json"]')
    .setInputFiles({
      name: "chopin-learning-progress-v1.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(progress)),
    });
  await page.getByRole("button", { name: "Merge compatible progress" }).click();
  await expect(page.getByText("Imported 0 compatible changes.")).toBeVisible();
  const final = await (await request.get("/api/learning/e25-1")).json();
  expect(final.profile.stage_index).toBe(initial.profile.stage_index);
  expect(final.manual_chunks[0].learnt).toBe(false);
  await request.put("/api/learning/e25-1/hand", {
    data: {
      hand: initial.profile.hand === "right" ? "both" : initial.profile.hand,
    },
  });
});

test("finished review shows the measure for extra notes", async ({
  page,
  request,
}) => {
  await request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
  await page.route("**/api/learning/e25-1", async (route) => {
    const response = await route.fetch();
    const snapshot = await response.json();
    snapshot.history = [
      {
        id: "synthetic-review",
        target: { ...snapshot.target, kind: "review" },
        result: {
          notice: "Review the note differences.",
          error_count: 3,
          errors: [
            { kind: "extra", name: "F3", pitch: 53, measure: 7 },
            { kind: "extra", name: "G3", pitch: 55, measure_boundary: [7, 8] },
            { kind: "extra", name: "A3", pitch: 57 },
          ],
        },
      },
    ];
    await route.fulfill({ response, json: snapshot });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(page.getByText("Extra F3 · measure 7")).toBeVisible();
  await expect(
    page.getByText("Extra G3 · between measures 7 and 8"),
  ).toBeVisible();
  await expect(page.getByText("Extra A3 · measure uncertain")).toBeVisible();
});

test("the bookmark clears a learnt chunk with a completed recall stage", async ({
  page,
  request,
}) => {
  const base = "/api/learning/e25-1";
  await request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
  const initial = await (await request.get(base)).json();
  const { start, end } = initial.profile.chunks[0];
  const stage = initial.stages.find(
    (candidate: { kind: string; chunk: number }) =>
      candidate.kind === "hidden" && candidate.chunk === 0,
  );
  let learnt = true;
  await page.route(/\/api\/learning\/e25-1(?:\/manual\/0)?$/, async (route) => {
    if (route.request().method() === "PUT") {
      expect(route.request().postDataJSON()).toEqual({ learnt: false });
      learnt = false;
    }
    await route.fulfill({
      json: {
        ...initial,
        ready: true,
        profile: { ...initial.profile, completed: [stage.id] },
        manual_chunks: initial.manual_chunks.map(
          (flag: { learnt: boolean }, index: number) =>
            index ? flag : { learnt, review: false },
        ),
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).tap();
  const tile = page.locator(".learning-chunk-card").first();
  await expect(tile.locator("small")).toHaveText("Learnt");
  await expect(
    tile.getByRole("button", { name: /Review learned chunk/ }),
  ).toBeVisible();
  await tile
    .getByRole("button", {
      name: `Mark as unlearnt for measures ${start}–${end}`,
    })
    .tap();
  await expect(tile.locator("small")).toHaveText("Unlearnt");
  await expect(
    tile.getByRole("button", { name: /Review learned chunk/ }),
  ).toHaveCount(0);
  await expect(
    tile.getByRole("button", {
      name: `Mark as learnt for measures ${start}–${end}`,
    }),
  ).toBeVisible();
});
