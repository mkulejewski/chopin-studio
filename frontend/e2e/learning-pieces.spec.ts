import { test, expect } from "@playwright/test";
import { scorePdf } from "./pdf-fixture";
const base = "/api/learning/p53";
test.afterEach(async ({ request }) => {
  await request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
});
test("Library links open the matching Learning lesson", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.getByRole("button", { name: "All", exact: true }).click();
  const catalogue = await (await page.request.get("/api/learning")).json();
  const library = await (await page.request.get("/api/library")).json();
  const lessonIds = catalogue.pieces.map(
    (piece: { piece_id: string }) => piece.piece_id,
  );
  await expect(
    page.getByRole("button", { name: "Open in Learning", exact: true }),
  ).toHaveCount(lessonIds.length);
  for (const piece of library.pieces) {
    await expect(
      page.locator(`[data-piece-id="${piece.id}"]`).getByRole("button", {
        name: "Open in Learning",
        exact: true,
      }),
    ).toHaveCount(lessonIds.includes(piece.id) ? 1 : 0);
  }
  // Both directions must override the previously selected lesson.
  for (const pieceId of ["p53", "n15-1", "e25-1"]) {
    const card = page.locator(`[data-piece-id="${pieceId}"]`);
    const button = card.getByRole("button", {
      name: "Open in Learning",
      exact: true,
    });
    await button.scrollIntoViewIfNeeded();
    const bounds = await button.boundingBox();
    const cardBounds = await card.boundingBox();
    expect(bounds!.x).toBeGreaterThanOrEqual(cardBounds!.x);
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(
      cardBounds!.x + cardBounds!.width,
    );
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(
      page.viewportSize()!.width,
    );
    await button.click();
    await expect(
      page.getByRole("combobox", { name: "Learning piece", exact: true }),
    ).toHaveValue(pieceId);
    expect(
      (await (await page.request.get("/api/learning")).json()).selected_piece,
    ).toBe(pieceId);
    expect(
      (await (await page.request.get("/api/status")).json()).active,
    ).toBeNull();
    if (pieceId === "n15-1") {
      await expect(
        page.getByRole("button", { name: "Mark as learnt for measures 0–4" }),
      ).toBeVisible();
      await expect(
        page.getByRole("button", { name: "Mark as learnt for measures 71–74" }),
      ).toBeVisible();
      await expect(
        page.getByText("Proposed section progression", { exact: true }),
      ).toBeVisible();
      await page.getByText("Lesson tools", { exact: true }).click();
      await page
        .getByText("Lesson analysis & edition evidence", { exact: true })
        .click();
      await expect(
        page.getByRole("link", {
          name: "Download the unmeasured pitch/attack study (MusicXML)",
          exact: true,
        }),
      ).toHaveAttribute(
        "href",
        "/api/learning/n15-1/reference?format=musicxml",
      );
    }
    await page.getByRole("button", { name: "Library", exact: true }).click();
  }
});

test("a failed Library lesson selection keeps Library open", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.getByRole("button", { name: "All", exact: true }).click();
  await page.route("**/api/learning/selection", (route) =>
    route.fulfill({
      status: 409,
      json: { detail: "Lesson selection unavailable" },
    }),
  );
  await page
    .locator('[data-piece-id="p53"]')
    .getByRole("button", {
      name: "Open in Learning",
      exact: true,
    })
    .click();
  await expect(
    page.getByText("Lesson selection unavailable", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Your score library." }),
  ).toBeVisible();
  await expect(
    page.locator('[data-piece-id="p53"]').getByRole("button", {
      name: "Open in Learning",
      exact: true,
    }),
  ).toBeEnabled();
});

test("Nocturne's revised defaults can be loaded into a saved chunk map", async ({
  page,
}) => {
  const path = "/api/learning/n15-1";
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "n15-1" },
  });
  const { profile } = await (await page.request.get(path)).json();
  const [first, ...rest] = profile.chunks;
  const saved = await page.request.put(path, {
    data: {
      config: profile.config,
      chunks: [{ ...first, end: 2 }, { ...first, start: 3 }, ...rest],
    },
  });
  expect(saved.ok()).toBe(true);
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Learning piece" })
    .selectOption("n15-1");
  const editor = page.getByRole("button", { name: "Learning settings" });
  await editor.click();
  const ranges = page.getByRole("textbox", {
    name: "Chunk ranges (printed measures)",
  });
  await expect(ranges).toHaveValue(/^0-2, 3-4,/);
  const loadDefaults = page.getByRole("button", {
    name: "Load default chunk ranges",
  });
  await loadDefaults.click();
  await expect(ranges).toHaveValue(/^0-4, 5-8,/);
  await expect(loadDefaults).toBeDisabled();
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await editor.click();
  await expect(ranges).toHaveValue(/^0-2, 3-4,/);
  await loadDefaults.click();
  await page.getByRole("button", { name: "Save routine" }).click();
  await expect(
    page.getByRole("button", { name: "Mark as learnt for measures 0–4" }),
  ).toBeVisible();
  await editor.click();
  await expect(loadDefaults).toBeVisible();
  await expect(loadDefaults).toBeDisabled();
});

test("Nocturne opens all learned passages and offers the full ending and selected chunks", async ({
  page,
}) => {
  const path = "/api/learning/n15-1";
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "n15-1" },
  });
  const snapshot = await (await page.request.get(path)).json();
  // The backend regression plays the actual ranges. Here a synthetic snapshot
  // exercises the touch controls without treating a substitute PDF as reviewed.
  snapshot.ready = true;
  snapshot.review.learned_passages = [
    [0, 24],
    [49, 74],
  ];
  snapshot.manual_chunks = snapshot.profile.chunks.map(
    ({ start, end }: { start: number; end: number }) => ({
      learnt: end <= 24 || start >= 49,
      review: false,
    }),
  );
  const defaultReview = {
    ...snapshot.target,
    start: 0,
    end: 24,
    kind: "review",
    review_mode: "learned-passages",
    passage_number: 1,
    passage_count: 2,
  };
  await page.route(`**${path}/open`, (route) => {
    snapshot.review.active = true;
    snapshot.target = defaultReview;
    snapshot.active = null;
    return route.fulfill({ json: { opened: true } });
  });
  await page.route(`**${path}`, (route) => route.fulfill({ json: snapshot }));
  await page.route(`**${path}/review`, (route) => {
    if (snapshot.target.review_complete) {
      snapshot.target = {
        ...defaultReview,
        start: 0,
        end: 4,
        review_mode: "selected-chunks",
      };
      snapshot.active = { id: "repeated-take", target: snapshot.target };
    }
    return route.fulfill({ json: snapshot });
  });
  await page.goto("/");
  const learning = page.getByRole("button", { name: "Learning", exact: true });
  const opening = page.waitForRequest(`**${path}/open`);
  await learning.click();
  expect((await opening).method()).toBe("POST");

  const controls = page.getByRole("complementary", {
    name: "Learning controls",
  });
  await expect(
    controls.getByText("All learned passages · passage 1 of 2"),
  ).toBeVisible();
  await expect(
    controls.getByRole("button", { name: "Start review", exact: true }),
  ).toBeVisible();
  await expect(
    controls.getByRole("button", { name: "Finish & evaluate" }),
  ).toHaveCount(0);
  const passages = controls.getByRole("group", { name: "Learned passages" });
  await expect(
    passages.getByRole("button", { name: "Review all learned passages" }),
  ).toBeVisible();
  const disclosure = passages.getByText("Review selected chunks", {
    exact: true,
  });
  const picker = passages.getByRole("group", { name: "Choose learned chunks" });
  await expect(disclosure).toBeVisible();
  await expect(picker).toHaveCount(0);
  await expect(
    passages.getByRole("button", { name: "Review Pickup–24" }),
  ).toBeVisible();
  const selected = passages.getByRole("button", {
    name: "Review 49–74",
    exact: true,
  });
  await expect(selected).toBeVisible();
  await selected.scrollIntoViewIfNeeded();
  const button = (await selected.boundingBox())!;
  const panel = (await controls.boundingBox())!;
  expect(button.x).toBeGreaterThanOrEqual(panel.x);
  expect(button.x + button.width).toBeLessThanOrEqual(
    Math.min(panel.x + panel.width, page.viewportSize()!.width),
  );
  expect(button.height).toBeGreaterThanOrEqual(44);
  const [selectedRequest] = await Promise.all([
    page.waitForRequest((request) => request.url().endsWith(`${path}/review`)),
    selected.tap(),
  ]);
  expect(selectedRequest.postDataJSON()).toEqual({
    mode: "learned-passage",
    passage_start: 49,
  });

  await page.getByRole("button", { name: "Enter score fullscreen" }).tap();
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement?.className))
    .toContain("learning-workspace");
  await expect(
    passages.getByRole("button", { name: /Review last page/ }),
  ).toHaveCount(0);
  const [allRequest] = await Promise.all([
    page.waitForRequest((request) => request.url().endsWith(`${path}/review`)),
    controls.getByRole("button", { name: "Review all learned passages" }).tap(),
  ]);
  expect(allRequest.postDataJSON()).toEqual({ mode: "learned-passages" });
  await disclosure.scrollIntoViewIfNeeded();
  expect((await disclosure.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  await expect(picker).toHaveCount(0);
  await disclosure.tap();
  const startSelected = picker.getByRole("button", {
    name: "Start selected review",
  });
  await expect(startSelected).toBeDisabled();
  await picker.getByRole("checkbox", { name: "71–74", exact: true }).check();
  await picker.getByRole("checkbox", { name: "Pickup–4", exact: true }).check();
  await expect(
    picker.getByRole("checkbox", { name: "5–8", exact: true }),
  ).not.toBeChecked();
  await expect(picker.getByRole("checkbox", { name: /^25/ })).toHaveCount(0);
  await disclosure.tap();
  await expect(picker).toHaveCount(0);
  await expect(selected).toBeVisible();
  await disclosure.tap();
  await expect(
    picker.getByRole("checkbox", { name: "71–74", exact: true }),
  ).toBeChecked();
  const [chunksRequest] = await Promise.all([
    page.waitForRequest((request) => request.url().endsWith(`${path}/review`)),
    startSelected.tap(),
  ]);
  const selection = {
    mode: "selected-chunks",
    chunk_indices: [0, snapshot.profile.chunks.length - 1],
    generation: snapshot.profile.generation,
  };
  expect(chunksRequest.postDataJSON()).toEqual(selection);

  const repeat = controls.getByRole("button", {
    name: "Repeat selected review",
  });
  await expect(repeat).toHaveCount(0);
  await disclosure.tap();
  await expect(picker).toHaveCount(0);
  // Simulate the final passage finishing without requiring a piano or a score scan.
  snapshot.target = {
    ...defaultReview,
    start: 71,
    end: 74,
    review_mode: "selected-chunks",
    passage_number: 2,
    review_complete: true,
    review_chunk_indices: selection.chunk_indices,
  };
  await expect(controls.getByText("Selected chunks reviewed.")).toBeVisible();
  const [repeatRequest] = await Promise.all([
    page.waitForRequest((request) => request.url().endsWith(`${path}/review`)),
    repeat.tap(),
  ]);
  expect(repeatRequest.postDataJSON()).toEqual(selection);
  await expect(
    controls.getByText("Measures Pickup–4", { exact: true }),
  ).toBeVisible();
  await expect(
    controls.getByRole("button", { name: "Finish & evaluate" }),
  ).toBeVisible();
  await expect(repeat).toHaveCount(0);
  await page.getByRole("button", { name: "Exit score fullscreen" }).tap();
  await page.getByRole("button", { name: "Practice", exact: true }).click();
  const reopening = page.waitForRequest(`**${path}/open`);
  await learning.click();
  expect((await reopening).method()).toBe("POST");
  await expect(
    controls.getByText("All learned passages · passage 1 of 2"),
  ).toBeVisible();
});

test("finished passage review compares the saved takes in score order", async ({
  page,
}) => {
  const path = "/api/learning/n15-1";
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "n15-1" },
  });
  const state = await (await page.request.get(path)).json();
  const takes = [
    { id: "opening", session_id: "opening-midi", start: 0, end: 24, count: 8 },
    { id: "ending", session_id: "ending-midi", start: 49, end: 74, count: 20 },
  ];
  state.review_passage_attempts = takes.map((take, index) => ({
    id: take.id,
    session_id: take.session_id,
    status: "evaluated",
    target: {
      ...state.target,
      id: take.id,
      kind: "review",
      review_mode: "learned-passages",
      start: take.start,
      end: take.end,
    },
    result: {
      passed: index === 1,
      errors: index === 0 ? [{ kind: "extra", name: "C4", measure: 2 }] : [],
      error_count: index === 0 ? 1 : 0,
      played_attacks: take.count,
    },
  }));
  state.history = [state.review_passage_attempts[1]];
  state.target = { ...state.history[0].target, review_complete: true };
  state.ready = state.automatic_ready = state.review.active = true;
  state.active = state.pending_at = null;
  await page.route(`**${path}`, (route) => route.fulfill({ json: state }));
  await page.route(new RegExp(`${path}/attempts/[^/]+/staves`), (route) => {
    const url = new URL(route.request().url());
    const id = url.pathname.split("/").at(-2);
    const take = takes.find((entry) => entry.id === id)!;
    const measure = Number(url.searchParams.get("first_measure"));
    return route.fulfill({
      json: {
        attempt_id: id,
        active: false,
        expected_visible: true,
        played_attacks: take.count,
        groups: [
          {
            measure,
            beat: measure === 0 ? -1 : (measure - 1) * 4,
            time: null,
            expected: [60],
            observed: id === "opening" ? [61] : [60],
          },
        ],
        first_measure: measure,
        last_measure: measure,
        range_start: take.start,
        range_end: take.end,
      },
    });
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(page.getByText("Passage review complete")).toBeVisible();
  const picker = page.getByRole("combobox", { name: "Review passage" });
  await expect(picker.locator("option")).toHaveText([
    "Passage 1 of 2 · Measures Pickup–24",
    "Passage 2 of 2 · Measures 49–74",
  ]);
  const staff = page.getByRole("region", { name: "Learning staff comparison" });
  await expect(staff.getByText("Played versus expected notes")).toBeVisible();
  await expect(
    staff.getByRole("img", { name: "Expected and played notes on staves" }),
  ).toBeVisible();
  await expect(staff.getByText("8 played attacks · pickup")).toBeVisible();
  await expect(page.getByText("Extra C4 · measure 2")).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Download this attempt’s MIDI" }),
  ).toHaveAttribute("href", "/api/sessions/opening-midi/midi");
  await staff.getByRole("button", { name: "Next measure" }).click();
  await expect(staff.getByText("8 played attacks · measure 1")).toBeVisible();

  await picker.selectOption("ending");
  await expect(staff.getByText("20 played attacks · measure 49")).toBeVisible();
  await expect(page.getByText("Extra C4 · measure 2")).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "Download this attempt’s MIDI" }),
  ).toHaveAttribute("href", "/api/sessions/ending-midi/midi");
  await picker.selectOption("opening");
  await expect(staff.getByText("8 played attacks · pickup")).toBeVisible();
  await expect(page.getByText("Extra C4 · measure 2")).toBeVisible();
});

test("Heroic restores its separate routine, hand and startup selection", async ({
  page,
}) => {
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
  const aeolian = await (await page.request.get("/api/learning/e25-1")).json();
  await page.request.put("/api/learning/e25-1", {
    data: { config: { ...aeolian.profile.config, visible: 2 } },
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Learning piece", exact: true })
    .selectOption("p53");
  await expect(
    page.getByText("Heroic Polonaise · Op. 53", { exact: true }).first(),
  ).toBeVisible();
  await expect(
    page.getByText("Proposed section progression", { exact: true }),
  ).toBeVisible();
  expect((await (await page.request.get(base)).json()).automatic_ready).toBe(
    true,
  );
  await page
    .getByRole("combobox", { name: "Practice hands", exact: true })
    .selectOption("left");
  const heroic = await (await page.request.get(base)).json();
  await page.request.put(base, {
    data: { config: { ...heroic.profile.config, visible: 4 } },
  });
  await page.reload();
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Learning", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("combobox", { name: "Learning piece", exact: true }),
  ).toHaveValue("p53");
  await expect(
    page.getByRole("combobox", { name: "Practice hands", exact: true }),
  ).toHaveValue("left");
  await page
    .getByRole("button", { name: "Learning settings", exact: true })
    .click();
  await expect(
    page.getByRole("spinbutton", { name: "Visible repetitions", exact: true }),
  ).toHaveValue("4");
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Learning piece", exact: true })
    .selectOption("e25-1");
  await page
    .getByRole("button", { name: "Learning settings", exact: true })
    .click();
  await expect(
    page.getByRole("spinbutton", { name: "Visible repetitions", exact: true }),
  ).toHaveValue("2");
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Learning piece", exact: true })
    .selectOption("p53");
  await expect(
    page.getByRole("combobox", { name: "Practice hands", exact: true }),
  ).toHaveValue("left");
});
test("Heroic scan layout and score fullscreen keep controls within the viewport", async ({
  page,
}) => {
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "p53" },
  });
  await page.request.post("/api/volumes/polonaises/pdf", {
    multipart: {
      file: {
        name: "synthetic-polonaises.pdf",
        mimeType: "application/pdf",
        buffer: scorePdf(73, true),
      },
    },
  });
  // Only the UI readiness flag is mocked for this original synthetic PDF.
  // The backend hash gate remains intact; no test take is started.
  await page.route("**/api/learning/p53", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    await route.fulfill({
      response,
      json: {
        ...data,
        ready: true,
        source_notice: "Synthetic layout fixture; no edition approval",
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(page.locator(".learning canvas").first()).toBeVisible();
  const picker = await page
    .getByRole("combobox", { name: "Learning piece", exact: true })
    .boundingBox();
  expect(picker!.x + picker!.width).toBeLessThanOrEqual(
    page.viewportSize()!.width,
  );
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .click();
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement?.className))
    .toContain("learning-workspace");
  const controls = page.getByRole("complementary", {
    name: "Learning controls",
    exact: true,
  });
  await expect(
    controls.getByRole("button", { name: "Start attempt", exact: true }),
  ).toBeVisible();
  await expect(
    controls.getByText("Study with the score", { exact: true }),
  ).toBeVisible();
  await expect(
    page.locator(".learning .score-render-status"),
  ).not.toBeVisible();
  const bounds = await controls.boundingBox();
  expect(bounds!.x).toBeGreaterThanOrEqual(0);
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(
    page.viewportSize()!.width + 1,
  );
  expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(
    page.viewportSize()!.height + 1,
  );
  await page.screenshot({
    path: test.info().outputPath("heroic-fullscreen.png"),
  });
  await page
    .getByRole("button", { name: "Exit score fullscreen", exact: true })
    .click();
  expect((await page.request.post(base + "/start")).status()).toBe(400);
});

test("middle pedal starts reviews from the beginning by default and remembers its action", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  const practice = page.getByText("Practice options", { exact: true });
  await practice.click();
  const action = page.getByRole("combobox", {
    name: "Middle pedal during reviews",
  });
  await expect(action).toHaveValue("beginning");
  await action.selectOption("measure");
  await page.reload();
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await practice.click();
  await expect(action).toHaveValue("measure");
  await action.selectOption("beginning");
  await page
    .getByRole("checkbox", { name: "Middle pedal: repeat attempt" })
    .uncheck();
  await expect(action).toBeDisabled();
});
