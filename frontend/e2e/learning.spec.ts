import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { scorePdf } from "./pdf-fixture";
const base = "/api/learning/e25-1";
const config = {
  visible: 2,
  hidden: 1,
  connections: 1,
  auto_continue: true,
  auto_finish: true,
};
function midi(complete: boolean, limit?: number) {
  const b = JSON.parse(
    readFileSync(
      new URL(
        "../../backend/chopin/learning_data/aeolian_harp_etude_op25_no1.json",
        import.meta.url,
      ),
      "utf8",
    ),
  );
  const events = new Map<string, { m: number; beat: number; p: number }>();
  for (const m of b.measures.filter((m: any) => m.number <= 2))
    for (const staff of m.staves)
      for (const [pos, pitches] of staff) {
        const [n, d = "1"] = pos.split("/");
        for (const p of pitches)
          events.set(`${m.number}:${pos}:${p}`, {
            m: m.number,
            beat: Number(n) / Number(d),
            p,
          });
      }
  const notes = [...events.values()]
    .sort((a, b) => a.m - b.m || a.beat - b.beat || a.p - b.p)
    .map((e) => e.p);
  if (!complete) notes.pop();
  if (limit !== undefined) notes.splice(limit);
  const track = Buffer.from(
    notes
      .flatMap((p) => [6, 0x90, p, 64, 2, 0x80, p, 0])
      .concat([0, 0xff, 0x2f, 0]),
  );
  const size = Buffer.alloc(4);
  size.writeUInt32BE(track.length);
  return Buffer.concat([
    Buffer.from("4d546864000000060000000103e84d54726b", "hex"),
    size,
    track,
  ]);
}
async function replay(page: any, id: string) {
  expect(
    (
      await page.request.post("/api/simulation/start", {
        data: { session_id: id, speed: 8 },
      })
    ).ok(),
  ).toBeTruthy();
  await expect
    .poll(
      async () =>
        (await (await page.request.get("/api/status")).json()).simulation,
    )
    .toBe(false);
}

for (const initialKind of ["hidden", "review"] as const) {
  test(`hidden recall keeps the score warm for assisted retakes and hides it for fresh recall (${initialKind}, synthetic score)`, async ({
    page,
  }) => {
    await page.request.post(base + "/pause");
    await page.request.post("/api/learning/selection", {
      data: { piece_id: "e25-1" },
    });
    await page.request.post("/api/volumes/etudes/pdf", {
      multipart: {
        file: {
          name: "synthetic.pdf",
          mimeType: "application/pdf",
          buffer: scorePdf(68),
        },
      },
    });
    // Mock only the Learning controller; the PDF viewer uses a generated blank
    // score. This checks visibility without promoting any real reference.
    const state = await (await page.request.get(base)).json();
    state.ready = true;
    state.target = { ...state.stages[0], kind: initialKind };
    state.pending_at = null;
    state.history = [];
    state.review.active = initialKind === "review";
    state.active = {
      id: "synthetic-0",
      session_id: "synthetic",
      target: state.target,
      assisted: false,
    };
    let retries = 0;
    await page.route("**/api/learning/e25-1{,/**}", async (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith("/staves")) {
        await route.fulfill({
          json: {
            attempt_id: state.active?.id,
            active: true,
            expected_visible: false,
            played_attacks: 0,
            groups: [],
            first_measure: null,
            last_measure: null,
            range_start: null,
            range_end: null,
            notice: "Synthetic test",
            uncertain: false,
          },
        });
        return;
      }
      if (path === base + "/review/leave") {
        state.review.active = false;
        state.active = null;
        state.target = { ...state.target, kind: "visible" };
      } else if (path === base + "/peek") state.active.assisted = true;
      else if (path === base + "/restart-take") {
        state.active.id = `synthetic-${++retries}`;
        if (initialKind === "review") {
          state.target = {
            ...state.target,
            id: "repair-measure-1",
            start: 1,
            end: 2,
            review_measure_retry: true,
          };
          state.active.target = state.target;
        }
      } else if (path === base + "/finish") {
        state.pending_at = Date.now() / 1000 + 2;
        state.active = null;
      } else if (path === base + "/pause") {
        state.pending_at = null;
        state.active = null;
      } else if (path !== base) return route.continue();
      await route.fulfill({ json: state });
    });
    await page.addInitScript(() => {
      (window as any).mistakeTones = 0;
      const oscillator = AudioContext.prototype.createOscillator;
      AudioContext.prototype.createOscillator = function () {
        (window as any).mistakeTones++;
        return oscillator.call(this);
      };
      const canvases: HTMLCanvasElement[] = [];
      (window as any).recallCanvases = canvases;
      const create = document.createElement.bind(document);
      document.createElement = ((
        tag: string,
        options?: ElementCreationOptions,
      ) => {
        const element = create(tag, options);
        if (tag === "canvas") canvases.push(element as HTMLCanvasElement);
        return element;
      }) as typeof document.createElement;
      const context = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (...args: any[]) {
        if (
          (window as any).rejectColdScoreRender &&
          !this.isConnected &&
          this.width > 200
        )
          throw new Error("Unexpected cold PDF render after peek");
        return (context as any).apply(this, args);
      } as typeof context;
    });
    await page.goto("/");
    await page.getByRole("button", { name: "Learning", exact: true }).click();
    await expect(
      page.getByLabel("Score hidden", { exact: true }),
    ).toBeVisible();
    await expect(page.locator(".learning-pdf canvas")).toHaveCount(0);
    // A full-sized painted detached canvas proves rasterisation, not merely a
    // downloaded PDF. Refuse fresh rasterisation to prove peek uses the warm page.
    await expect
      .poll(() =>
        page.evaluate(() =>
          (window as any).recallCanvases.some(
            (canvas: HTMLCanvasElement) =>
              !canvas.isConnected &&
              canvas.width > 200 &&
              canvas.height > 200 &&
              canvas.getContext("2d")!.getImageData(0, 0, 1, 1).data[3] > 0,
          ),
        ),
      )
      .toBe(true);
    await page.evaluate(() => {
      (window as any).rejectColdScoreRender = true;
    });
    await page
      .getByRole("button", { name: "Peek at score", exact: true })
      .click();
    const score = page.getByLabel(`Score PDF page ${state.target_page}`, {
      exact: true,
    });
    await expect(score).toBeVisible();
    for (let retry = 0; retry < 2; retry++) {
      await page
        .getByRole("button", {
          name:
            initialKind === "review" ? "Retake last measure" : "Restart take",
          exact: true,
        })
        .click();
      await expect.poll(() => retries).toBe(retry + 1);
      await expect(
        page.getByRole("button", { name: "Hide score", exact: true }),
      ).toBeVisible();
      await expect(score).toBeVisible();
    }
    if (initialKind === "review") {
      state.active.mistake_detected = true;
      state.active.mistake_measure = 1;
      await expect(page.getByRole("alert")).toContainText("retake measure 1");
      await expect
        .poll(() => page.evaluate(() => (window as any).mistakeTones))
        .toBe(1);
      const interrupted = {
        id: state.active.id,
        target: state.active.target,
        result: { auto_restarted: true, errors: [], error_count: 0 },
        session_id: "synthetic",
        status: "restarted",
      };
      state.history = [interrupted];
      state.active = {
        ...state.active,
        id: "synthetic-auto-retry",
        mistake_detected: false,
      };
      await expect(page.getByRole("alert")).toHaveCount(0);
      await expect(
        page.getByText(
          "Restart from the beginning of measure 1 and continue through measure 2.",
          { exact: false },
        ),
      ).toBeVisible();
      await expect(
        page.getByRole("button", { name: "Start review", exact: true }),
      ).toHaveCount(0);
      await expect(
        page.getByRole("button", { name: "Finish & evaluate", exact: true }),
      ).toBeVisible();
      expect(await page.evaluate(() => (window as any).mistakeTones)).toBe(1);
    }
    await page
      .getByRole("button", { name: "Finish & evaluate", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "Peek at score", exact: true }),
    ).toBeVisible();
    await expect(score).toHaveCount(0);
    await expect(
      page.getByRole("status").filter({
        hasText: /Next (attempt|review) starts in/,
      }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", {
        name: initialKind === "review" ? "Start review" : "Start attempt",
        exact: true,
      }),
    ).toBeDisabled();
    state.pending_at = null;
    state.active = {
      id: "synthetic-fresh",
      session_id: "synthetic-fresh",
      target: state.target,
      assisted: false,
    };
    await expect(
      page.getByRole("button", { name: "Finish & evaluate", exact: true }),
    ).toBeVisible();
    await expect(
      page.getByLabel("Score hidden", { exact: true }),
    ).toBeVisible();
    await expect(score).toHaveCount(0);
    if (initialKind === "review") {
      await page
        .getByRole("button", { name: "Return to learning", exact: true })
        .click();
      await expect(score).toBeVisible();
      await expect(
        page.getByLabel("Score hidden", { exact: true }),
      ).toHaveCount(0);
    }
  });
}

test("Learning refuses an unreviewed PDF and explains model analysis", async ({
  page,
}) => {
  await page.request.post(base + "/pause");
  await page.request.post("/api/volumes/etudes/pdf", {
    multipart: {
      file: {
        name: "unreviewed.pdf",
        mimeType: "application/pdf",
        buffer: scorePdf(68),
      },
    },
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Learning", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("status").filter({ hasText: "This PDF differs" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Start attempt", exact: true }),
  ).toBeDisabled();
  await expect(page.locator(".learning canvas")).toHaveCount(0);
  await page
    .getByText("Lesson analysis & edition evidence", { exact: true })
    .click();
  await expect(
    page.getByText(/Every new proper Learning piece requires/),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Open score library", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Your score library.", exact: true }),
  ).toBeVisible();
});
test("reviewed PDF, auto advancement, peek, note overrule and saved progress", async ({
  page,
}, info) => {
  test.skip(
    !process.env.CHOPIN_LEARNING_PDF,
    "Set CHOPIN_LEARNING_PDF to the reviewed local scan.",
  );
  test.setTimeout(90000);
  await page.request.post(base + "/pause");
  expect(
    (
      await page.request.post("/api/volumes/etudes/pdf", {
        multipart: {
          file: {
            name: "paderewski_etudes.pdf",
            mimeType: "application/pdf",
            buffer: readFileSync(process.env.CHOPIN_LEARNING_PDF!),
          },
        },
      })
    ).ok(),
  ).toBeTruthy();
  await page.request.post(base + "/restart");
  const old = await (await page.request.get(base)).json();
  for (const rule of old.profile.variants)
    await page.request.post(base + "/variants", {
      data: { ...rule, action: "revoke", reason: "Reset test fixture" },
    });
  await page.request.put(base, { data: { config } });
  async function upload(complete: boolean, limit?: number) {
    return (
      await (
        await page.request.post("/api/import/midi", {
          multipart: {
            file: {
              name: "learning.mid",
              mimeType: "audio/midi",
              buffer: midi(complete, limit),
            },
          },
        })
      ).json()
    ).id;
  }
  const complete = await upload(true),
    missing = await upload(false),
    short = await upload(true, 3);
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(
    page.getByLabel("Score PDF page 64", { exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: info.outputPath("visible.png"),
    fullPage: true,
  });
  // Regression: App fullscreen followed by Learning score fullscreen must keep
  // its exit button correct through polling and all notation transitions.
  await page
    .getByRole("button", { name: "Enter app fullscreen", exact: true })
    .tap();
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .tap();
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement?.className))
    .toBe("learning-workspace");
  const workspace = page.locator(".learning-workspace");
  await workspace.evaluate((element) => {
    (element as HTMLElement).dataset.fullscreenToken = "stable";
  });
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Next page", exact: true }).tap();
  await expect(
    page.getByLabel("Score PDF page 65", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "First score page", exact: true })
    .tap();
  await expect(
    page.getByLabel("Score PDF page 64", { exact: true }),
  ).toBeVisible();
  const twoPages = page.getByRole("button", {
    name: "Two-page view",
    exact: true,
  });
  await expect(twoPages).toHaveAttribute("aria-pressed", "false");
  await expect(
    page.locator(".learning .paper-pair canvas:visible"),
  ).toHaveCount(1);
  const layout = await page.evaluate(() => {
    const root = document
      .querySelector(".learning-workspace")!
      .getBoundingClientRect();
    const controls = document
      .querySelector(".learning-control-panel")!
      .getBoundingClientRect();
    const score = document
      .querySelector(".learning-pdf")!
      .getBoundingClientRect();
    return {
      width: root.width,
      controlsLeft: controls.left - root.left,
      scoreRight: score.right - root.left,
      scoreWidth: score.width,
      scoreLeft: score.left - root.left,
      scoreHeight: score.height,
      height: root.height,
    };
  });
  expect(layout.scoreLeft).toBeCloseTo(0, 0);
  expect(layout.scoreWidth / (layout.width - 12)).toBeCloseTo(2 / 3, 2);
  expect(layout.controlsLeft - layout.scoreRight).toBeCloseTo(12, 0);
  expect(layout.scoreHeight).toBeGreaterThan(layout.height * 0.95);
  await expect
    .poll(() =>
      page.evaluate(() => {
        const canvas = document
          .querySelector(".learning .paper-pair canvas")!
          .getBoundingClientRect();
        const stage = document
          .querySelector(".learning .score-stage")!
          .getBoundingClientRect();
        return Math.max(
          canvas.width / stage.width,
          canvas.height / stage.height,
        );
      }),
    )
    .toBeGreaterThan(0.94);
  await twoPages.tap();
  await expect(twoPages).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.locator(".learning .paper-pair canvas:visible"),
  ).toHaveCount(2);
  await twoPages.tap();
  await expect(twoPages).toHaveAttribute("aria-pressed", "false");
  await expect(
    page.locator(".learning .paper-pair canvas:visible"),
  ).toHaveCount(1);
  await page.screenshot({ path: info.outputPath("fullscreen-visible.png") });
  await page.waitForTimeout(2200);
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();

  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  const liveReview = page.getByRole("region", {
    name: "Review this attempt",
    exact: true,
  });
  await expect(
    liveReview.getByRole("heading", {
      name: "Live note comparison",
      exact: true,
    }),
  ).toBeVisible();
  await expect(liveReview.locator(".learning-staves svg").first()).toBeVisible({
    timeout: 15000,
  });
  await expect
    .poll(() =>
      liveReview
        .locator(".learning-staves-scroll")
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
    )
    .toBe(true);
  const initialStaves = await (
    await page.request.get(
      `${base}/attempts/${(await (await page.request.get(base)).json()).active.id}/staves`,
    )
  ).json();
  expect(new Set(initialStaves.groups.map((g: any) => g.measure)).size).toBe(1);
  await replay(page, complete);
  await expect
    .poll(
      async () => (await (await page.request.get(base)).json()).profile.streak,
    )
    .toBe(1);
  await expect(
    page.getByLabel("Score PDF page 64", { exact: true }),
  ).toBeVisible();
  // Wait for the server's NEW recording, not a stale Finish button left by
  // the previous status poll during the two-second review countdown.
  await expect
    .poll(async () => (await (await page.request.get(base)).json()).active)
    .not.toBe(null);
  // Restarting that automatic take is immediate and neutral for the streak.
  const beforeRestart = (await (await page.request.get(base)).json()).active.id;
  await page.getByRole("button", { name: "Restart take", exact: true }).click();
  await expect
    .poll(async () => (await (await page.request.get(base)).json()).active.id)
    .not.toBe(beforeRestart);
  expect((await (await page.request.get(base)).json()).profile.streak).toBe(1);
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  // The next visible attempt starts without leaving fullscreen or pressing Start.
  await expect(
    page.getByRole("button", { name: "Finish & evaluate", exact: true }),
  ).toBeVisible({ timeout: 12000 });
  await replay(page, complete);
  await expect(
    page.getByText("Recall from memory", { exact: true }),
  ).toBeVisible({ timeout: 15000 });
  await page.request.put(base, {
    data: { config: { ...config, auto_continue: false } },
  });
  await expect(page.locator(".learning canvas")).toHaveCount(0);
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement?.className))
    .toBe("learning-workspace");
  await expect(workspace).toHaveAttribute("data-fullscreen-token", "stable");
  await expect(
    workspace.getByRole("button", { name: "Start attempt", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Exit score fullscreen", exact: true })
    .tap();
  await expect
    .poll(() =>
      page.evaluate(
        () => document.fullscreenElement === document.documentElement,
      ),
    )
    .toBe(true);
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .tap();
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: info.outputPath("hidden.png"),
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await replay(page, short);
  await expect(
    liveReview.getByText("3 played attacks · played notes only", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    liveReview
      .getByRole("img", { name: "Played notes on staves", exact: true })
      .locator("svg")
      .first(),
  ).toBeVisible();
  await expect(
    liveReview.getByRole("img", {
      name: "Expected and played notes on staves",
      exact: true,
    }),
  ).toHaveCount(0);
  const hiddenAttempt = (await (await page.request.get(base)).json()).active.id;
  const hiddenNotes = await (
    await page.request.get(`${base}/attempts/${hiddenAttempt}/staves`)
  ).json();
  expect(hiddenNotes.expected_visible).toBe(false);
  expect(
    hiddenNotes.groups.every((group: any) => group.expected.length === 0),
  ).toBe(true);
  await page.getByRole("button", { name: "Restart take", exact: true }).click();
  await page
    .getByRole("button", { name: "Peek at score", exact: true })
    .click();
  await expect(
    page.getByLabel("Score PDF page 64", { exact: true }),
  ).toBeVisible();
  await replay(page, complete);
  await expect(
    page.getByRole("heading", { name: "Assisted recall", exact: true }),
  ).toBeVisible({ timeout: 15000 });
  await expect
    .poll(
      async () =>
        (await (await page.request.get(base)).json()).profile.stage_index,
    )
    .toBe(1);
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await replay(page, missing);
  await page
    .getByRole("button", { name: "Finish & evaluate", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Overrule error", exact: true }),
  ).toHaveCount(1);
  await page
    .getByRole("button", { name: "Count take as remembered", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Counted as remembered", exact: true }),
  ).toBeVisible();
  const accepted = (await (await page.request.get(base)).json()).history[0]
    .result;
  expect(accepted.manual_accepted).toBe(true);
  expect(accepted.passed).toBe(false);
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Overrule error", exact: true })
    .click();
  await page
    .getByLabel("Reason", { exact: true })
    .fill("Omit this particular tone for my hand span.");
  await page
    .getByRole("button", { name: "Save personal note rule", exact: true })
    .click();
  await expect
    .poll(
      async () =>
        (await (await page.request.get(base)).json()).profile.variants.length,
    )
    .toBe(1);
  await expect(
    page.getByText("Study with the score", { exact: true }),
  ).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(
    page.getByText("Personal note rules: 1", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .tap();
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await replay(page, missing);
  await expect
    .poll(
      async () => (await (await page.request.get(base)).json()).profile.streak,
    )
    .toBe(1);
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await replay(page, missing);
  await expect(
    page.getByText("Recall from memory", { exact: true }),
  ).toBeVisible({ timeout: 15000 });
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Pause learning", exact: true })
    .click();
  await expect
    .poll(async () => (await (await page.request.get(base)).json()).active)
    .toBe(null);
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  // Self-assessment may advance without completing the repetition quota.
  await page.getByRole("button", { name: "Next stage", exact: true }).click();
  await expect(
    page.getByText("Study with the score", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Measures 3–4", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Next stage", exact: true }).click();
  await expect(
    page.getByText("Recall from memory", { exact: true }),
  ).toBeVisible();
  await expect(page.locator(".learning canvas")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  const final = await (await page.request.get(base)).json();
  expect(final.profile.manual_advances.length).toBeGreaterThanOrEqual(2);
  await page.screenshot({ path: info.outputPath("fullscreen-hidden.png") });
  await page
    .getByRole("button", { name: "Exit score fullscreen", exact: true })
    .tap();
  await page.getByRole("button", { name: "Practice", exact: true }).click();
  await expect
    .poll(async () => (await (await page.request.get(base)).json()).active)
    .toBe(null);
  await expect
    .poll(
      async () => (await (await page.request.get("/api/status")).json()).active,
    )
    .toBe(null);
});

test("Learning divider supports drag, keyboard, saved width and reset", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .click();
  const divider = page.getByRole("separator", {
    name: "Resize score and controls",
  });
  await expect(divider).toHaveAttribute("aria-valuenow", "67");
  const root = await page.locator(".learning-workspace").boundingBox();
  const handle = await divider.boundingBox();
  await page.mouse.move(
    handle!.x + handle!.width / 2,
    handle!.y + handle!.height / 2,
  );
  await page.mouse.down();
  await page.mouse.move(
    root!.x + 6 + (root!.width - 12) * 0.55,
    handle!.y + handle!.height / 2,
    { steps: 8 },
  );
  await page.mouse.up();
  await expect(divider).toHaveAttribute("aria-valuenow", "55");
  await divider.press("ArrowRight");
  await expect(divider).toHaveAttribute("aria-valuenow", "57");
  await page
    .getByRole("button", { name: "Exit score fullscreen", exact: true })
    .click();
  await page.reload();
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .click();
  await expect(divider).toHaveAttribute("aria-valuenow", "57");
  await divider.press("Enter");
  await expect(divider).toHaveAttribute("aria-valuenow", "67");
  await page.screenshot({
    path: test.info().outputPath("score-left-resizable.png"),
  });
  await page
    .getByRole("button", { name: "Exit score fullscreen", exact: true })
    .click();
});

test("Fix reference note can omit a note from Nocturne Learning", async ({
  page,
}) => {
  const nocturne = "/api/learning/n15-1";
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "n15-1" },
  });
  await page.route("**/api/learning/n15-1", async (route) => {
    const response = await route.fetch();
    const snapshot = await response.json();
    // Give the editor one synthetic discrepancy. Saving uses the real API.
    snapshot.history = [
      {
        id: "synthetic-discrepancy",
        target: snapshot.target,
        result: {
          notice: "Synthetic reference discrepancy.",
          errors: [
            {
              id: "m0:s1:g0:n0",
              kind: "missing",
              name: "C5",
              pitch: 72,
              measure: 0,
              staff: 1,
            },
          ],
          error_count: 1,
        },
      },
    ];
    await route.fulfill({ response, json: snapshot });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("combobox", { name: "Learning piece" })
    .selectOption("n15-1");
  await page
    .getByRole("button", { name: "Fix reference note", exact: true })
    .click();
  const suggestions = page.getByRole("group", {
    name: "Suggested corrections",
  });
  await suggestions
    .getByRole("button", { name: "Omit note", exact: true })
    .click();
  await expect(page.getByLabel("Replacement note")).toHaveCount(0);
  await page
    .getByRole("button", { name: "Save reference correction", exact: true })
    .click();
  await expect
    .poll(async () => {
      const { profile } = await (await page.request.get(nocturne)).json();
      return profile.corrections[0]?.action;
    })
    .toBe("omit");
  await page.getByText("Lesson tools", { exact: true }).click();
  await page
    .getByText("Reference note corrections (1)", { exact: true })
    .click();
  await expect(page.getByText(/→ Omitted/)).toBeVisible();
  await page
    .getByRole("button", { name: "Undo correction", exact: true })
    .click();
  await expect(
    page.getByText("Reference note corrections (0)", { exact: true }),
  ).toBeVisible();
  await page.request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
});

test("automatic mistake retries are optional and the routine remembers them", async ({
  page,
}) => {
  await page.request.post(base + "/pause");
  const initial = await (await page.request.get(base)).json();
  await page.request.put(base, {
    data: {
      config: { ...initial.profile.config, auto_restart_on_mistake: false },
    },
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  const edit = page
    .getByRole("complementary", { name: "Learning controls" })
    .getByRole("button", { name: "Learning settings", exact: true });
  await edit.click();
  const option = page.getByRole("checkbox", {
    name: "Automatically restart takes on mistakes",
    exact: true,
  });
  const reviewOption = page.getByRole("checkbox", {
    name: "Sound and retake the measure on review mistakes",
    exact: true,
  });
  await expect(option).not.toBeChecked();
  await expect(reviewOption).not.toBeChecked();
  await option.check();
  await reviewOption.check();
  await page.getByRole("button", { name: "Save routine", exact: true }).click();
  await expect(
    page.getByText(
      "Auto-restart on mistakes is on. Release all keys to restart.",
      { exact: true },
    ),
  ).toBeVisible();
  expect(
    (await (await page.request.get(base)).json()).profile.config
      .auto_restart_on_mistake,
  ).toBe(true);
  await page.reload();
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await edit.click();
  await expect(option).toBeChecked();
  await expect(reviewOption).toBeChecked();
  await option.uncheck();
  await reviewOption.uncheck();
  await page.getByRole("button", { name: "Save routine", exact: true }).click();
  await expect(
    page.getByText(
      "Auto-restart on mistakes is on. Release all keys to restart.",
      { exact: true },
    ),
  ).toHaveCount(0);
  await edit.click();
  await expect(reviewOption).not.toBeChecked();
});

test("review return control stays beside start in normal and score fullscreen", async ({
  page,
}, info) => {
  const learning = await (await page.request.get(base)).json();
  let reviewing = true;
  await page.route("**" + base, (route) =>
    route.fulfill({
      json: reviewing
        ? {
            ...learning,
            ready: false,
            active: null,
            pending_at: null,
            history: [],
            target: { ...learning.target, kind: "review" },
            review: { ...learning.review, active: true },
          }
        : learning,
    }),
  );
  await page.route("**" + base + "/review/leave", (route) => {
    expect(route.request().method()).toBe("POST");
    reviewing = false;
    return route.fulfill({ json: learning });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  const controls = page.locator(".learning-target .learning-controls");
  const returnButton = controls.getByRole("button", {
    name: "Return to learning",
    exact: true,
  });
  await expect(
    controls.getByRole("button", { name: "Start review", exact: true }),
  ).toBeVisible();
  await expect(returnButton).toBeEnabled();
  expect(
    await returnButton.evaluate(
      (button) => button.previousElementSibling?.textContent,
    ),
  ).toBe("Start review");
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .click();
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement?.className))
    .toBe("learning-workspace");
  await returnButton.scrollIntoViewIfNeeded();
  const bounds = await returnButton.boundingBox();
  expect(bounds!.x).toBeGreaterThanOrEqual(0);
  expect(bounds!.y).toBeGreaterThanOrEqual(0);
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(
    page.viewportSize()!.width,
  );
  expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(
    page.viewportSize()!.height,
  );
  await page.screenshot({
    path: info.outputPath("review-return-fullscreen.png"),
  });
  await returnButton.tap();
  await expect(
    controls.getByRole("button", { name: "Start attempt", exact: true }),
  ).toBeVisible();
  await expect(returnButton).toHaveCount(0);
});

test("learned-prefix review preserves the current learning assignment", async ({
  page,
}) => {
  test.skip(
    !process.env.CHOPIN_LEARNING_PDF,
    "Needs the reviewed local score and the learned-prefix fixture.",
  );
  await page.request.post(base + "/review/leave");
  const before = await (await page.request.get(base)).json();
  expect(before.review.learned_end).not.toBe(null);
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .click();
  const chunkMap = page.locator(".learning-card").filter({
    has: page.getByRole("heading", { name: "Your chunk map", exact: true }),
  });
  const reviewAll = chunkMap.locator(".learning-chunks > button").first();
  await expect(reviewAll).toContainText("Review all learned");
  await expect(chunkMap.getByLabel("Include the current chunk")).toBeVisible();
  await reviewAll.click();
  await expect(
    page.getByText("Previously learned chunks · review", { exact: true }),
  ).toBeVisible();
  const reviewing = await (await page.request.get(base)).json();
  expect(reviewing.target.start).toBe(0);
  expect(reviewing.target.end).toBe(before.review.learned_end);
  expect(reviewing.active.target.kind).toBe("review");
  expect(reviewing.profile).toEqual(before.profile);
  await expect(
    page.getByRole("button", { name: "Next stage", exact: true }),
  ).toHaveCount(0);
  await page
    .getByRole("button", { name: "Finish & evaluate", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Start review", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Count take as remembered", exact: true }),
  ).toHaveCount(0);
  expect((await (await page.request.get(base)).json()).profile).toEqual(
    before.profile,
  );
  await page
    .getByRole("button", { name: "Return to learning", exact: true })
    .click();
  const after = await (await page.request.get(base)).json();
  expect(after.target).toEqual(before.target);
  expect(after.profile).toEqual(before.profile);
  expect(after.review.active).toBe(false);
  await page
    .getByRole("button", { name: "Start attempt", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Review learned chunk Pickup–2", exact: true })
    .click();
  const chunkReview = await (await page.request.get(base)).json();
  expect(chunkReview.active.target.kind).toBe("review");
  expect(chunkReview.target.start).toBe(0);
  expect(chunkReview.target.end).toBe(2);
  expect(chunkReview.profile).toEqual(before.profile);
  await page
    .getByRole("button", { name: /^Return to learning chunk / })
    .click();
  expect((await (await page.request.get(base)).json()).profile).toEqual(
    before.profile,
  );
  await expect(
    page.getByRole("button", { name: "Exit score fullscreen", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Exit score fullscreen", exact: true })
    .click();
});

test("Aeolian expanding review is offered beside standard review", async ({
  page,
}) => {
  const state = await (await page.request.get(base)).json();
  state.ready = true;
  state.active = null;
  state.pending_at = null;
  state.review = {
    ...state.review,
    active: false,
    learned_start: 0,
    learned_end: 10,
  };
  await page.route("**" + base, (route) => route.fulfill({ json: state }));
  await page.route("**" + base + "/review", (route) => {
    expect(route.request().postDataJSON()).toEqual({ mode: "expanding" });
    state.target = {
      ...state.target,
      kind: "review",
      start: 7,
      end: 10,
      review_mode: "expanding",
      chunk_count: 2,
      total_chunks: 6,
    };
    state.review.active = true;
    return route.fulfill({ json: state });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(
    page.getByRole("button", { name: /^Review all learned Pickup/ }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: /Review all learned · build backward/ })
    .click();
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "Build backward · last 2 of 6 learned chunks" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Return to learning", exact: true }),
  ).toBeVisible();
});

test("assisted build-backward take can be manually marked correct", async ({
  page,
}) => {
  const state = await (await page.request.get(base)).json();
  state.ready = true;
  state.automatic_ready = false;
  state.active = null;
  state.pending_at = null;
  state.review.active = true;
  state.target = {
    ...state.target,
    kind: "review",
    review_mode: "expanding",
    chunk_count: 2,
    total_chunks: 6,
  };
  state.history = [
    {
      id: "assisted-review",
      session_id: null,
      status: "evaluated",
      target: { ...state.target },
      result: {
        passed: false,
        assisted: true,
        capture_ok: true,
        errors: [],
        error_count: 0,
        notice: "Score consulted.",
      },
    },
  ];
  await page.route("**" + base, (route) => route.fulfill({ json: state }));
  await page.route(
    "**" + base + "/attempts/assisted-review/accept",
    (route) => {
      expect(route.request().method()).toBe("POST");
      state.history[0].result.manual_accepted = true;
      state.target = { ...state.target, id: "expanded-range", chunk_count: 4 };
      return route.fulfill({ json: state });
    },
  );
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("button", { name: "Mark review take correct", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Review marked correct", exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/Build backward · last 4 of 6/)).toBeVisible();
  await expect(page.getByText(/learning progress is unchanged/)).toBeVisible();
});

test("a build-backward retry offers manual judgement after a pitch error", async ({
  page,
}) => {
  const state = await (await page.request.get(base)).json();
  state.ready = true;
  state.automatic_ready = false;
  state.active = null;
  state.pending_at = null;
  state.review.active = true;
  state.target = {
    ...state.stages[0],
    id: "original-review",
    kind: "review",
    start: 3,
    end: 6,
    review_mode: "expanding",
    chunk_count: 2,
    total_chunks: 6,
  };
  state.history = [
    {
      id: "review-tail",
      session_id: null,
      status: "evaluated",
      target: {
        ...state.target,
        id: "tail",
        start: 4,
        review_mode: undefined,
        review_full_target: { ...state.target },
      },
      result: {
        passed: false,
        capture_ok: true,
        errors: [{ kind: "extra", pitch: 1, name: "C#-1" }],
        error_count: 1,
        played_attacks: 20,
        notice: "Review the note differences.",
      },
    },
  ];
  // A failed retry keeps the shortened range available to play again.
  state.target = state.history[0].target;
  await page.route("**" + base, (route) => route.fulfill({ json: state }));
  await page.route("**" + base + "/attempts/review-tail/accept", (route) => {
    state.history[0].result.review_sequence_accepted = true;
    state.target = {
      ...state.history[0].target.review_full_target,
      id: "expanded",
      start: 0,
      chunk_count: 4,
    };
    state.pending_at = Date.now() / 1000 + 2;
    return route.fulfill({ json: state });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("button", { name: "Mark review sequence correct", exact: true })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "Review sequence marked correct",
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.getByText(/Build backward · last 4 of 6/)).toBeVisible();
  await expect(page.getByText(/Next review starts in/)).toBeVisible();
});

test("a correct build-backward retry shows the next range and countdown", async ({
  page,
}) => {
  const state = await (await page.request.get(base)).json();
  state.ready = true;
  state.active = null;
  state.pending_at = Date.now() / 1000 + 2;
  state.review.active = true;
  const original = {
    ...state.stages[0],
    id: "original-review",
    kind: "review",
    start: 3,
    end: 6,
    review_mode: "expanding",
    chunk_count: 2,
    total_chunks: 6,
  };
  state.target = { ...original, id: "expanded", start: 0, chunk_count: 4 };
  state.history = [
    {
      id: "review-tail",
      status: "evaluated",
      target: {
        ...original,
        id: "tail",
        start: 4,
        review_mode: undefined,
        review_full_target: original,
      },
      result: {
        passed: true,
        capture_ok: true,
        errors: [],
        error_count: 0,
        played_attacks: 20,
        notice: "Correct recall from the rewind point.",
      },
    },
  ];
  await page.route("**" + base, (route) => route.fulfill({ json: state }));
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Correct recall" }),
  ).toBeVisible();
  await expect(page.getByText(/Build backward · last 4 of 6/)).toBeVisible();
  await expect(page.getByText(/Next review starts in/)).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Mark review sequence correct" }),
  ).toHaveCount(0);
});

test("live staff shows the next measure before its first attack", async ({
  page,
}) => {
  const selection = await page.request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
  expect(selection.ok()).toBeTruthy();
  await page.request.post("/api/volumes/etudes/pdf", {
    multipart: {
      file: {
        name: "synthetic.pdf",
        mimeType: "application/pdf",
        buffer: scorePdf(68),
      },
    },
  });
  const state = await (await page.request.get(base)).json();
  state.ready = true;
  state.automatic_ready = true;
  state.target = { ...state.stages[0], kind: "hidden" };
  state.pending_at = null;
  state.history = [];
  state.active = {
    id: "staff-barline",
    session_id: "synthetic",
    target: state.target,
    assisted: false,
  };
  let attacks = 3;
  await page.route("**" + base + "{,/**}", (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/peek")) state.active.assisted = true;
    if (!url.pathname.endsWith("/staves"))
      return route.fulfill({ json: state });
    const expected = url.searchParams.get("show_expected") === "true";
    const measure = Number(
      url.searchParams.get("first_measure") ?? (attacks === 3 ? 0 : 1),
    );
    const played = measure === 0;
    return route.fulfill({
      json: {
        attempt_id: state.active.id,
        active: true,
        expected_visible: expected,
        groups:
          expected || played
            ? [
                {
                  measure,
                  beat: played ? -1 : 0,
                  time: null,
                  expected: expected ? [played ? 60 : 64] : [],
                  observed: played ? [60] : [],
                  live_neutral: !expected && played ? [60] : [],
                },
              ]
            : [],
        first_measure: measure,
        last_measure: measure,
        range_start: 0,
        range_end: 2,
        played_attacks: attacks,
        uncertain: false,
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await page
    .getByRole("button", { name: "Enter score fullscreen", exact: true })
    .tap();
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement?.className))
    .toBe("learning-workspace");
  const staff = page.getByRole("region", { name: "Learning staff comparison" });
  const status = staff.getByRole("status");
  await expect(status).toHaveText("3 played attacks · played notes only");
  const playedStaff = staff.getByRole("img", { name: "Played notes on staves" });
  await expect(playedStaff.locator("svg")).toBeInViewport({ ratio: 0.9 });
  await expect(
    playedStaff.locator('.vf-notehead [fill]:not([fill="#00000000"])').first(),
  ).toBeVisible();
  await expect(playedStaff.locator('[fill="#c1273d" i]')).toHaveCount(0);
  const scrollingOptions = page.locator(".learning-panel-scroll");
  await scrollingOptions.evaluate((element) => {
    element.scrollTop = element.scrollHeight;
  });
  await expect
    .poll(() => scrollingOptions.evaluate((element) => element.scrollTop))
    .toBeGreaterThan(0);
  await expect(playedStaff.locator("svg")).toBeInViewport({ ratio: 0.9 });
  await expect(
    page.getByRole("button", { name: "Finish & evaluate", exact: true }),
  ).toBeInViewport({ ratio: 1 });
  await page.screenshot({
    path: test.info().outputPath("fullscreen-live-staff.png"),
  });
  await page
    .getByRole("button", { name: "Peek at score", exact: true })
    .click();
  await expect(
    page.getByLabel(`Score PDF page ${state.target_page}`, { exact: true }),
  ).toBeVisible();
  await expect(status).toHaveText("3 played attacks · pickup");
  attacks = 4;
  await expect(status).toHaveText("4 played attacks · measure 1");
  const visible = staff.getByRole("img", {
    name: "Expected and played notes on staves",
  });
  await expect(
    visible.locator("svg text").filter({ hasText: /^m\. 1$/ }),
  ).toBeVisible();
  await staff.getByText("Staff tools", { exact: true }).tap();
  await staff.getByRole("button", { name: "Previous measure" }).click();
  await expect(status).toHaveText("4 played attacks · pickup");
  await staff.getByRole("button", { name: "Follow latest notes" }).click();
  await expect(status).toHaveText("4 played attacks · measure 1");
  await page.getByRole("button", { name: "Hide score", exact: true }).click();
  await expect(status).toHaveText("4 played attacks · played notes only");
  await expect(
    staff.getByText("Waiting for notes in this measure."),
  ).toBeVisible();
  const hidden = staff.getByRole("img", { name: "Played notes on staves" });
  await expect(hidden.locator("svg")).toBeVisible();
  await expect(hidden.locator("svg")).toBeInViewport({ ratio: 0.9 });
  await expect(
    hidden.locator('.vf-notehead [fill]:not([fill="#00000000"])'),
  ).toHaveCount(0);
});

test("peek page turning defaults on and can be disabled persistently", async ({
  page,
}) => {
  const selection = await page.request.post("/api/learning/selection", {
    data: { piece_id: "e25-1" },
  });
  expect(selection.ok()).toBeTruthy();
  await page.request.post("/api/volumes/etudes/pdf", {
    multipart: {
      file: {
        name: "synthetic.pdf",
        mimeType: "application/pdf",
        buffer: scorePdf(68),
      },
    },
  });
  const state = await (await page.request.get(base)).json();
  state.ready = true;
  state.automatic_ready = true;
  state.target = { ...state.stages[0], kind: "hidden" };
  state.pending_at = null;
  state.history = [];
  state.active = {
    id: "peek-follow",
    session_id: "synthetic",
    target: state.target,
    assisted: false,
  };
  let followPage: number | null = null;
  let polls = 0;
  await page.route("**" + base + "{,/**}", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/peek") && route.request().method() === "POST") {
      state.active.assisted = true;
    }
    if (path.endsWith("/staves")) {
      polls++;
      return route.fulfill({
        json: {
          attempt_id: state.active.id,
          active: true,
          expected_visible: true,
          groups: [],
          first_measure: null,
          last_measure: null,
          played_attacks: 12,
          uncertain: false,
          notice: "Synthetic",
          follow_page: followPage,
        },
      });
    }
    return route.fulfill({ json: state });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  const option = page.getByLabel("Turn visible score pages automatically", {
    exact: true,
  });
  const practice = page.getByText("Practice options", { exact: true });
  await practice.click();
  await expect(option).toBeChecked();
  await page
    .getByRole("button", { name: "Peek at score", exact: true })
    .click();
  await expect(
    page.getByLabel(`Score PDF page ${state.target_page}`, { exact: true }),
  ).toBeVisible();
  followPage = state.target_page + 1;
  await expect(
    page.getByLabel(`Score PDF page ${followPage}`, { exact: true }),
  ).toBeVisible();
  await option.uncheck();
  const before = polls;
  followPage++;
  await expect.poll(() => polls).toBeGreaterThan(before + 1);
  await expect(
    page.getByLabel(`Score PDF page ${followPage - 1}`, { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Hide score", exact: true }).click();
  await expect(page.locator(".learning-pdf canvas")).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Learning", exact: true }).click();
  await practice.click();
  await expect(option).not.toBeChecked();
});
