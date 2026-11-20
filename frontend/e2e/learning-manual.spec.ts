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
    name: `Reverse learnt flag for measures ${start}–${end}`,
    exact: true,
  });
  await mark.click();
  await expect(reverse).toBeVisible();
  const progress = await (
    await request.get("/api/learning/progress/export")
  ).json();
  expect(progress.changes.at(-1).target.hand).toBe("right");
  expect(progress.changes.at(-1).learnt).toBe(true);
  await reverse.click();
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
