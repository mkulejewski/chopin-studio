import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { scorePdf } from "./pdf-fixture";

test("touch a specific written note and correct its pitch", async ({
  page,
}) => {
  const id = "a".repeat(64);
  const job = {
    id,
    piece_id: "p28-4",
    first: 1,
    last: 2,
    edition: "Fixture",
    engines: {},
  };
  let status = "audiveris";
  let removed = false;
  let xml =
    '<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="0" implicit="yes"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes><note id="sourceC"><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note><note id="sourceE"><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note></measure><measure number="1"><note id="sourceD"><pitch><step>D</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note></measure><measure number="4"><note id="nextPage"><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note></measure></part></score-partwise>';
  await page.route("**/api/digital-studio/pieces/p28-4", (route) =>
    route.fulfill({
      json: {
        engines: {},
        jobs: [{ ...job, status, running: false }],
      },
    }),
  );
  await page.route(
    /\/api\/digital-studio\/jobs\?include_reviews=true$/,
    (route) =>
      route.fulfill({
        json: removed
          ? []
          : [{ ...job, status, running: status === "audiveris" }],
      }),
  );
  await page.route(`**/api/digital-studio/${id}/job`, (route) => {
    expect(route.request().method()).toBe("DELETE");
    removed = true;
    return route.fulfill({ json: { ok: true } });
  });
  await page.route("**/api/digital-studio/*/pdf", (route) =>
    route.fulfill({ body: scorePdf(), contentType: "application/pdf" }),
  );
  await page.route("**/api/digital-studio/*/review", (route) => {
    if (route.request().method() === "POST") {
      const { fragment } = route.request().postDataJSON();
      expect(fragment).toContain('<note id="sourceC"><pitch><step>C</step>');
      expect(fragment).toContain(
        '<note id="sourceE"><chord/><pitch><step>F</step>',
      );
      xml = xml.replace(/<measure .*?<\/measure>/, fragment);
    }
    return route.fulfill({
      json: {
        xml,
        audiveris_page_ends: [2, 4],
        version: 1,
        head: "initial",
        history: [{ id: "initial", parent: null, reason: "Candidate" }],
        redo: [],
        approval: { reviewer: "fixture", approved: "2026-12-01", active: 1 },
        coverage: {},
        decisions: {},
        dimensions: [],
        issues: [
          {
            id: 1,
            part: 1,
            measure: 1,
            onset: "0",
            staff: "1",
            voice: "1",
            severity: "critical",
            reason: "pitch",
            audiveris: "64",
            homr: "65",
          },
        ],
      },
    });
  });
  await page.route("**/api/digital-studio/*/lesson", (route) => {
    if (route.request().method() === "POST") {
      expect(route.request().postDataJSON()).toMatchObject({
        reviewer: "fixture reviewer",
        reviewed_special_notation: true,
        ornament_pitches: { "m1:s1:o0": [64, 65] },
      });
      return route.fulfill({ json: { piece_id: "p28-4" } });
    }
    return route.fulfill({
      json: {
        revision: "initial",
        sections: [{ title: "Work", start: 1, end: 1 }],
        section_order: [],
        chunks: [{ start: 1, end: 1, focus: "Read the written attack" }],
        grace_measures: [1],
        ornaments: [
          {
            id: "m1:s1:o0",
            measure: 1,
            staff: 1,
            beat: "0",
            mark: "trill-mark",
            principal: 64,
            pitches: [],
          },
        ],
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.getByText("Batch digitization", { exact: true }).tap();
  await page.getByRole("button", { name: "View OMR jobs" }).tap();
  const jobs = page.getByRole("region", { name: "Digitization job list" });
  await expect(jobs.getByText("Fixture · pages 1–2")).toBeVisible();
  await expect(jobs.getByRole("status")).toHaveText("audiveris");
  await expect(jobs.getByRole("button", { name: "Remove job" })).toBeDisabled();
  status = "needs review";
  await expect(jobs.getByRole("status")).toHaveText("needs review");
  await jobs.getByRole("button", { name: "Review digital score" }).tap();
  await expect(
    page.getByLabel("Original PDF page 1", { exact: true }),
  ).toBeVisible();
  await expect(page.locator('[data-event-id="sourceE"]')).toHaveAttribute(
    "fill",
    "#995500",
  );
  await expect(page.locator('[data-event-id="sourceC"]')).toHaveAttribute(
    "fill",
    "#20251d",
  );
  await page.locator('[data-event-id="sourceD"]').tap();
  await expect(page.getByLabel("Musical event")).toHaveValue("sourceD");
  await expect(
    page.getByRole("combobox", { name: "Measure", exact: true }),
  ).toHaveValue("2");
  await expect(page.locator('[data-event-id="sourceC"]')).toBeVisible();
  await expect(page.locator('[data-event-id="nextPage"]')).toHaveCount(0);
  await page.getByLabel("Source page", { exact: true }).fill("2");
  await expect(
    page.getByLabel("Original PDF page 2", { exact: true }),
  ).toBeVisible();
  await expect(page.locator('[data-event-id="nextPage"]')).toBeVisible();
  await expect(page.locator('[data-event-id="sourceD"]')).toHaveCount(0);
  await expect(
    page
      .getByRole("region", { name: "Digital engraving" })
      .locator("svg:visible"),
  ).toHaveCount(1);
  await page
    .getByRole("checkbox", { name: "Link source and digital pages" })
    .uncheck();
  await page
    .getByRole("combobox", { name: "Digital page", exact: true })
    .selectOption("0");
  await expect(page.locator('[data-event-id="sourceD"]')).toBeVisible();
  await expect(
    page.getByLabel("Original PDF page 2", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("checkbox", { name: "Link source and digital pages" })
    .check();
  await expect(
    page.getByLabel("Original PDF page 1", { exact: true }),
  ).toBeVisible();
  await page.locator('[data-event-id="sourceE"]').tap();
  await expect(page.getByLabel("Musical event")).toHaveValue("sourceE");
  await page.getByRole("button", { name: "Pitch up" }).tap();
  await expect(
    page.getByRole("combobox", { name: "Step", exact: true }),
  ).toHaveValue("F");
  await expect(
    page.getByRole("button", { name: "Save corrected measure" }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Save corrected measure" }).tap();
  await expect(
    page.getByRole("combobox", { name: "Musical event" }),
  ).toContainText("F4");
  await page.getByLabel("Reviewer", { exact: true }).fill("fixture reviewer");
  await page
    .getByRole("button", { name: "Create or revise Learning lesson" })
    .tap();
  const accept = page.getByRole("button", {
    name: "Accept reviewed lesson plan",
  });
  await expect(accept).toBeDisabled();
  await page
    .getByPlaceholder("Extra MIDI pitches, comma-separated")
    .fill("64,65");
  await page
    .getByRole("checkbox", { name: /I reviewed the written grace attacks/ })
    .check();
  await accept.tap();
  await expect(
    page.getByText("Lesson registered in the Learning catalogue"),
  ).toBeVisible();
  await page.getByRole("button", { name: "Back to Score Review" }).tap();
  await expect(
    page.getByRole("button", { name: "Score Review", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(jobs.getByRole("status")).toHaveText("needs review");
  page.once("dialog", (dialog) => dialog.accept());
  await jobs.getByRole("button", { name: "Remove job" }).tap();
  await expect(jobs.getByText("No digitization jobs yet.")).toBeVisible();
});

test("the Nocturne Learning study engraves beside its linked scan", async ({
  page,
}) => {
  test.slow();
  const xml = execFileSync(
    "../.venv/bin/python",
    [
      "-c",
      "from chopin.digitization.copies import learning_review_xml, lesson; import sys; sys.stdout.buffer.write(learning_review_xml(lesson('n15-1')))",
    ],
    { encoding: "utf8" },
  );
  const workspace = {
    id: "c".repeat(64),
    edition: "Paderewski",
    copy_edition: "Paderewski",
    learning_study: true,
    first: 22,
    last: 25,
  };
  await page.route("**/api/digital-studio/pieces/n15-1", (route) =>
    route.fulfill({
      json: {
        jobs: [],
        engines: {},
        copies: [
          {
            id: "learning:n15-1",
            quality: "learning",
            edition: "Paderewski",
            source: "Reviewed Learning pitch and attack study",
            scan_edition: "Paderewski",
            first: 22,
            last: 25,
            unavailable: null,
            reviews: [],
          },
        ],
      },
    }),
  );
  await page.route(
    /\/api\/digital-studio\/copies\/learning(?::|%3A)n15-1$/i,
    (route) => route.fulfill({ json: workspace }),
  );
  await page.route(`**/api/digital-studio/${workspace.id}/review`, (route) =>
    route.fulfill({
      json: {
        xml: xml.replace("<note>", '<note id="study-pickup">'),
        version: 1,
        head: "initial",
        history: [{ id: "initial", parent: null, reason: "Learning study" }],
        redo: [],
        coverage: {},
        decisions: {},
        dimensions: [],
        issues: [],
      },
    }),
  );
  await page.route(`**/api/digital-studio/${workspace.id}/pdf`, (route) =>
    route.fulfill({ body: scorePdf(25), contentType: "application/pdf" }),
  );
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  await page.getByRole("button", { name: "All", exact: true }).tap();
  await page.getByLabel("Search pieces").fill("15");
  const card = page.locator('[data-piece-id="n15-1"]');
  await expect(card.getByText("Learning-grade digital copy")).toBeVisible();
  await card.getByRole("button", { name: "Digitize/Review score" }).tap();
  await page.getByRole("button", { name: "Review against Library scan" }).tap();
  await expect(
    page.getByLabel("Original PDF page 22", { exact: true }),
  ).toBeVisible({ timeout: 15_000 });
  const engraving = page.getByRole("region", { name: "Digital engraving" });
  await expect(engraving.locator("svg:visible")).toHaveCount(1);
  const note = engraving.locator('[data-event-id="study-pickup"]');
  await note.tap();
  await expect(page.getByLabel("Musical event")).toHaveValue("study-pickup");
  await expect(
    page.getByRole("button", { name: "Approve for Practice" }),
  ).toHaveCount(0);
  await page.getByLabel("Source page", { exact: true }).fill("25");
  await expect(
    page.getByLabel("Original PDF page 25", { exact: true }),
  ).toBeVisible({ timeout: 15_000 });
  await expect(
    page
      .getByRole("combobox", { name: "Measure", exact: true })
      .locator("option:checked"),
  ).toHaveText("P1 · 50");
  await expect(engraving.locator("svg:visible")).toHaveCount(1);
});

test("review an installed MusicXML copy against its mapped scan", async ({
  page,
}) => {
  const title = "Copy Review " + test.info().project.name;
  const volume = await page.request.post("/api/volumes", {
    data: { title: "Test scan", edition: "Printed fixture" },
  });
  expect(volume.ok()).toBeTruthy();
  const { id: volumeId } = await volume.json();
  const pdf = await page.request.post(`/api/volumes/${volumeId}/pdf`, {
    multipart: {
      file: {
        name: "scan.pdf",
        mimeType: "application/pdf",
        buffer: scorePdf(),
      },
    },
  });
  expect(pdf.ok()).toBeTruthy();
  const piece = await page.request.post("/api/pieces", {
    data: {
      title,
      genre: "Studies",
      opus: "",
      musical_key: "",
      volume_id: volumeId,
      start_page: 2,
      end_page: 3,
    },
  });
  expect(piece.ok()).toBeTruthy();
  const { id: pieceId } = await piece.json();
  const xml = `<?xml version="1.0"?>
    <score-partwise version="4.0">
    <part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list>
    <part id="P1"><measure number="1">
    <attributes><divisions>1</divisions><clef><sign>G</sign><line>2</line></clef></attributes>
    <note id="fixtureC"><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note>
    </measure><measure number="2"><print new-page="yes"/>
    <note id="fixtureG"><pitch><step>G</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note>
    </measure></part></score-partwise>`;
  const copy = await page.request.post(`/api/pieces/${pieceId}/references`, {
    multipart: {
      file: {
        name: "draft.musicxml",
        mimeType: "application/xml",
        buffer: Buffer.from(xml),
      },
    },
  });
  expect(copy.ok()).toBeTruthy();
  const { id: referenceId } = await copy.json();
  const original = await page.request.get(
    `/api/references/${referenceId}/musicxml`,
  );

  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).click();
  const scoreReview = page.getByRole("button", {
    name: "Score Review",
    exact: true,
  });
  const currentReviews = page.getByRole("region", {
    name: "Current score reviews",
  });
  const review = currentReviews.getByRole("article", {
    name: title,
    exact: true,
  });
  await scoreReview.tap();
  await expect(currentReviews).toBeVisible();
  await expect(review).toHaveCount(0);
  await expect(
    page.getByRole("region", { name: "Installed digital copies" }),
  ).toHaveCount(0);

  await page.getByRole("button", { name: "Score Library", exact: true }).tap();
  await page.getByRole("button", { name: "All", exact: true }).tap();
  await page.getByLabel("Search pieces").fill(title);
  await page
    .locator(`[data-piece-id="${pieceId}"]`)
    .getByRole("button", { name: "Digitize/Review score", exact: true })
    .tap();
  await expect(
    page.getByRole("button", { name: "Generate digital score" }),
  ).toBeVisible();
  const open = page.getByRole("button", {
    name: "Review against Library scan",
  });
  await open.tap();
  const note = page.locator('[data-event-id="fixtureC"]');
  await expect(note).toBeVisible();
  await expect(
    page.getByLabel("Original PDF page 2", { exact: true }),
  ).toBeVisible();
  const scan = await page
    .getByRole("region", { name: "Original score PDF" })
    .boundingBox();
  const engraving = await page
    .getByRole("region", { name: "Digital engraving" })
    .boundingBox();
  expect(scan!.x + scan!.width).toBeLessThan(engraving!.x);
  await page.getByLabel("Source page", { exact: true }).fill("3");
  await expect(
    page.getByLabel("Original PDF page 3", { exact: true }),
  ).toBeVisible();
  await expect(note).toBeVisible();
  await page
    .getByRole("combobox", { name: "Digital page", exact: true })
    .selectOption({ value: "1" });
  await expect(page.locator('[data-event-id="fixtureG"]')).toBeVisible();
  await page
    .getByRole("combobox", { name: "Digital page", exact: true })
    .selectOption("0");
  await note.tap();
  await page.getByRole("button", { name: "Pitch up" }).tap();
  const saved = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/review"),
  );
  await page.getByRole("button", { name: "Save corrected measure" }).tap();
  expect((await saved).ok()).toBeTruthy();
  await page
    .getByRole("button", { name: "Back to Digitize/Review score" })
    .tap();
  await expect(open).toBeVisible();
  await page.getByRole("button", { name: "Back to Score Library" }).tap();
  await scoreReview.tap();
  await review.getByRole("button", { name: "Continue review" }).tap();
  await expect(page.getByLabel("Musical event")).toContainText("C♯4");
  await page.getByRole("button", { name: "Undo correction" }).tap();
  await expect(page.getByLabel("Musical event")).toContainText("C4");
  await page.getByRole("button", { name: "Back to Score Review" }).tap();
  await expect(
    review.getByRole("button", { name: "Continue review" }),
  ).toBeVisible();
  const unchanged = await page.request.get(
    `/api/references/${referenceId}/musicxml`,
  );
  expect(await unchanged.text()).toBe(await original.text());
});
