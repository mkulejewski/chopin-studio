import { Check, Eye, EyeOff, Pause, Play, RotateCcw } from "lucide-react";
import { useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { TouchButton as Button } from "../TouchButton";
import { kindName, range } from "./format";
import type { NoteError, Result, Snapshot, Target } from "./types";

type Props = {
  data: Snapshot;
  busy: boolean;
  editing: boolean;
  rule: NoteError | null;
  run: (
    path: string,
    body?: unknown,
    method?: string,
  ) => Promise<boolean | undefined>;
  target: Target | null;
  required: number | null;
  hidden: boolean;
  peek: boolean;
  setPeek: Dispatch<SetStateAction<boolean>>;
  countDown: number;
  pedalStatus: string;
  previousResult: Result | null | undefined;
};

function SelectedChunkReview({
  data,
  disabled,
  run,
}: {
  data: Snapshot;
  disabled: boolean;
  run: Props["run"];
}) {
  const [selected, setSelected] = useState<number[]>([]);
  const learned = data.profile.chunks.flatMap((chunk, index) =>
    data.manual_chunks[index]?.learnt ? [{ ...chunk, index }] : [],
  );
  const chosen = learned.filter(({ index }) => selected.includes(index));

  return (
    <details className="learning-panel-disclosure">
      <summary data-usage-action="review-options">
        Review selected chunks
      </summary>
      <div className="learning-controls learning-passage-controls">
        <fieldset className="learning-chunk-picker" disabled={disabled}>
          <legend>Choose learned chunks</legend>
          <div className="learning-chunk-options">
            {learned.map(({ index, start, end }) => (
              <label key={index}>
                <input
                  data-usage-action="review-select-chunk"
                  type="checkbox"
                  checked={selected.includes(index)}
                  onChange={(event) => {
                    const checked = event.target.checked;
                    setSelected((previous) =>
                      checked
                        ? [...previous, index]
                        : previous.filter((item) => item !== index),
                    );
                  }}
                />
                {range(start, end)}
              </label>
            ))}
          </div>
          <Button
            className="primary"
            data-usage-action="review-selected"
            disabled={chosen.length === 0}
            onClick={() =>
              void run("/review", {
                mode: "selected-chunks",
                chunk_indices: chosen.map(({ index }) => index),
                generation: data.profile.generation,
              })
            }
          >
            Start selected review
          </Button>
        </fieldset>
      </div>
    </details>
  );
}

export function LearningReviewOptions({
  data,
  busy,
  editing,
  rule,
  run,
}: Pick<Props, "data" | "busy" | "editing" | "rule" | "run">) {
  const passages = data.review.learned_passages ?? [];
  const lastPage = data.review.learned_last_page;
  const disabled = busy || !data.ready || editing || !!rule;
  if (data.active || passages.length === 0) return null;

  return (
    <div
      className="learning-review-options"
      role="group"
      aria-label="Learned passages"
    >
      <div className="learning-controls learning-passage-controls">
        <Button
          disabled={disabled}
          data-usage-action="review-all-passages"
          onClick={() => void run("/review", { mode: "learned-passages" })}
        >
          <RotateCcw size={16} />
          Review all learned passages
        </Button>
        {passages.length > 1 &&
          passages
            .filter(
              ([start, end]) =>
                start !== lastPage?.[0] || end !== lastPage?.[1],
            )
            .map(([start, end]) => (
              <Button
                data-usage-action="review-passage"
                key={start}
                disabled={disabled}
                onClick={() =>
                  void run("/review", {
                    mode: "learned-passage",
                    passage_start: start,
                  })
                }
              >
                Review {range(start, end)}
              </Button>
            ))}
        {lastPage && (
          <Button
            disabled={disabled}
            data-usage-action="review-last-page"
            onClick={() =>
              void run("/review", {
                mode: "learned-passage",
                passage_start: lastPage[0],
                passage_end: lastPage[1],
              })
            }
          >
            Review last page ({range(...lastPage)})
          </Button>
        )}
      </div>
      <SelectedChunkReview
        key={data.profile.generation}
        data={data}
        disabled={disabled}
        run={run}
      />
    </div>
  );
}

export function LearningControls({
  data,
  busy,
  editing,
  rule,
  run,
  target,
  required,
  hidden,
  peek,
  setPeek,
  countDown,
  pedalStatus,
  previousResult,
}: Props) {
  const review = target?.review_full_target ?? target;
  const selectedReview = review?.review_mode === "selected-chunks";
  const repeatChunks =
    selectedReview && review.review_complete && review.review_chunk_indices;
  const passageReview =
    review?.review_mode === "learned-passages" || selectedReview
      ? review
      : null;
  const passageLabel = selectedReview
    ? "Selected chunks"
    : "All learned passages";

  return (
    <div className="learning-target">
      <div>
        {!data.active && (
          <label className="learning-hand-control">
            Hands
            <select
              aria-label="Practice hands"
              title="Progress is saved separately for each hand. Finish or pause the current attempt before switching."
              value={data.profile.hand || "both"}
              disabled={busy || editing || !!rule}
              onChange={(event) =>
                void run("/hand", { hand: event.target.value }, "PUT")
              }
            >
              <option value="both">Both hands</option>
              <option value="right">Right hand</option>
              <option value="left">Left hand</option>
            </select>
          </label>
        )}
        {!data.automatic_ready && (
          <p className="learning-reference-badge">
            Scan study · self-assessed progress · digital notes provisional
          </p>
        )}
        <span className="eyebrow">{kindName(target?.kind)}</span>
        <p className="learning-location">
          {data.review.active ? "This review starts" : "Current chunk starts"}{" "}
          on PDF page {data.target_page}
        </p>
        <h2>
          {target
            ? `Measures ${range(target.start, target.end)}`
            : "All note-recall stages complete"}
        </h2>

        <p className="muted">
          {data.review.active
            ? "Review only: no repetition quota or stage advancement."
            : target
              ? `${data.profile.streak} / ${required} consecutive ${data.automatic_ready ? "correct" : "self-assessed remembered"} attempts in this stage.`
              : ""}
        </p>
      </div>
      {target?.review_mode === "expanding" && (
        <p role="status">
          {target.review_complete
            ? "Expanding review complete · all learned chunks recalled."
            : `Build backward · last ${target.chunk_count} of ${target.total_chunks} learned chunks. An unassisted pass or marking the finished take correct adds up to two earlier chunks.`}
        </p>
      )}
      {passageReview && (
        <p role="status">
          {passageReview.review_complete
            ? `${passageLabel} reviewed.`
            : `${passageLabel} · passage ${passageReview.passage_number} of ${passageReview.passage_count}`}
        </p>
      )}
      <div className="learning-controls">
        {data.active ? (
          <>
            <span className="learning-recording">
              <span className="record-dot" /> MIDI recording
            </span>
            <Button
              className="primary"
              disabled={busy}
              data-usage-action="learning-finish"
              onClick={() => void run("/finish")}
            >
              <Check size={18} />
              Finish & evaluate
            </Button>
            <Button
              title={
                data.review.active
                  ? "Save this take and retake the current measure"
                  : "Restart immediately and keep your correct-attempt streak"
              }
              disabled={busy || (data.review.active && !data.automatic_ready)}
              data-usage-action={
                data.review.active ? "review-retake" : "learning-restart"
              }
              onClick={() =>
                void run("/restart-take", { attempt_id: data.active!.id })
              }
            >
              <RotateCcw size={18} />{" "}
              {data.review.active ? "Retake last measure" : "Restart take"}
            </Button>
            {data.review.active && (
              <Button
                disabled={busy}
                data-usage-action="review-restart"
                onClick={() =>
                  void run("/restart-take", {
                    attempt_id: data.active!.id,
                    whole_take: true,
                  })
                }
              >
                Restart whole review
              </Button>
            )}
          </>
        ) : repeatChunks ? (
          <Button
            className="primary"
            disabled={
              busy || !data.ready || !!data.pending_at || editing || !!rule
            }
            data-usage-action="review-selected"
            onClick={() =>
              void run("/review", {
                mode: "selected-chunks",
                chunk_indices: repeatChunks,
                generation: data.profile.generation,
              })
            }
          >
            <RotateCcw size={18} />
            Repeat selected review
          </Button>
        ) : (
          target &&
          !passageReview?.review_complete && (
            <Button
              className="primary"
              disabled={
                busy || !data.ready || !!data.pending_at || editing || !!rule
              }
              data-usage-action={
                data.review.active ? "review-start-take" : "learning-start"
              }
              onClick={() => void run("/start")}
            >
              <Play size={18} />
              {data.review.active ? "Start review" : "Start attempt"}
            </Button>
          )
        )}
        {data.review.active && (
          <Button
            disabled={busy}
            data-usage-action="review-return"
            onClick={() => void run("/review/leave")}
          >
            Return to learning
          </Button>
        )}
        {(data.active || data.pending_at) && (
          <Button
            disabled={busy}
            data-usage-action="learning-pause"
            onClick={() => void run("/pause")}
          >
            <Pause size={18} />
            Pause learning
          </Button>
        )}
        {target && !data.review.active && (
          <Button
            disabled={busy || !data.ready || editing || !!rule}
            title="Advance by your own memory assessment without completing the remaining repetitions"
            onClick={() =>
              void run("/advance", {
                stage_id: target.id,
                generation: data.profile.generation,
              })
            }
          >
            Next stage
          </Button>
        )}
        {hidden && target && (
          <Button
            disabled={busy}
            onClick={async () => {
              if (!peek) {
                if (await run("/peek")) setPeek(true);
              } else setPeek(false);
            }}
          >
            {peek ? <EyeOff size={18} /> : <Eye size={18} />}
            {peek ? "Hide score" : "Peek at score"}
          </Button>
        )}
      </div>
      {data.pending_at && (
        <p role="status">
          Next {data.review.active ? "review" : "attempt"} starts in {countDown}
          s. Pause to keep the result open.
        </p>
      )}
      {pedalStatus && <p role="status">{pedalStatus}</p>}
      {(data.review.active
        ? data.profile.config.review_measure_retry
        : data.profile.config.auto_restart_on_mistake) &&
        data.automatic_ready && (
          <p className="muted">
            {data.review.active
              ? "Mistake sound and measure rewind are on. Release all keys, replay the indicated measure, and keep playing through the review."
              : "Auto-restart on mistakes is on. Release all keys to restart."}
          </p>
        )}
      {data.active && previousResult?.auto_restarted && (
        <p role="status">
          {data.review.active
            ? `Retake measure ${target?.start}. Previous MIDI saved; your learning progress is unchanged.`
            : "Take automatically restarted. Previous MIDI saved; your streak is unchanged."}
        </p>
      )}
      {data.active?.mistake_detected && (
        <p role="alert">
          Pitch/order mismatch detected.{" "}
          {data.active.mistake_measure == null
            ? "Measure location is uncertain; finish or restart the whole review."
            : `Release all keys and retake measure ${data.active.mistake_measure}.`}
        </p>
      )}
      {target?.review_measure_retry && (
        <p role="status">
          Restart from the beginning of measure {target.start} and continue
          through measure {target.end}. Recording stays active across measures;
          no button press is needed to continue. Score peeks stay recorded.
        </p>
      )}
    </div>
  );
}
