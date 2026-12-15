import { describe, expect, it } from "vitest";
import { UsageWindow } from "./model";

describe("local usage study", () => {
  it("keeps foreground time by visited panel and excludes hidden time", () => {
    const study = new UsageWindow("practice");
    study.show("practice", 0, true);
    study.show("learning", 1_000, true);
    study.show("learning", 3_000, false);
    study.show("learning-review", 50_000, true);
    expect(study.drain("learning-review", 53_000, false).panels).toEqual({
      practice: 1_000,
      learning: 2_000,
      "learning-review": 3_000,
    });
    expect(study.drain("learning-review", 60_000, false).panels).toEqual({});
  });

  it("counts review setup and return within Learning after successful actions", () => {
    const study = new UsageWindow("learning");
    study.press("review-options", 0);
    study.press("review-select-chunk", 4);
    study.press("review-selected", 8);
    study.startLearning("open-review", 8);
    study.complete("open-review", "learning-review");
    study.show("learning-review", 9, true);
    study.press("review-return", 12);
    study.startLearning("return-to-learning", 12);
    study.complete("return-to-learning", "learning");
    expect(study.drain("learning", 18, true).journeys).toEqual([
      {
        task: "open-review",
        presses: 3,
        changes: 1,
        screens: ["learning", "learning-review"],
        controls: ["review-options", "review-select-chunk", "review-selected"],
      },
      {
        task: "return-to-learning",
        presses: 1,
        changes: 1,
        screens: ["learning-review", "learning"],
        controls: ["review-return"],
      },
    ]);
  });

  it("counts a manual review retake on the same screen and ignores unobserved completions", () => {
    const study = new UsageWindow("learning-review");
    study.complete("start-review-take", "learning-review");
    study.press("review-start-take", 12);
    study.startLearning("start-review-take", 12);
    study.complete("start-review-take", "learning-review");
    expect(study.drain("learning-review", 14, true).journeys).toEqual([
      {
        task: "start-review-take",
        presses: 1,
        changes: 0,
        screens: ["learning-review"],
        controls: ["review-start-take"],
      },
    ]);
  });

  it("links record and stop across a long take and counts the confirmation screen", () => {
    const study = new UsageWindow("practice");
    study.press("record", 100);
    study.startRecording(100);
    study.press("stop", 300_000);
    study.show("stop", 300_000, true);
    study.press("save", 300_100);
    study.complete("save-recording", "session-details");
    expect(study.drain("session-details", 300_200, true).journeys).toEqual([
      {
        task: "save-recording",
        presses: 3,
        changes: 2,
        screens: ["practice", "stop", "session-details"],
        controls: ["record", "stop", "save"],
      },
    ]);
  });
});
