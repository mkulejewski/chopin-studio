import { expect, test } from "@playwright/test";

test("touch Progress follows saved recurrence evidence into targeted Practice", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Progress", exact: true }).tap();
  const navigation = page.getByRole("navigation", {
    name: "Progress destinations",
  });
  await expect(
    navigation.getByRole("button", { name: "Overview" }),
  ).toHaveAttribute("aria-current", "page");
  await expect(
    page.getByRole("heading", { name: "Practice calendar" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: /0:00 logged or recorded/ }).first(),
  ).toBeVisible();

  await navigation.getByRole("button", { name: "Problem passages" }).tap();
  await page.getByRole("button", { name: "Persistent", exact: true }).tap();
  const card = page.getByRole("button", {
    name: /Possible octave substitution.*2\/3 assessed attempts/,
  });
  await expect(card).toBeVisible();
  await card.tap();
  await expect(
    page.getByText("Expected F♯4 · Played F♯3", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Compare attempts" }),
  ).toBeEnabled();

  await page
    .getByRole("button", { name: "Open in Analysis", exact: true })
    .tap();
  await expect(
    page.getByRole("heading", { name: "A closer look at your playing." }),
  ).toBeVisible();
  await expect(page.getByLabel("Select analysis session")).not.toHaveValue("");
  await page.getByRole("button", { name: "Progress", exact: true }).tap();
  await page.getByRole("button", { name: "Inspect reference note" }).tap();
  await expect(
    page.getByRole("heading", { name: "Digital Score Studio" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Back to Progress" }).tap();
  await page
    .getByRole("button", { name: "Practise passage", exact: true })
    .tap();
  await expect(
    page.getByText("Possible octave substitution · Measures 2–4"),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Stop session" })).toHaveCount(
    0,
  );
  await page.getByLabel("Optional tempo target").fill("72");
  await page.getByRole("button", { name: "Set practice range" }).tap();
  await page.getByRole("button", { name: "Clear passage context" }).tap();
  await expect(
    page.getByRole("button", { name: "Set practice range" }),
  ).toHaveCount(0);
});

test("Progress measures and recall remain usable at the browser viewport", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Progress", exact: true }).tap();
  const navigation = page.getByRole("navigation", {
    name: "Progress destinations",
  });
  await navigation.getByRole("button", { name: "Repertoire" }).tap();
  await page.getByRole("searchbox", { name: "Find a piece" }).fill("9 No. 1");
  await page
    .getByRole("button", { name: /Nocturne.*9.*No\. 1.*recorded/ })
    .tap();
  await page.getByRole("button", { name: "Measure 3, 1 candidates" }).tap();
  await expect(
    page.getByRole("button", { name: "Practise selected range", exact: true }),
  ).toBeVisible();
  const viewport = page.viewportSize()!;
  expect(
    await page.locator("body").evaluate((body) => body.scrollWidth),
  ).toBeLessThanOrEqual(viewport.width);
  await page
    .getByRole("button", { name: "Review from memory", exact: true })
    .tap();
  await expect(
    page.getByRole("heading", { name: "Self-assessed recall · Measure 3" }),
  ).toBeVisible();
  await page.getByLabel("Outcome").selectOption("recalled");
  await page.getByRole("button", { name: "Save self-assessment" }).tap();
  await expect(
    page.getByRole("heading", { name: /Self-assessed recall/ }),
  ).toHaveCount(0);
});
