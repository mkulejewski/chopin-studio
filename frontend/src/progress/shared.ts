import { clock } from "../api";
import type { PracticeTarget, Problem, ProgressWork } from "../types/progress";

export const timezone =
  Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
export const tz = "tz=" + encodeURIComponent(timezone);
export const workTitle = (piece: Pick<ProgressWork, "title" | "opus">) =>
  [piece.title, piece.opus].filter(Boolean).join(" · ");
export const duration = (value: number | null) =>
  value === null ? "Unavailable" : clock(Math.round(value));
export const localDate = (date: string | null) =>
  date ? new Date(date).toLocaleDateString() : "—";

export function dateInput(date = new Date()) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

export const rangeLabel = (first: number, last: number) =>
  first === last ? `Measure ${first}` : `Measures ${first}–${last}`;

export const stateLabel = (state: string) =>
  ({
    new: "New observation",
    recurring: "Recurring",
    confirmed: "Confirmed",
    under_practice: "Under practice",
    improving: "Improving",
    provisionally_resolved: "Provisionally resolved",
    resolved_by_user: "Resolved by you",
    reappeared: "Reappeared",
    reference_issue: "Needs score review",
    edition_difference: "Edition difference",
    intentional: "Intentional interpretation",
    dismissed: "Dismissed",
    insufficient_evidence: "Insufficient evidence",
    obsolete_reference: "Historical reference",
  })[state] ?? state;

export function problemTarget(problem: Problem): PracticeTarget {
  return {
    piece_id: problem.piece_id,
    problem_id: problem.id,
    first_measure: problem.practice_first,
    last_measure: problem.practice_last,
    tempo: null,
    label: problem.description,
  };
}
