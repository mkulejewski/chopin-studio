import { useState } from "react";
import { TouchButton as Button } from "../TouchButton";
import type {
  AttemptHistory,
  Development,
  Problem,
  ProgressLinks,
  ProgressWork,
} from "../types/progress";
import { TimeTiles, type CalendarSelection } from "./ProgressOverview";
import { duration, localDate, rangeLabel, tz, workTitle } from "./shared";

const metrics = {
  precision_score: "Pitch F1 (%)",
  pitch_precision: "Pitch precision (%)",
  pitch_recall: "Pitch recall (%)",
  coverage: "Reference coverage (%)",
  bpm: "Tempo (BPM)",
  interruptions: "Local timing flags",
  velocity: "Median MIDI attack velocity",
  duration_ratio: "Key-hold to written duration ratio",
  release_velocity: "Median MIDI release velocity",
  pedal: "Median CC64 position",
  voicing: "Median melody velocity margin",
};
const axes = [
  "Calendar time",
  "Focused practice hours",
  "Comparable attempts",
  "Independent days",
];
const mapModes = [
  "Pitch differences",
  "Problems",
  "Located practice time",
  "Attempts",
  "Recent improvement",
  "Fluency",
  "Tempo",
  "Memorization",
  "Days since recall",
  "Objectives",
];

function AttemptChart({
  attempts,
  links,
}: {
  attempts: AttemptHistory[];
  links: ProgressLinks;
}) {
  const [metric, setMetric] = useState<keyof typeof metrics>("precision_score");
  const [axis, setAxis] = useState("Calendar time");
  const [chosen, setChosen] = useState<string>();
  const dayIndex = new Map(
    [...new Set(attempts.map(({ day }) => day))].map((day, i) => [day, i + 1]),
  );
  const rows = attempts.flatMap((row, i) => {
    const value = row.metrics[metric];
    const x =
      axis === "Calendar time"
        ? Date.parse(row.date)
        : axis === "Focused practice hours"
          ? row.focused_hours
          : axis === "Comparable attempts"
            ? i + 1
            : (dayIndex.get(row.day) ?? null);
    return value == null || x === null
      ? []
      : [{ row, x, value: metric === "coverage" ? 100 * value : value }];
  });
  const selected =
    rows.find(({ row }) => row.analysis_id === chosen) ?? rows.at(-1);
  function scale(value: number, min: number, max: number) {
    return min === max ? 0.5 : (value - min) / (max - min);
  }
  const xs = rows.map(({ x }) => x);
  const ys = rows.map(({ value }) => value);
  const percentage = [
    "precision_score",
    "pitch_precision",
    "pitch_recall",
    "coverage",
  ].includes(metric);
  const yMin = percentage ? 0 : Math.min(...ys);
  const yMax = percentage ? 100 : Math.max(...ys);
  return (
    <section>
      <h3>Comparable measurements</h3>
      <div className="form-grid">
        <label>
          Metric
          <select
            value={metric}
            onChange={(e) => setMetric(e.target.value as keyof typeof metrics)}
          >
            {Object.entries(metrics).map(([key, label]) => (
              <option value={key} key={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Horizontal axis
          <select value={axis} onChange={(e) => setAxis(e.target.value)}>
            {axes.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
      </div>
      {selected ? (
        <>
          <div
            className="progress-chart"
            role="group"
            aria-label={`${metrics[metric]} as a function of ${axis}`}
          >
            <small className="chart-high">{yMax.toFixed(1)}</small>
            <small className="chart-low">{yMin.toFixed(1)}</small>
            <div className="progress-plot">
              {rows.map(({ row, x, value }) => (
                <Button
                  key={row.analysis_id}
                  className="progress-dot"
                  style={{
                    left: `${scale(x, Math.min(...xs), Math.max(...xs)) * 100}%`,
                    bottom: `${scale(value, yMin, yMax) * 100}%`,
                  }}
                  aria-pressed={selected.row.analysis_id === row.analysis_id}
                  aria-label={`${row.day}, ${value.toFixed(2)}`}
                  title={`${row.day} · ${value.toFixed(2)}`}
                  onClick={() => setChosen(row.analysis_id)}
                />
              ))}
            </div>
          </div>
          <p>
            {rows.length} attempts ·{" "}
            {new Set(rows.map(({ row }) => row.day)).size} practice days ·{" "}
            {selected.row.day} · {selected.value.toFixed(2)} {metrics[metric]}
          </p>
          <Button
            onClick={() =>
              links.analysis(
                selected.row.session_id,
                selected.row.segment_id,
                selected.row.analysis_id,
              )
            }
          >
            Open selected attempt in Analysis
          </Button>
        </>
      ) : (
        <p className="info-box">
          No comparable measurements are available for this selection.
        </p>
      )}
      <p className="muted">
        MIDI velocity describes key attack. Release and pedal readings depend on
        the instrument. Local timing flags can reflect deliberate phrasing or
        pauses.
      </p>
    </section>
  );
}

export function RecallHistory({ data }: { data: Development }) {
  return (
    <section>
      <h3>Recall history</h3>
      {data.learning && (
        <div className="info-box">
          <strong>Current Learning · {data.learning.hand}</strong>
          <p>
            {data.learning.stage
              ? `${data.learning.stage.kind} · ${rangeLabel(data.learning.stage.start, data.learning.stage.end)}`
              : "Routine complete"}
          </p>
          {data.learning.hands.map((hand) => (
            <p key={hand.hand}>
              {hand.hand} · {hand.completed}/{hand.stages} routine stages
              {!!hand.manual_chunks.length &&
                ` · manually learnt ${hand.manual_chunks.map((c) => rangeLabel(c.start, c.end)).join(", ")}`}
            </p>
          ))}
        </div>
      )}
      {data.retention.map((r) => (
        <div
          className="info-box"
          key={`${r.revision}-${r.note_rules}-${r.scope}-${r.hand}-${r.first_measure}-${r.last_measure}`}
        >
          <strong>
            {rangeLabel(r.first_measure, r.last_measure)} · {r.hand} · {r.scope}
          </strong>
          <p>
            {r.passes}/{r.tests} assessed unassisted passes · {r.assisted}{" "}
            assisted · {r.manual_recollections} self-assessed
            {!r.current && " · historical lesson or rules"}
          </p>
          <small>
            {r.due
              ? `Next review ${r.due} · ${r.interval_days}-day interval${r.review_due ? " · due" : ""}`
              : "No delayed review due date"}
          </small>
        </div>
      ))}
      {data.self_recall.map((item) => (
        <p key={item.id}>
          {localDate(item.tested)} · {item.scope}
          {item.first_measure !== null && item.last_measure !== null
            ? ` · ${rangeLabel(item.first_measure, item.last_measure)}`
            : ""}{" "}
          · {item.hand} · self-assessed {item.result}
          {item.notes && ` · ${item.notes}`}
        </p>
      ))}
      {!data.retention.length && !data.self_recall.length && (
        <p className="info-box">No recall evidence is saved for this piece.</p>
      )}
    </section>
  );
}

export function PieceDevelopment({
  piece,
  data,
  problems,
  links,
  selection,
  openProblem,
  objective,
}: {
  piece: ProgressWork;
  data: Development;
  problems: Problem[];
  links: ProgressLinks;
  selection: CalendarSelection;
  openProblem: (problem: Problem) => void;
  objective: (range?: [number, number]) => void;
}) {
  const [reference, setReference] = useState(data.references[0]?.id ?? "");
  const [condition, setCondition] = useState("Complete");
  const [attemptRange, setAttemptRange] = useState("");
  const [showProvisional, setShowProvisional] = useState(false);
  const [mapMode, setMapMode] = useState("Problems");
  const [start, setStart] = useState<number>();
  const [end, setEnd] = useState<number>();
  const ref = data.references.find((r) => r.id === reference);
  const first = start === undefined ? undefined : Math.min(start, end ?? start);
  const last = start === undefined ? undefined : Math.max(start, end ?? start);
  const measures = data.measure_evidence.filter(
    (m) => m.reference_id === ref?.id && m.reference_revision === ref?.revision,
  );
  const startDate = selection.start;
  const endDate = selection.end;
  const dateOK = (day: string) =>
    (!startDate || day >= startDate) && (!endDate || day <= endDate);
  const attempts = data.attempts.filter(
    (a) =>
      a.reference_id === ref?.id &&
      a.reference_revision === ref?.revision &&
      (showProvisional || a.trusted) &&
      a.condition === condition &&
      dateOK(a.day),
  );
  const spans = [...new Set(attempts.map((a) => `${a.first}–${a.last}`))];
  const comparableSpan = spans.includes(attemptRange)
    ? attemptRange
    : (spans.at(-1) ?? "");
  const comparable = attempts.filter(
    (a) => `${a.first}–${a.last}` === comparableSpan,
  );
  const atMeasure = (n: number) => measures.find((m) => m.measure === n);
  const problemsAt = (n: number) =>
    problems.filter(
      (p) =>
        p.reference_id === ref?.id &&
        p.reference_revision === ref?.revision &&
        p.first_measure <= n &&
        p.last_measure >= n,
    );
  const objectivesAt = (n: number) =>
    data.objectives.filter(
      (o) =>
        o.piece_id === piece.id &&
        o.first_measure !== null &&
        o.last_measure !== null &&
        o.first_measure <= n &&
        o.last_measure >= n &&
        !o.completed,
    );
  const recallAt = (n: number) =>
    data.retention.filter(
      (r) => r.current && r.first_measure <= n && r.last_measure >= n,
    );
  function mapValue(n: number) {
    const evidence = atMeasure(n);
    const history =
      evidence?.history.filter((h) => dateOK(h.date.slice(0, 10))) ?? [];
    const recent = history.at(-1);
    const recall = recallAt(n);
    switch (mapMode) {
      case "Problems":
        return `${problemsAt(n).length} candidates`;
      case "Pitch differences":
        return recent ? `−${recent.missing}/+${recent.extra}` : "Unanalysed";
      case "Located practice time":
        return evidence ? duration(evidence.seconds) : "Unanalysed";
      case "Attempts":
        return evidence ? `${evidence.attempts} analysed` : "Unanalysed";
      case "Recent improvement":
        return history.length > 1 && recent
          ? `${recent.missing + recent.extra - history[0].missing - history[0].extra} differences`
          : "Insufficient";
      case "Fluency":
        return `${problemsAt(n).filter((p) => p.category === "Fluency").length} flags`;
      case "Tempo":
        return evidence?.latest.bpm != null
          ? `${Math.round(evidence.latest.bpm)} BPM`
          : "Unavailable";
      case "Memorization":
        return recall.length
          ? `${recall.reduce((a, r) => a + r.passes, 0)} passes`
          : "Untested";
      case "Days since recall":
        return recall.length
          ? String(
              Math.min(...recall.map((r) => r.days_since_pass ?? Infinity)),
            ).replace("Infinity", "Unknown")
          : "Untested";
      case "Objectives":
        return `${objectivesAt(n).length} active`;
      default:
        return "Unavailable";
    }
  }
  return (
    <section>
      <h2>{workTitle(piece)}</h2>
      <p>
        {piece.composer} · {piece.intent}
        {piece.mastery != null && ` · personal mastery ${piece.mastery}/3`}
        {piece.forgotten && " · largely forgotten"}
        {piece.liking > 0 && " · special liking"}
      </p>
      {piece.notes && <p>{piece.notes}</p>}
      <div className="button-row">
        {links.canLearn(piece.id) && (
          <Button onClick={() => links.learning(piece.id)}>
            Open Learning
          </Button>
        )}
        <Button onClick={() => links.recall(piece.id)}>
          Recall whole piece
        </Button>
        <Button onClick={() => objective()}>Open objectives</Button>
        <a
          className="button secondary"
          href={`/api/progress/export?kind=piece&piece_id=${encodeURIComponent(piece.id)}&${tz}`}
        >
          Export piece history
        </a>
      </div>
      {data.machine.latest_performance?.assessment && (
        <p>
          Latest saved pitch assessment ·{" "}
          {data.machine.latest_performance.assessment.precision_score}% ·{" "}
          {localDate(data.machine.latest_performance.performed)}
        </p>
      )}
      {data.machine.automatic_level && (
        <p>
          Eligible whole-piece technical level ·{" "}
          {data.machine.automatic_level.assessment.piece_level} ·{" "}
          {localDate(data.machine.automatic_level.performed)}
        </p>
      )}
      {data.machine.revision_suggestion && (
        <p className="muted">{data.machine.revision_suggestion}</p>
      )}
      <TimeTiles time={data.time} />
      <p>
        First recorded practice {localDate(data.time.first_practised)} · latest{" "}
        {localDate(data.time.last_practised)} · {data.time.attempts} activities
        · {data.time.complete} complete
      </p>
      <div className="form-grid">
        <label>
          Score identity
          <select
            value={reference}
            onChange={(e) => {
              setReference(e.target.value);
              setStart(undefined);
              setEnd(undefined);
            }}
          >
            {!data.references.length && (
              <option value="">Digital reference unavailable</option>
            )}
            {data.references.map((r) => (
              <option key={r.id} value={r.id}>
                {r.edition} ·{" "}
                {r.quality === "verified" ? "Reviewed" : "Unreviewed"} ·{" "}
                {r.revision.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Compare
          <select
            value={condition}
            onChange={(e) => setCondition(e.target.value)}
          >
            {["Complete", "Partial", "Passage"].map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          Aligned range
          <select
            value={comparableSpan}
            onChange={(e) => setAttemptRange(e.target.value)}
          >
            {spans.map((span) => (
              <option key={span}>{span}</option>
            ))}
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            checked={showProvisional}
            onChange={(e) => setShowProvisional(e.target.checked)}
          />{" "}
          Include provisional evidence
        </label>
      </div>
      <AttemptChart links={links} attempts={comparable} />
      <h3>Measure map</h3>
      <label>
        Map displays
        <select value={mapMode} onChange={(e) => setMapMode(e.target.value)}>
          {mapModes.map((mode) => (
            <option key={mode}>{mode}</option>
          ))}
        </select>
      </label>
      {ref ? (
        <div className="progress-measure-map">
          {ref.measures.map((n) => (
            <Button
              key={n}
              className="progress-measure"
              aria-pressed={
                first !== undefined &&
                last !== undefined &&
                n >= first &&
                n <= last
              }
              aria-label={`Measure ${n}, ${mapValue(n)}`}
              onClick={() => {
                setStart(n);
                setEnd(n);
              }}
            >
              <strong>{n}</strong>
              <small>{mapValue(n)}</small>
              <small>
                {atMeasure(n)?.history.at(-1)?.trusted
                  ? "Reviewed evidence"
                  : atMeasure(n)
                    ? "Provisional"
                    : "No analysis"}
              </small>
            </Button>
          ))}
        </div>
      ) : (
        <p className="info-box">
          Measure navigation requires a digital reference with measure
          identities.
        </p>
      )}
      {first !== undefined && last !== undefined && (
        <>
          <h4>{rangeLabel(first, last)}</h4>
          <label>
            Extend range through measure
            <select
              value={end}
              onChange={(e) => setEnd(Number(e.target.value))}
            >
              {ref?.measures.map((n) => (
                <option value={n} key={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <div className="button-row">
            <Button
              className="primary"
              onClick={() =>
                links.practise({
                  piece_id: piece.id,
                  problem_id: "",
                  first_measure: first,
                  last_measure: last,
                  tempo: null,
                  label: "Selected measure range",
                })
              }
            >
              Practise selected range
            </Button>
            <Button onClick={() => links.recall(piece.id, [first, last])}>
              Review from memory
            </Button>
            <Button
              onClick={() => links.reference(piece.id, ref?.id ?? null, first)}
            >
              Inspect reference
            </Button>
            <Button onClick={() => objective([first, last])}>
              Create objective for range
            </Button>
          </div>
          {[
            ...new Map(
              ref?.measures
                .filter((n) => first <= n && n <= last)
                .flatMap((n) => problemsAt(n))
                .map((p) => [p.id, p]),
            ).values(),
          ].map((p) => (
            <Button key={p.id} onClick={() => openProblem(p)}>
              {rangeLabel(p.first_measure, p.last_measure)} · {p.description}
            </Button>
          ))}
          {data.attempts
            .filter(
              (a) =>
                a.reference_revision === ref?.revision &&
                a.first != null &&
                a.last != null &&
                a.first <= first &&
                a.last >= last,
            )
            .slice(-4)
            .reverse()
            .map((a) => (
              <Button
                key={a.analysis_id}
                onClick={() =>
                  links.analysis(a.session_id, a.segment_id, a.analysis_id)
                }
              >
                Analysis · {a.day}
              </Button>
            ))}
          <p>
            {
              ref?.measures.filter(
                (n) => n >= first && n <= last && !!atMeasure(n),
              ).length
            }{" "}
            measures with located evidence
          </p>
        </>
      )}
      <RecallHistory data={data} />
      {!!data.manual.length && (
        <section>
          <h3>Manually logged practice</h3>
          <ul>
            {data.manual.map((row) => (
              <li key={row.id}>
                {localDate(row.started)} · {row.kind} · {duration(row.seconds)}
                {row.notes && ` · ${row.notes}`}
              </li>
            ))}
          </ul>
        </section>
      )}
      <h3>Personal assessment history</h3>
      {data.personal.length ? (
        <ul>
          {data.personal.map((item, index) => (
            <li key={index}>
              {localDate(item.changed)} ·{" "}
              {Object.keys(item.after)
                .filter((key) => item.before[key] !== item.after[key])
                .map(
                  (key) =>
                    `${key.replaceAll("_", " ")} ${String(item.after[key] ?? "cleared")}`,
                )
                .join(" · ")}
            </li>
          ))}
        </ul>
      ) : (
        <p>Personal edits will appear here as you save them.</p>
      )}
    </section>
  );
}
