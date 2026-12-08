import type { Piece } from "../api";
import type { Analysis } from "./analysis";

export type PracticeDay = {
  day: string;
  sessions: number;
  recorded_seconds: number;
};
type AssessmentItem = {
  analysis_id: string;
  segment_id: string;
  session_id: string;
  performed: string;
  notes: number;
  assessment: Analysis["result"]["assessment"] | null;
};
export type Objective = {
  id: string;
  piece_id: string;
  title: string;
  category: string;
  first_measure: number | null;
  last_measure: number | null;
  completed: boolean | number;
  revision: number;
  created: string;
  seconds: number;
  details?: {
    state?: string;
    description?: string;
    target?: string;
    baseline?: string;
    assessment?: string;
    problem_id?: string;
  };
  linked_pieces?: string[];
  history?: {
    changed: string;
    state: string;
    details: { observation?: string; milestone?: string };
  }[];
  attributions: {
    id: string;
    session_id: string;
    start: number;
    end: number;
  }[];
};
export type PracticeHistory = {
  notice: string;
  measures: {
    reference_id: string;
    reference_revision?: string;
    measure: number;
    attempts: number;
    seconds: number;
    latest: { missing: number; extra: number; bpm?: number | null };
    history: {
      date: string;
      missing: number;
      extra: number;
      trusted: boolean;
    }[];
  }[];
  recurring_mistakes: {
    measure: number;
    kind: string;
    pitch: number;
    attempts: number;
    history: { date: string; segment_id: string; trusted: boolean }[];
  }[];
  retention: {
    first_measure: number;
    last_measure: number;
    hand: string;
    passes: number;
    tests: number;
    days_since_test: number | null;
    last_passed: boolean;
    last_manual_accepted?: boolean;
    longest_successful_gap_days?: number;
    review_due: boolean;
    manual_recollections: number;
    note_rules: string;
    revision: string;
  }[];
  objectives: Objective[];
};
export type ProgressPiece = Pick<
  Piece,
  | "id"
  | "title"
  | "genre"
  | "opus"
  | "mastery"
  | "intent"
  | "liking"
  | "forgotten"
> & {
  attempts: number;
  seconds: number;
  complete: number | null;
  last_practised: string | null;
  machine: {
    latest_performance: AssessmentItem | null;
    automatic_level:
      | (AssessmentItem & {
          assessment: NonNullable<AssessmentItem["assessment"]>;
        })
      | null;
    revision_suggestion: string | null;
    personal_notes: string;
    personal_level: number | null;
  };
  practice: PracticeHistory;
};

export type TimeTotals = {
  recorded_seconds: number;
  playing_seconds: number | null;
  focused_seconds: number | null;
  idle_seconds: number | null;
  measured_seconds: number;
  manual_seconds: number;
};
export type PieceTime = TimeTotals & {
  attempts: number;
  complete: number;
  first_practised: string | null;
  last_practised: string | null;
};
export type ProgressWork = PieceTime &
  Pick<
    Piece,
    | "id"
    | "title"
    | "opus"
    | "composer"
    | "notes"
    | "intent"
    | "mastery"
    | "liking"
    | "forgotten"
  >;

export type EvidenceCounts = { errors: number; opportunities: number | null };
export type ProblemEvidence = {
  session_id: string;
  segment_id: string;
  analysis_id: string;
  date: string;
  day: string;
  condition: string;
  targeted: boolean;
  bpm: number | null;
  target_bpm: number | null;
  error: boolean;
  success: boolean;
  assessed: boolean;
  alignment_confidence: number | null;
  expected: number[];
  observed: number[];
  beat: number | null;
  excerpt?: import("./analysis").NoteGroup[];
};
export type ProblemDecision = {
  state: string;
  changed: string;
  notes: string;
};
export type Problem = EvidenceCounts & {
  id: string;
  piece_id: string;
  measure: number;
  beat: number | null;
  reference_id: string | null;
  reference_revision: string | null;
  reference_quality: string | null;
  edition: string | null;
  historical: boolean;
  voices: [number | null, number | null, string | null] | null;
  kind: string;
  pitch: number | null;
  observed_pitch: number | null;
  category: string;
  description: string;
  first_measure: number;
  last_measure: number;
  practice_first: number;
  practice_last: number;
  state: string;
  automatic_state: string | null;
  error_days: number;
  first_error: string | null;
  last_error: string | null;
  last_success: string | null;
  successes_after_error: number;
  recent: EvidenceCounts;
  earlier: EvidenceCounts;
  conditions: Record<string, EvidenceCounts & { state: string }>;
  tempo_conditions: Record<string, EvidenceCounts & { state: string }>;
  decision: ProblemDecision | null;
  related_ids: string[];
  related_versions: string[];
};
export type ProblemDetail = Problem & {
  evidence: ProblemEvidence[];
  decision_history: ProblemDecision[];
  focused_seconds: number | null;
  scan_page?: { volume: string; page: number };
  resolution_rules: {
    successes: number;
    days: number;
    recent_attempts: number;
  };
};
export type PassageGroup = {
  id: string;
  piece_id: string;
  title: string;
  first_measure: number;
  last_measure: number;
  members: string[];
  revision: number;
};
export type PracticeTarget = {
  piece_id: string;
  problem_id: string;
  first_measure: number;
  last_measure: number;
  tempo: number | null;
  label: string;
};
export type ProgressLinks = {
  practise: (target: PracticeTarget) => void;
  recall: (pieceId: string, range?: [number, number]) => void;
  learning: (pieceId: string) => void;
  canLearn: (pieceId: string) => boolean;
  analysis: (sessionId: string, segmentId: string, analysisId?: string) => void;
  reference: (
    pieceId: string,
    referenceId: string | null,
    measure: number,
  ) => void;
};
export type CalendarDay = TimeTotals & {
  day: string;
  sessions: number;
  learning_seconds: number;
};
export type WeeklyTime = Pick<
  CalendarDay,
  "day" | "recorded_seconds" | "manual_seconds" | "focused_seconds"
>;
export type Calendar = {
  days: CalendarDay[];
  weeks: WeeklyTime[];
  practice_days: number;
  pieces: Pick<
    ProgressWork,
    | "id"
    | "title"
    | "opus"
    | "composer"
    | "intent"
    | "focused_seconds"
    | "recorded_seconds"
    | "manual_seconds"
  >[];
  delayed_passes: number;
  acquired_chunks: number;
  open_objectives: number;
};
export type RecallHistory = PracticeHistory["retention"][number] & {
  current: boolean;
  scope: string;
  assisted: number;
  interval_days: number;
  days_since_pass: number | null;
  due?: string;
};
export type AttemptHistory = {
  analysis_id: string;
  segment_id: string;
  session_id: string;
  date: string;
  day: string;
  condition: string;
  reference_id: string;
  reference_revision: string;
  trusted: boolean;
  metrics: Record<string, number | null>;
  focused_hours: number | null;
  first: number | null;
  last: number | null;
};
export type ManualEntry = {
  id: string;
  piece_id: string | null;
  started: string;
  seconds: number;
  kind: string;
  notes: string;
};
export type Development = {
  time: PieceTime;
  references: {
    id: string;
    quality: string;
    edition: string;
    revision: string;
    measures: number[];
  }[];
  measure_evidence: PracticeHistory["measures"];
  objectives: Objective[];
  attempts: AttemptHistory[];
  personal: {
    changed: string;
    before: Record<string, unknown>;
    after: Record<string, unknown>;
  }[];
  machine: ProgressPiece["machine"];
  retention: RecallHistory[];
  learning: {
    revision: string;
    hand: string;
    stage: { kind: string; start: number; end: number } | null;
    hands: {
      hand: string;
      completed: number;
      stages: number;
      manual_chunks: { start: number; end: number }[];
    }[];
  } | null;
  self_recall: {
    id: string;
    tested: string;
    scope: string;
    result: string;
    first_measure: number | null;
    last_measure: number | null;
    hand: string;
    notes: string;
  }[];
  manual: ManualEntry[];
};
export type Suggestion = {
  id: string;
  piece_id: string;
  category: string;
  reason: string;
  pinned: boolean;
  problem_id?: string;
  action: string;
};
