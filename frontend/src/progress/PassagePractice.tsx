import { useEffect, useState } from "react";
import { api, json } from "../api";
import { TouchButton as Button } from "../TouchButton";
import type { PracticeTarget } from "../types/progress";
import { rangeLabel, tz } from "./shared";

export type RecallTarget = { pieceId: string; range?: [number, number] };

export function PassagePractice({
  target,
  lastSession,
  update,
  inspect,
}: {
  target: PracticeTarget;
  lastSession: string | null;
  update: (next: PracticeTarget | null) => void;
  inspect: (id: string, segmentId: string) => void;
}) {
  const [first, setFirst] = useState(target.first_measure);
  const [last, setLast] = useState(target.last_measure);
  const [tempo, setTempo] = useState(target.tempo);
  const [feedback, setFeedback] = useState<{
    ready: boolean;
    items: {
      problem_id: string;
      description: string;
      measure: number;
      success: boolean;
      error: boolean;
      assessed: boolean;
      segment_id: string;
      bpm: number | null;
      target_bpm: number | null;
    }[];
  }>();
  useEffect(() => {
    if (!lastSession) return;
    let timer: ReturnType<typeof setTimeout>;
    let remaining = 20;
    const controller = new AbortController();
    function check() {
      void api<NonNullable<typeof feedback>>(
        `/progress/feedback/${lastSession}?${tz}`,
        { signal: controller.signal },
      )
        .then((result) => {
          if (controller.signal.aborted) return;
          setFeedback(result);
          if (!result.ready && --remaining > 0) timer = setTimeout(check, 2500);
        })
        .catch(() => {
          if (!controller.signal.aborted)
            setFeedback({ ready: true, items: [] });
        });
    }
    check();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [lastSession]);
  return (
    <section className="info-box passage-practice">
      <strong>
        {target.label} · {rangeLabel(target.first_measure, target.last_measure)}
      </strong>
      <p>
        Play the passage as you choose. This selection links eligible saved
        evidence in the range to your practice context.
      </p>
      <form
        className="form-grid"
        onSubmit={(e) => {
          e.preventDefault();
          if (first <= last)
            update({
              ...target,
              first_measure: first,
              last_measure: last,
              tempo,
            });
        }}
      >
        <label>
          First measure
          <input
            type="number"
            min={0}
            required
            value={first}
            onChange={(e) => setFirst(Number(e.target.value))}
          />
        </label>
        <label>
          Last measure
          <input
            type="number"
            min={0}
            required
            value={last}
            onChange={(e) => setLast(Number(e.target.value))}
          />
        </label>
        <label>
          Optional tempo target
          <input
            type="number"
            min={1}
            max={500}
            placeholder="BPM"
            value={tempo ?? ""}
            onChange={(e) =>
              setTempo(e.target.value ? Number(e.target.value) : null)
            }
          />
        </label>
        <Button type="submit" disabled={first > last}>
          Set practice range
        </Button>
        <Button type="button" onClick={() => update(null)}>
          Clear passage context
        </Button>
      </form>
      {lastSession &&
        (!feedback?.ready ? (
          <p role="status">Waiting for saved attempt analysis…</p>
        ) : feedback.items.length ? (
          <ul>
            {feedback.items.map((row) => (
              <li key={`${row.problem_id}:${row.segment_id}`}>
                m. {row.measure} · {row.description} ·{" "}
                {row.success
                  ? "Successful assessed execution"
                  : row.error && row.assessed
                    ? "Difference observed"
                    : "Inconclusive"}
                {row.bpm != null && ` · ${row.bpm.toFixed(1)} BPM`}
                {row.target_bpm != null &&
                  ` · target ${row.target_bpm} BPM`}{" "}
                <Button onClick={() => inspect(lastSession, row.segment_id)}>
                  Open in Analysis
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p>
            No comparable problem evidence was located in the saved recording.
            Check its alignment in Analysis.
          </p>
        ))}
    </section>
  );
}

export function SelfRecall({
  target,
  revealed,
  reveal,
  close,
  fail,
}: {
  target: RecallTarget;
  revealed: boolean;
  reveal: (value: boolean) => void;
  close: () => void;
  fail: (e: unknown) => void;
}) {
  const [consulted, setConsulted] = useState(revealed);
  return (
    <section className="info-box passage-practice">
      <h3>
        Self-assessed recall ·{" "}
        {target.range ? rangeLabel(...target.range) : "Whole piece"}
      </h3>
      <p>
        Play from memory, then save your assessment. Reveal the score to check
        the passage when you are ready.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          void api(
            `/progress/pieces/${target.pieceId}/recall`,
            json("POST", {
              practice_range: target.range
                ? {
                    first_measure: target.range[0],
                    last_measure: target.range[1],
                  }
                : null,
              hand: f.get("hand"),
              scope: f.get("scope"),
              result: consulted ? "assisted" : f.get("result"),
              notes: f.get("notes"),
            }),
          )
            .then(close)
            .catch(fail);
        }}
      >
        <div className="form-grid">
          <label>
            Hand
            <select name="hand">
              <option>both</option>
              <option>left</option>
              <option>right</option>
            </select>
          </label>
          <label>
            Recall type
            <select
              name="scope"
              defaultValue={target.range ? "passage" : "whole piece"}
            >
              <option>passage</option>
              <option>connection</option>
              <option>random start</option>
              <option>whole piece</option>
            </select>
          </label>
          <label>
            Outcome
            <select name="result" required defaultValue="">
              <option value="" disabled>
                Choose your assessment
              </option>
              <option>recalled</option>
              <option>partial</option>
              <option>forgotten</option>
              <option>assisted</option>
            </select>
          </label>
          <label>
            Recall notes
            <input name="notes" maxLength={4000} />
          </label>
        </div>
        <div className="button-row">
          <Button type="submit">Save self-assessment</Button>
          <Button
            type="button"
            onClick={() => {
              if (!revealed) setConsulted(true);
              reveal(!revealed);
            }}
          >
            {revealed ? "Conceal score" : "Reveal score"}
          </Button>
          <Button type="button" onClick={close}>
            Leave recall
          </Button>
        </div>
      </form>
    </section>
  );
}
