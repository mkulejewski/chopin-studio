import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("engraves the selected chunk in landscape and removes it during a hidden take", async ({
  page,
}) => {
  const fixture = JSON.parse(
    execFileSync(
      "../.venv/bin/python",
      [
        "-c",
        `
import json, tempfile
from chopin.mobile_content import development_manifest
from chopin.mobile_studio import MobileStudio
with tempfile.TemporaryDirectory() as directory:
    studio = MobileStudio(directory, development_manifest())
    studio.recorder.set_device_connected(True)
    state = studio.dispatch('workspace', {'value':'learning'})
    print(json.dumps({'state': state, 'score': studio.score(state['target']['id'], state['hand'])}))
    studio.close()
`,
      ],
      { encoding: "utf-8" },
    ),
  );
  await page.addInitScript(({ state, score }) => {
    type BridgeReply = (event: { data: string }) => void;
    const calls: string[] = [];
    const bridge: Window["chopinNative"] = {
      onmessage: null,
      postMessage(message) {
        const request = JSON.parse(message);
        let data: unknown = state;
        if (request.operation === "score") data = score;
        if (request.operation === "app_version") data = "test";
        if (request.operation === "finish") {
          state.target.kind = "hidden";
          state.target.id = "hidden-test";
          state.score_visible = false;
          state.active = null;
        }
        if (request.operation === "start")
          state.active = { id: "synthetic", assisted: false };
        if (request.operation === "peek") {
          state.active.assisted = true;
          state.score_visible = true;
        }
        queueMicrotask(() =>
          (bridge.onmessage as BridgeReply)?.({
            data: JSON.stringify({ id: request.id, data }),
          }),
        );
      },
    };
    window.chopinNative = bridge;
  }, fixture);
  await page.setViewportSize({ width: 844, height: 363 });
  await page.goto("/");
  await expect(page.getByText("Digital pitch/attack study")).toBeVisible();
  const score = page.getByRole("region", {
    name: "Digital pitch and attack study",
  });
  await expect(score.locator("figure svg").first()).toBeVisible();
  await expect(score.locator("figure")).toHaveCount(fixture.score.length);
  const scroll = score.getByLabel("Scroll through chunk measures");
  const scoreSize = await score.locator("figure svg").first().boundingBox();
  const scrollSize = await scroll.boundingBox();
  expect(scoreSize!.y + scoreSize!.height).toBeLessThanOrEqual(
    scrollSize!.y + scrollSize!.height + 1,
  );
  const prior = await scroll.evaluate((element) => element.scrollWidth);
  await score.getByRole("button", { name: "Zoom in" }).click();
  await expect
    .poll(
      async () =>
        (await score.locator("figure svg").first().boundingBox())?.height ?? 0,
    )
    .toBeGreaterThan(scoreSize!.height);
  await expect
    .poll(() => scroll.evaluate((element) => element.scrollWidth))
    .toBeGreaterThan(prior);
  expect(
    await scroll.evaluate((element) => {
      element.scrollLeft = 250;
      return element.scrollLeft;
    }),
  ).toBeGreaterThan(0);
  const bounds = await page
    .getByRole("button", { name: "Start attempt" })
    .boundingBox();
  expect(bounds!.y + bounds!.height).toBeLessThan(363);
  await page.getByRole("button", { name: "Start attempt" }).click();
  await page.getByRole("button", { name: "Finish & evaluate" }).click();
  await expect(page.getByText("Recall with the score hidden")).toBeVisible();
  await expect(page.locator("figure")).toHaveCount(0);
  await page.getByRole("button", { name: "Start attempt" }).click();
  await expect(page.locator("figure")).toHaveCount(0);
  await page.getByRole("button", { name: "Reveal score · assisted" }).click();
  await expect(score.locator("figure svg").first()).toBeVisible();
  await page.screenshot({
    path: test.info().outputPath("landscape-learning.png"),
  });
});
