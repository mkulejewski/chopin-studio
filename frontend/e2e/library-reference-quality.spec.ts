import { test, expect } from "@playwright/test";
import type { Piece } from "../src/api";
import { musicXml } from "./music-fixture";

test("Library opens to learnt scores, including forgotten pieces", async ({
  page,
}) => {
  await page.route("**/api/library", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    data.pieces = data.pieces.map((piece: Piece) =>
      piece.id === "w70-1" ? { ...piece, mastery: null } : piece,
    );
    await route.fulfill({ response, json: data });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).click();

  const scope = page.getByRole("group", { name: "Repertoire scope" });
  const all = scope.getByRole("button", { name: "All", exact: true });
  const learnt = scope.getByRole("button", { name: "Learnt", exact: true });
  const maintained = page.locator('[data-piece-id="w64-2"]');
  const forgotten = page.locator('[data-piece-id="w70-1"]');
  const planned = page.locator('[data-piece-id="m68-3"]');
  const learning = page.locator('[data-piece-id="e25-1"]');

  await expect(
    page.getByRole("button", { name: "Score Library", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(learnt).toHaveAttribute("aria-pressed", "true");
  await expect(scope.getByRole("button")).toHaveText(["All", "Learnt"]);
  for (const name of ["Composers", "Genres", "Score tags"]) {
    await expect(page.getByRole("group", { name })).toBeHidden();
  }
  await expect(maintained.getByText("Learnt", { exact: true })).toBeVisible();
  await expect(forgotten.getByText("Learnt", { exact: true })).toBeVisible();
  await expect(planned).toHaveCount(0);
  await expect(learning).toHaveCount(0);

  await all.tap();
  await expect(all).toHaveAttribute("aria-pressed", "true");
  await expect(planned).toBeVisible();
  await expect(learning).toBeVisible();
  await expect(planned.getByText("Learnt", { exact: true })).toHaveCount(0);

  await learnt.tap();
  await expect(learnt).toHaveAttribute("aria-pressed", "true");
  await expect(planned).toHaveCount(0);

  await page.getByRole("button", { name: "Show more filters" }).tap();
  await expect(scope.getByRole("button")).toHaveText([
    "All",
    "Learnt",
    "Learning",
    "Maintaining",
    "Review",
    "Planned",
    "Next",
    "Dream",
    "Unplanned",
  ]);
  for (const name of ["Composers", "Genres", "Score tags"]) {
    await expect(page.getByRole("group", { name })).toBeVisible();
  }
  const nextWaltz = page.locator('[data-piece-id="w64-1"]');
  await scope.getByRole("button", { name: "Planned", exact: true }).tap();
  await expect(planned).toBeVisible();
  await expect(nextWaltz).toBeVisible();
  await scope.getByRole("button", { name: "Next", exact: true }).tap();
  await expect(planned).toHaveCount(0);
  await expect(nextWaltz).toBeVisible();
  await scope.getByRole("button", { name: "Unplanned", exact: true }).tap();
  await expect(page.locator("article[data-piece-id]")).toHaveCount(0);
  await learnt.tap();

  await page.getByRole("button", { name: "Waltzes", exact: true }).tap();
  await page.getByRole("button", { name: "Show fewer filters" }).tap();
  await expect(scope.getByRole("button")).toHaveText(["All", "Learnt"]);
  await expect(
    page.getByRole("button", {
      name: "Show more filters (active)",
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("textbox", { name: "Search pieces" }).fill("64");
  await expect(maintained).toBeVisible();
  await expect(forgotten).toHaveCount(0);
  await expect(nextWaltz).toHaveCount(0);
  await all.tap();
  await expect(nextWaltz).toBeVisible();
  await expect(forgotten).toHaveCount(0);
});

test("Score Library shows saved machine evidence and keeps personal fields in Edit", async ({
  page,
}) => {
  await page.route("**/api/library/performance", (route) =>
    route.fulfill({
      json: {
        "p28-15": {
          pitch_score: 96.5,
          coverage: 0.98,
          reference_quality: "verified",
          tempo_bpm: 74.2,
          performed: "2026-11-18T12:00:00Z",
        },
      },
    }),
  );
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  const card = page.locator('[data-piece-id="p28-15"]');
  await expect(card.getByText("96.5%", { exact: true })).toBeVisible();
  await expect(card.getByText("74 BPM", { exact: true })).toBeVisible();
  await expect(card.getByText("98%", { exact: true })).toBeVisible();
  await expect(
    card.getByText("Best complete take", { exact: true }),
  ).toBeVisible();
  await expect(card.getByText("2026-11-18", { exact: true })).toBeVisible();
  await expect(
    card.getByText("Reviewed digital score", { exact: true }),
  ).toBeVisible();
  await expect(card).not.toContainText(
    /your learning|Schott Music edition exclusively/,
  );
  await expect(
    page
      .locator('[data-piece-id="w64-2"]')
      .getByText("No scored complete take yet"),
  ).toBeVisible();

  const score = card.locator(".library-performance");
  const box = (await score.boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(page.viewportSize()!.width);

  await card.getByRole("button", { name: /^Edit/ }).tap();
  await expect(page.getByLabel("Repertoire intention")).toHaveValue(
    "Maintaining",
  );
  await expect(page.getByLabel("Your learning level")).toHaveValue("2.5");
  await expect(page.getByLabel("Practice notes")).toHaveValue(
    /Schott Music edition exclusively/,
  );
  await expect(page.getByRole("checkbox", { name: "Favourite" })).toBeChecked();
});

test("Library labels only the preferred digital score", async ({ page }) => {
  await page.route("**/api/library", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    data.pieces = data.pieces.map((piece: any) =>
      piece.id === "p28-4"
        ? {
            ...piece,
            reference_count: 2,
            verified_reference_count: 1,
            provisional_reference_count: 1,
            digital_copy_quality: "verified",
          }
        : piece,
    );
    await route.fulfill({ response, json: data });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.getByRole("textbox", { name: "Search pieces" }).fill("28");
  const card = page.locator('[data-piece-id="p28-4"]');
  await expect(
    card.getByText("Reviewed digital score", {
      exact: true,
    }),
  ).toBeVisible();
  const label = await card
    .getByText("Reviewed digital score", { exact: true })
    .boundingBox();
  const bounds = await card.boundingBox();
  expect(label!.x).toBeGreaterThanOrEqual(bounds!.x);
  expect(label!.x + label!.width).toBeLessThanOrEqual(
    bounds!.x + bounds!.width,
  );
  expect(label!.x + label!.width).toBeLessThanOrEqual(
    page.viewportSize()!.width,
  );
});

test("Read digital score opens the reviewed MusicXML ahead of the legacy backup", async ({
  page,
}) => {
  const piece = "p28-4";
  await page.route(`**/api/pieces/${piece}/references`, (route) =>
    route.fulfill({
      json: [
        { id: "legacy", filename: "legacy.musicxml", quality: "provisional" },
        { id: "reviewed", filename: "reviewed.musicxml", quality: "verified" },
      ],
    }),
  );
  await page.route("**/api/references/*/musicxml", (route) =>
    route.fulfill({
      contentType: "application/xml",
      body: `<?xml version="1.0" encoding="utf-8"?>\n${musicXml().toString("utf8")}`,
    }),
  );
  await page.route("**/api/library", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    data.pieces = data.pieces.map((entry: Piece) =>
      entry.id === piece ? { ...entry, reference_count: 2 } : entry,
    );
    await route.fulfill({ response, json: data });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Library", exact: true }).tap();
  await page
    .locator(`[data-piece-id="${piece}"]`)
    .getByRole("button", { name: "Open score", exact: true })
    .tap();
  const reviewedScore = page.waitForResponse(
    "**/api/references/reviewed/musicxml",
  );
  await page.getByRole("button", { name: "Read digital score" }).tap();
  expect((await reviewedScore).ok()).toBeTruthy();
  await expect(
    page.getByText(
      "Reviewed digital score. Preview shows the source MusicXML.",
      {
        exact: false,
      },
    ),
  ).toBeVisible();
});
