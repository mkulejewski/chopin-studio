import type { LearningTask, Panel, Task } from "./model";

export const touchControl = "chopin-control-activation";
export type Signal =
  | { kind: "panel"; panel: Panel | null }
  | { kind: "learning-review"; active: boolean }
  | { kind: "learning-start"; task: LearningTask }
  | { kind: "finish"; task: Task; destination?: Panel }
  | { kind: "record-start" | "record-cancel" };

let listener: ((signal: Signal) => void) | undefined;
export let measuring = false;

export function observeUsage(receive: (signal: Signal) => void) {
  listener = receive;
}

export function setMeasuring(active: boolean) {
  measuring = active;
}

export function usage(signal: Signal) {
  listener?.(signal);
}
