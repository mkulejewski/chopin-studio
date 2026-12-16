import { Check } from "lucide-react";
import { useState, type Dispatch, type SetStateAction } from "react";
import { LearningStaves } from "../LearningStaves";
import { TouchButton as Button } from "../TouchButton";
import { range } from "./format";
import type { NoteError, Result, Snapshot } from "./types";

type Props = {
  result: Result;
  data: Snapshot;
  busy: boolean;
  run: (
    path: string,
    body?: unknown,
    method?: string,
  ) => Promise<boolean | undefined>;
  pieceId: string;
  scoreVisible: boolean;
  setRule: Dispatch<SetStateAction<NoteError | null>>;
  setFixReference: Dispatch<SetStateAction<boolean>>;
  setReason: Dispatch<SetStateAction<string>>;
  setReplacement: Dispatch<SetStateAction<string>>;
  setAction: Dispatch<SetStateAction<string>>;
};

export function AttemptReview({
  result,
  data,
  busy,
  run,
  pieceId,
  scoreVisible,
  setRule,
  setFixReference,
  setReason,
  setReplacement,
  setAction,
}: Props) {
  const passages = data.review_passage_attempts;
  const [passageId, setPassageId] = useState("");
  const evidence =
    passages?.find((take) => take.id === passageId) ??
    passages?.[0] ??
    data.history[0];
  const evidenceResult = evidence.result ?? result;
  const expandingReview = data.history[0].target.review_mode === "expanding";
  const original = data.history[0].target.review_full_target;
  const currentReview = data.target?.review_full_target || data.target;
  const currentReviewSequence =
    original?.review_mode === "expanding" &&
    data.history[0].target.end === original.end &&
    currentReview?.id === original.id &&
    !currentReview.review_complete;
  return (
    <div
      className={`learning-card learning-result ${!passages && result.passed ? "passed" : ""}`}
      role="status"
    >
      <h2>
        {passages
          ? "Passage review complete"
          : result.review_sequence_accepted
            ? "Review sequence marked correct"
            : result.manual_accepted
              ? expandingReview
                ? "Review marked correct"
                : "Counted as remembered"
              : result.passed
                ? "Correct recall"
                : result.aborted
                  ? "Paused and saved"
                  : result.assisted
                    ? "Assisted recall"
                    : "Review this attempt"}
      </h2>
      {(!passages || !data.automatic_ready) && (
        <p>
          {result.review_sequence_accepted
            ? "Your judgement advanced the build-backward review. Each recorded part keeps its original pitch verdict; no uninterrupted full-range pass is claimed."
            : result.manual_accepted
              ? expandingReview
                ? "You marked this review correct. The next review length is ready, or the full review is complete. Score peeks and original pitch results remain recorded; learning progress is unchanged."
                : data.automatic_ready
                  ? "Your memory judgement counted this take toward the streak. The original pitch differences remain below."
                  : "Your memory judgement counted this take toward the streak. The provisional digital reference supplied no automatic pitch verdict."
              : result.notice}
        </p>
      )}
      {currentReviewSequence &&
        !result.review_sequence_accepted &&
        !result.passed &&
        !result.aborted &&
        result.error_count > 0 &&
        (result.played_attacks ?? 0) > 0 &&
        result.capture_ok && (
          <Button
            className="primary"
            disabled={busy || !!data.active}
            onClick={() => void run(`/attempts/${data.history[0].id}/accept`)}
          >
            Mark review sequence correct
          </Button>
        )}
      {!passages &&
        data.review.active &&
        data.automatic_ready &&
        data.history[0].target.kind === "review" &&
        currentReview?.id === (original || data.history[0].target).id &&
        data.history[0].session_id &&
        result.capture_ok && (
          <Button
            disabled={busy || !!data.active}
            onClick={() =>
              void run("/restart-take", { attempt_id: data.history[0].id })
            }
          >
            Retake last measure
          </Button>
        )}
      {!result.passed &&
        !result.manual_accepted &&
        !result.aborted &&
        (!result.assisted || expandingReview) &&
        result.capture_ok &&
        (data.history[0].target.kind !== "review" ||
          (expandingReview &&
            data.review.active &&
            data.target?.id === data.history[0].target.id)) && (
          <Button
            className="primary"
            disabled={busy || !!data.active}
            onClick={() => void run(`/attempts/${data.history[0].id}/accept`)}
          >
            <Check size={18} />{" "}
            {expandingReview
              ? "Mark review take correct"
              : "Count take as remembered"}
          </Button>
        )}
      {passages && (
        <label className="learning-review-passage">
          Review passage
          <select
            value={evidence.id}
            onChange={(event) => {
              setPassageId(event.target.value);
              setRule(null);
            }}
          >
            {passages.map((take, index) => (
              <option key={take.id} value={take.id}>
                Passage {index + 1} of {passages.length} · Measures{" "}
                {range(take.target.start, take.target.end)}
              </option>
            ))}
          </select>
        </label>
      )}
      {evidence.session_id && data.automatic_ready && (
        <LearningStaves
          pieceId={pieceId}
          key={evidence.id}
          attemptId={evidence.id}
          active={false}
          revealExpected={!data.pending_at || scoreVisible}
          initialMeasure={passages ? evidence.target.start : null}
        />
      )}
      {passages && !evidence.session_id && (
        <p>MIDI for this passage was deleted.</p>
      )}
      {evidenceResult.errors.length > 0 && (
        <ul>
          {evidenceResult.errors.slice(0, 24).map((error, i) => (
            <li key={i}>
              <span>
                {error.kind === "missing"
                  ? `Missing ${error.name} · measure ${error.measure} · ${error.staff === 1 ? "upper" : "lower"} staff`
                  : `Extra ${error.name} · ${
                      error.measure !== undefined
                        ? `measure ${error.measure}`
                        : error.measure_boundary
                          ? `between measures ${error.measure_boundary.join(" and ")}`
                          : "measure uncertain"
                    }`}
              </span>
              {error.id && (
                <>
                  <Button
                    disabled={busy}
                    onClick={async () => {
                      if (data.pending_at && !(await run("/pause"))) return;
                      setRule(error);
                      setFixReference(true);
                      setReason(
                        "Incorrect transcription of the printed score.",
                      );
                      setReplacement(error.name);
                      setAction("replace");
                    }}
                  >
                    Fix reference note
                  </Button>
                  <Button
                    disabled={busy}
                    onClick={async () => {
                      if (data.pending_at && !(await run("/pause"))) return;
                      setRule(error);
                      setFixReference(false);
                      setReason("");
                      setReplacement(error.name);
                      setAction("omit");
                    }}
                  >
                    Overrule error
                  </Button>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {evidenceResult.error_count > 24 && (
        <p>
          {evidenceResult.error_count - 24} further differences. Work on a
          smaller chunk to review them individually.
        </p>
      )}
      {evidence.session_id && data.automatic_ready && (
        <a href={`/api/sessions/${evidence.session_id}/midi`}>
          Download this attempt’s MIDI
        </a>
      )}
    </div>
  );
}
