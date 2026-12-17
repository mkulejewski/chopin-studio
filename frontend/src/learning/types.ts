import type { Piece, Settings, Volume } from "../api";

export type Config = {
  visible: number;
  hidden: number;
  connections: number;
  auto_continue: boolean;
  auto_finish: boolean;
  auto_restart_on_mistake: boolean;
  review_measure_retry?: boolean;
};
export type Chunk = {
  start: number;
  end: number;
  section: number;
  label: string;
  focus: string;
};
export type Target = {
  review_measure_retry?: boolean;
  review_full_target?: Target;
  review_mode?:
    "expanding" | "learned-passage" | "learned-passages" | "selected-chunks";
  review_chunk_indices?: number[];
  passage_number?: number;
  passage_count?: number;
  chunk_count?: number;
  total_chunks?: number;
  review_complete?: boolean;
  id: string;
  kind: string;
  start: number;
  end: number;
  chunk: number;
  focus: string;
};
export type NoteError = {
  kind: string;
  id?: string;
  pitch: number;
  name: string;
  measure?: number;
  measure_boundary?: [number, number];
  staff?: number;
};
export type Result = {
  passed: boolean;
  manual_accepted?: boolean;
  review_sequence_accepted?: boolean;
  capture_ok?: boolean;
  notice: string;
  errors: NoteError[];
  error_count: number;
  played_attacks?: number;
  errors_truncated?: boolean;
  assisted?: boolean;
  aborted?: boolean;
  restarted?: boolean;
  auto_restarted?: boolean;
};
export type Variant = {
  note_id: string;
  action: string;
  pitch: number;
  reason: string;
  measure: number;
  original_pitch: number;
  spelling?: { step: string; alter: number; octave: number } | null;
};
export type LearningAttempt = {
  id: string;
  session_id: string | null;
  status: string;
  target: Target;
  result: Result | null;
};
export type Snapshot = {
  lesson: {
    title: string;
    piece_id: string;
    source: { pdf_pages: [number, number] };
    plan_summary?: string;
    reference_status?: string;
    section_order?: number[];
    review_gaps?: string[];
    analysis_status: string;
    revision: string;
    scope: string;
    reviewer: string;
    corrections: unknown[];
    sections: { start: number; end: number; title: string }[];
  };
  ready: boolean;
  default_chunks?: Chunk[];
  automatic_ready: boolean;
  source_notice: string;
  controller_error: string | null;
  target_page: number;
  manual_chunks: { learnt: boolean; review: boolean }[];
  profile: {
    previous_profile?: { revision: string };
    config: Config;
    hand?: "both" | "right" | "left";
    chunks: Chunk[];
    variants: Variant[];
    corrections?: Variant[];
    stage_index: number;
    generation: number;
    streak: number;
    completed: string[];
    automatic_completed?: Record<string, unknown>;
  };
  target: Target | null;
  learning_target: Target | null;
  review: {
    active: boolean;
    learned_start: number | null;
    current_start: number;
    learned_end: number | null;
    current_end: number | null;
    learned_passages?: [number, number][];
    learned_last_page?: [number, number] | null;
  };
  active: {
    mistake_detected?: boolean;
    mistake_measure?: number | null;
    id: string;
    session_id: string;
    target: Target;
    assisted: boolean;
  } | null;
  pending_at: number | null;
  progress: { completed: number; total: number };
  history: LearningAttempt[];
  review_passage_attempts?: LearningAttempt[];
};
export type LearningProps = {
  pieces: Piece[];
  volumes: Volume[];
  settings: Settings;
  onError: (error: unknown) => void;
  onLibrary: () => void;
  onProgress?: (id: string) => void;
  onPieceChange: (pieceId: string) => void;
  ruleFocus?: { pieceId: string; noteId: string; correction: boolean } | null;
};
export type LessonChoice = {
  piece_id: string;
  title: string;
  reviewed_lesson?: boolean;
  certification_available: boolean;
};
