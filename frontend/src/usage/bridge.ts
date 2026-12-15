import type { LearningTask, Panel, Task } from "./model";

export const usageEvent = "chopin-usage-study";
export const touchControl = "chopin-control-activation";
export type Signal =
  | { kind: "panel"; panel: Panel | null }
  | { kind: "learning-review"; active: boolean }
  | { kind: "learning-start"; task: LearningTask }
  | { kind: "finish"; task: Task; destination?: Panel }
  | { kind: "record-start" | "record-cancel" };

// A production-mode build eliminates the emitter and its calls' effects.
export function usage(signal: Signal) {
  if (import.meta.env.MODE === "usage-study") {
    window.dispatchEvent(
      new CustomEvent<Signal>(usageEvent, { detail: signal }),
    );
  }
}
