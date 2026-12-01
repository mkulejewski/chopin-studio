import { test, expect } from "@playwright/test";
import { scorePdf } from "./pdf-fixture";

test("touch a specific written note and correct its pitch", async ({
  page,
}) => {
  const id = "a".repeat(64);
  const job = {
    id,
    piece_id: "p28-4",
    first: 1,
    last: 1,
    edition: "Fixture",
    engines: {},
  };
  let status = "audiveris";
  let xml =
    '<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes><note id="sourceC"><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note><note id="sourceE"><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note></measure></part></score-partwise>';
  await page.route("**/api/library", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    data.pieces.find((p: { id: string }) => p.id === "p28-4").omr_jobs = 1;
    await route.fulfill({ response, json: data });
  });
  await page.route("**/api/digital-studio/pieces/p28-4", (route) =>
    route.fulfill({
      json: {
        engines: {},
        jobs: [{ ...job, status, running: false }],
      },
    }),
  );
  await page.route("**/api/digital-studio/jobs", (route) =>
    route.fulfill({
      json: [{ ...job, status, running: status === "audiveris" }],
    }),
  );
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
  await page.getByRole("button", { name: "View digitization jobs" }).tap();
  const jobs = page.getByRole("region", { name: "Digitization job list" });
  await expect(jobs.getByText("Fixture · pages 1–1")).toBeVisible();
  await expect(jobs.getByRole("status")).toHaveText("audiveris");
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
  await page.getByRole("button", { name: "Back to Digitization Jobs" }).tap();
  await expect(
    page.getByRole("button", { name: "Digitization Jobs", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(jobs.getByRole("status")).toHaveText("needs review");
});
