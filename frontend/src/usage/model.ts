export const panels = {
  practice: "Practice",
  "practice-passage": "Practice passage",
  "practice-recall": "Practice recall",
  learning: "Learning lesson",
  "learning-review": "Learning review",
  "library-scores": "Score Library",
  "library-recordings": "Recordings Library",
  "library-digitization": "Score Review",
  "library-details": "Library piece details",
  sessions: "Sessions",
  "session-details": "Session details",
  "audio-cleanup": "Audio cleanup",
  analysis: "Analysis",
  "take-analysis": "Take analysis",
  progress: "Progress",
  "piece-progress": "Piece Progress",
  "problem-progress": "Recurring problem",
  certification: "Score certification",
  reference: "Reference evidence",
  settings: "Settings",
  stop: "Stop confirmation",
  edit: "Edit piece",
  shutdown: "Shutdown confirmation",
} as const;

export const actions = {
  "nav-practice": "Practice navigation",
  "nav-learning": "Learning navigation",
  "nav-library": "Library navigation",
  "nav-sessions": "Sessions navigation",
  "nav-analysis": "Analysis navigation",
  "nav-progress": "Progress navigation",
  settings: "Open Settings",
  "dismiss-dialog": "Close dialog",
  record: "Record session",
  stop: "Stop session",
  save: "Stop & save session",
  "keep-recording": "Keep recording",
  "choose-score": "Choose or change score",
  score: "Open score in Practice",
  "clear-score": "Clear score",
  "show-controls": "Show controls",
  "hide-controls": "Hide controls",
  "open-lesson": "Open in Learning",
  "library-scores": "Score Library",
  "library-recordings": "Recordings Library",
  "library-digitization": "Score Review",
  "library-filters": "Library filters",
  "open-sessions": "Browse sessions",
  session: "Open session",
  "all-sessions": "All sessions",
  "open-analysis": "Open analysis",
  "select-analysis": "Select analysis session",
  "audio-cleanup": "Audio cleanup",
  "edit-timeline": "Edit session timeline",
  "piece-progress": "View piece Progress",
  "next-page": "Next score page",
  "previous-page": "Previous score page",
  "review-options": "Review selected chunks (open options)",
  "review-select-chunk": "Toggle chunk for review",
  "review-include-current": "Include current chunk",
  "review-selected": "Start selected review",
  "review-all-passages": "Review all learned passages",
  "review-passage": "Review a learned passage",
  "review-last-page": "Review last page",
  "review-learned": "Review learned chunks",
  "review-expanding": "Review all learned · build backward",
  "review-chunk": "Review a learned chunk",
  "review-start-take": "Start review take",
  "review-return": "Return to learning",
  "review-return-chunk": "Return to learning from the chunk map",
  "learning-start": "Start Learning attempt",
  "learning-finish": "Finish & evaluate",
  "learning-pause": "Pause Learning",
  "learning-restart": "Restart Learning take",
  "review-retake": "Retake last measure",
  "review-restart": "Restart whole review",
  other: "Other controls",
} as const;

export const tasks = {
  "open-practice-score": "Open a Practice score",
  "open-learning": "Open Learning",
  "open-take-analysis": "Open a take in Analysis",
  "save-recording": "Record and save a Practice session",
  "open-review": "Open a Learning review",
  "start-review-take": "Start a review take",
  "return-to-learning": "Return to the lesson",
} as const;

export type Panel = keyof typeof panels;
export type Action = keyof typeof actions;
export type Task = keyof typeof tasks;
export type Totals<Key extends string> = Partial<Record<Key, number>>;
export type Preference = { enabled: boolean; generation: number };
type Path = {
  presses: number;
  changes: number;
  screens: Panel[];
  controls: Action[];
};
export type LearningTask =
  "open-review" | "start-review-take" | "return-to-learning";
type Journey = Path & { task: Task };
export type Batch = {
  actions: Totals<Action>;
  panels: Totals<Panel>;
  journeys: Journey[];
};
export type Report = Omit<Batch, "journeys"> & {
  tasks: Partial<
    Record<
      Task,
      {
        completed: number;
        median_presses: number;
        median_changes: number;
        paths: { screens: Panel[]; controls: Action[]; count: number }[];
      }
    >
  >;
};

const newPath = (panel: Panel): Path => ({
  presses: 0,
  changes: 0,
  screens: [panel],
  controls: [],
});
const newBatch = (): Batch => ({ actions: {}, panels: {}, journeys: [] });
const navigationGap = 120_000;

function visit(path: Path | undefined, panel: Panel) {
  if (!path || path.screens.at(-1) === panel) return;
  path.changes = Math.min(path.changes + 1, 10_000);
  if (path.screens.length === 12) path.screens.pop();
  path.screens.push(panel);
}

function increment(path: Path | undefined, action: Action) {
  if (!path) return;
  path.presses = Math.min(path.presses + 1, 10_000);
  if (path.controls.length === 12) path.controls.pop();
  path.controls.push(action);
}

const learningActions: Record<LearningTask, readonly Action[]> = {
  "open-review": [
    "review-selected",
    "review-all-passages",
    "review-passage",
    "review-last-page",
    "review-learned",
    "review-expanding",
    "review-chunk",
  ],
  "start-review-take": ["review-start-take"],
  "return-to-learning": ["review-return", "review-return-chunk"],
};

/** A window buffers aggregate counts and bounded, completed workflow paths. */
export class UsageWindow {
  private batch = newBatch();
  private navigation?: Path;
  private recording?: Path;
  private reviewSetup?: Path;
  private learning = new Map<LearningTask, Path>();
  private lastPress = -Infinity;
  private lastAction?: Action;
  private foregroundSince?: number;

  constructor(private panel: Panel | null) {}

  show(panel: Panel | null, now: number, foreground: boolean) {
    if (this.panel !== null && this.foregroundSince !== undefined) {
      const elapsed = Math.round(now - this.foregroundSince);
      // A suspended machine or a frozen page should add at most one interval.
      if (elapsed > 0) {
        this.batch.panels[this.panel] = Math.min(
          60_000,
          (this.batch.panels[this.panel] ?? 0) + Math.min(elapsed, 10_000),
        );
      }
    }
    this.foregroundSince = foreground ? now : undefined;
    this.panel = panel;
    if (now - this.lastPress >= navigationGap) {
      this.navigation = undefined;
      this.reviewSetup = undefined;
    }
    if (panel === null) return;
    visit(this.navigation, panel);
    visit(this.recording, panel);
    if (panel !== "learning" && panel !== "learning-review") {
      this.reviewSetup = undefined;
      this.learning.clear();
    }
  }

  press(action: Action, now: number) {
    if (this.panel === null) return;
    this.batch.actions[action] = Math.min(
      10_000,
      (this.batch.actions[action] ?? 0) + 1,
    );
    if (!this.navigation || now - this.lastPress >= navigationGap) {
      this.navigation = newPath(this.panel);
      if (now - this.lastPress >= navigationGap) {
        this.reviewSetup = undefined;
        this.learning.clear();
      }
    }
    this.lastPress = now;
    this.lastAction = action;
    increment(this.navigation, action);
    increment(this.recording, action);
    if (
      (this.panel === "learning" || this.panel === "learning-review") &&
      (action === "review-options" ||
        action === "review-select-chunk" ||
        action === "review-include-current")
    ) {
      this.reviewSetup ??= newPath(this.panel);
      increment(this.reviewSetup, action);
      increment(this.learning.get("open-review"), action);
    }
  }

  startRecording(now: number) {
    this.recording = this.panel === null ? undefined : newPath(this.panel);
    if (this.lastAction === "record" && now - this.lastPress < 250)
      increment(this.recording, "record");
  }

  cancelRecording() {
    this.recording = undefined;
  }

  startLearning(task: LearningTask, now: number) {
    const action = this.lastAction;
    const panel = this.panel;
    if (
      (panel !== "learning" && panel !== "learning-review") ||
      !action ||
      now - this.lastPress >= 250 ||
      !learningActions[task].includes(action)
    )
      return;
    const usesSetup =
      action === "review-selected" || action === "review-learned";
    const setup = usesSetup ? this.reviewSetup : undefined;
    const path =
      this.learning.get(task) ??
      (setup
        ? {
            ...setup,
            screens: [...setup.screens],
            controls: [...setup.controls],
          }
        : newPath(panel));
    increment(path, action);
    this.learning.set(task, path);
  }

  complete(task: Task, destination?: Panel) {
    let path: Path | undefined;
    if (task === "save-recording") {
      path = this.recording;
      this.recording = undefined;
    } else if (
      task === "open-review" ||
      task === "start-review-take" ||
      task === "return-to-learning"
    ) {
      path = this.learning.get(task);
      this.learning.delete(task);
      this.reviewSetup = undefined;
    } else {
      path = this.navigation;
    }
    if (path?.presses) {
      if (destination) visit(path, destination);
      this.batch.journeys.push({ task, ...path });
      if (this.batch.journeys.length > 40) this.batch.journeys.shift();
    }
    this.navigation = undefined;
  }

  drain(panel: Panel | null, now: number, foreground: boolean): Batch {
    this.show(panel, now, foreground);
    const batch = this.batch;
    this.batch = newBatch();
    return batch;
  }
}
