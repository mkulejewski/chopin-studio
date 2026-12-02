import { expect, test } from "@playwright/test";
import type { Piece } from "../src/api";
import { setLearntPieces } from "./repertoire-fixture";

test("Practice draws from Learnt on each opening, even after using Learning", async ({
  page,
}) => {
  const { pieces }: { pieces: Piece[] } = await (
    await page.request.get("/api/library")
  ).json();
  const learnt = pieces.filter((piece) =>
    ["w64-2", "w70-1"].includes(piece.id),
  );
  expect(learnt).toHaveLength(2);
  await setLearntPieces(page, ["w64-2"], ["w70-1"]);
  await page.addInitScript(() => {
    localStorage.setItem("chopin-learning-piece", "e25-1");
    localStorage.setItem("chopin-piece", "n9-1");
    Math.random = () => Number(sessionStorage.getItem("random-value") ?? 0);
  });

  await page.goto("/");
  await expect(page.locator(".breadcrumb")).toHaveText("Your studio Practice");
  await expect(page.locator(".piece-info")).toContainText(
    learnt[0].musical_key,
  );
  await page.getByRole("button", { name: "Library", exact: true }).click();
  await page.evaluate(() => sessionStorage.setItem("random-value", "0.99"));
  await page.getByRole("button", { name: "Practice", exact: true }).click();
  await expect(page.locator(".piece-info")).toContainText(
    learnt[0].musical_key,
  );
  await page.reload();
  await expect(page.locator(".piece-info")).toContainText(
    learnt[1].musical_key,
  );
  expect(await page.evaluate(() => localStorage.getItem("chopin-piece"))).toBe(
    "n9-1",
  );
});

test("reopening Practice during a recording keeps the recording's piece", async ({
  page,
}) => {
  await setLearntPieces(page, ["w64-2"]);
  expect(
    (
      await page.request.put("/api/live/context", {
        data: { piece_id: "n9-1" },
      })
    ).ok(),
  ).toBe(true);
  expect((await page.request.post("/api/record/start")).ok()).toBe(true);
  try {
    const contexts: (string | null)[] = [];
    page.on("request", (request) => {
      if (request.url().endsWith("/api/live/context"))
        contexts.push(request.postDataJSON().piece_id);
    });
    await page.goto("/");
    await expect(
      page.getByText("Session recording", { exact: true }),
    ).toBeVisible();
    await expect(page.locator(".piece-info")).toContainText("B-flat minor");
    await expect.poll(() => contexts.length).toBeGreaterThan(0);
    expect(contexts.every((pieceId) => pieceId === "n9-1")).toBe(true);
  } finally {
    await page.unrouteAll({ behavior: "wait" });
    expect((await page.request.post("/api/record/stop")).ok()).toBe(true);
  }
});
