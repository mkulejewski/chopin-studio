import { useState } from "react";
import { api, json } from "../api";
import { pitchLabel } from "../comparisonScore";
import { ScoreComparison } from "../ScoreComparison";
import { SourcePage } from "../digitization/SourcePage";
import { TouchButton as Button } from "../TouchButton";
import type {
  Problem,
  ProblemDetail,
  ProgressLinks,
  ProgressWork,
} from "../types/progress";
import {
  duration,
  localDate,
  problemTarget,
  rangeLabel,
  stateLabel,
  tz,
  workTitle,
} from "./shared";

const states = {
  All: [],
  New: ["new"],
  Persistent: ["recurring", "confirmed", "under_practice"],
  Improving: ["improving"],
  Resolved: ["provisionally_resolved", "resolved_by_user"],
  Reappeared: ["reappeared"],
  "Needs score review": [
    "reference_issue",
    "edition_difference",
    "insufficient_evidence",
    "obsolete_reference",
  ],
};
const categories = [
  "All",
  "Pitch",
  "Fluency",
  "Rhythm",
  "Tempo",
  "Voicing",
  "Articulation",
  "Pedal",
  "Memory",
];

function describeEvidence(problem: Problem) {
  if (problem.opportunities == null)
    return `${problem.errors} reported differences · position uncertain`;
  return `${problem.errors}/${problem.opportunities} assessed attempts · ${Math.round((100 * problem.errors) / problem.opportunities)}%`;
}

export function ProblemPassages({
  problems,
  pieces,
  open,
}: {
  problems: Problem[];
  pieces: ProgressWork[];
  open: (problem: Problem) => void;
}) {
  const [state, setState] = useState<keyof typeof states>("All");
  const [category, setCategory] = useState("All");
  const [pieceFilter, setPieceFilter] = useState("");
  const [composer, setComposer] = useState("");
  const [learning, setLearning] = useState(false);
  const [quality, setQuality] = useState("");
  const [sort, setSort] = useState("Persistence");
  const [limit, setLimit] = useState(24);
  const catalogue = new Map(pieces.map((p) => [p.id, p]));
  const priority = (a: Problem, b: Problem) =>
    Number(b.state === "reappeared") - Number(a.state === "reappeared") ||
    b.error_days - a.error_days ||
    b.errors - a.errors;
  const filtered = problems
    .filter(
      (p) =>
        (state === "All" || states[state].includes(p.state)) &&
        (category === "All" || category === p.category) &&
        (!pieceFilter || p.piece_id === pieceFilter) &&
        (!composer || catalogue.get(p.piece_id)?.composer === composer) &&
        (!quality || p.reference_quality === quality) &&
        (!learning || catalogue.get(p.piece_id)?.intent === "Learning"),
    )
    .sort((a, b) => {
      if (sort === "Latest evidence")
        return (b.last_error ?? "").localeCompare(a.last_error ?? "");
      if (sort === "Frequency")
        return (
          (b.opportunities ? b.errors / b.opportunities : -1) -
            (a.opportunities ? a.errors / a.opportunities : -1) ||
          priority(a, b)
        );
      if (sort === "Musical extent")
        return (
          b.practice_last -
          b.practice_first -
          (a.practice_last - a.practice_first)
        );
      return priority(a, b);
    });
  return (
    <section>
      <h2>Problem passages</h2>
      <div className="button-row" aria-label="Problem state">
        {Object.keys(states).map((s) => (
          <Button
            aria-pressed={s === state}
            key={s}
            onClick={() => setState(s as keyof typeof states)}
          >
            {s}
          </Button>
        ))}
      </div>
      <div className="button-row" aria-label="Problem category">
        {categories.map((s) => (
          <Button
            aria-pressed={s === category}
            key={s}
            onClick={() => setCategory(s)}
          >
            {s}
          </Button>
        ))}
      </div>
      <div className="form-grid">
        <label>
          Composer
          <select
            value={composer}
            onChange={(e) => setComposer(e.target.value)}
          >
            <option value="">All composers</option>
            {[...new Set(pieces.map((p) => p.composer))].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Piece
          <select
            value={pieceFilter}
            onChange={(e) => setPieceFilter(e.target.value)}
          >
            <option value="">All pieces</option>
            {pieces.map((p) => (
              <option key={p.id} value={p.id}>
                {workTitle(p)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Reference
          <select value={quality} onChange={(e) => setQuality(e.target.value)}>
            <option value="">All references</option>
            <option value="verified">Reviewed</option>
            <option value="provisional">Unreviewed</option>
          </select>
        </label>
        <label>
          Sort
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            {[
              "Persistence",
              "Latest evidence",
              "Frequency",
              "Musical extent",
            ].map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            checked={learning}
            onChange={(e) => setLearning(e.target.checked)}
          />{" "}
          Current Learning pieces
        </label>
      </div>
      {sort === "Persistence" && (
        <p className="muted">
          Reappearing problems, then affected days, then observed differences.
        </p>
      )}
      <div className="progress-cards">
        {filtered.slice(0, limit).map((p) => (
          <Button className="progress-card" key={p.id} onClick={() => open(p)}>
            <strong>
              {catalogue.has(p.piece_id)
                ? workTitle(catalogue.get(p.piece_id)!)
                : p.piece_id}
            </strong>
            <span>
              {rangeLabel(p.first_measure, p.last_measure)} · {p.category}
            </span>
            <span>
              {p.description}
              {p.pitch != null ? ` · ${pitchLabel(p.pitch)}` : ""}
            </span>
            <span>
              {describeEvidence(p)} · {p.error_days} days
            </span>
            <span>
              {stateLabel(p.state)} · {localDate(p.last_error)}
            </span>
            <small>
              {p.beat === null || p.state === "reference_issue"
                ? "Inspect the reference"
                : "Inspect attempts and practise the passage"}
            </small>
          </Button>
        ))}
      </div>
      {!filtered.length && (
        <p className="info-box">
          No problems match these filters. Problem candidates appear when a
          saved comparison locates a difference, or when uncertain differences
          recur.
        </p>
      )}
      {filtered.length > limit && (
        <Button onClick={() => setLimit(limit + 24)}>Show more problems</Button>
      )}
    </section>
  );
}

export function ProblemEvidencePanel({
  problem,
  piece,
  links,
  reload,
  fail,
  objective,
  scanPage,
  related = [],
  openRelated,
  versions = [],
}: {
  problem: ProblemDetail;
  piece: ProgressWork;
  links: ProgressLinks;
  reload: () => void;
  fail: (error: unknown) => void;
  objective: () => void;
  scanPage?: { volume: string; page: number };
  related?: Problem[];
  openRelated?: (problem: Problem) => void;
  versions?: Problem[];
}) {
  const [first, setFirst] = useState(problem.practice_first);
  const [last, setLast] = useState(problem.practice_last);
  const [notes, setNotes] = useState(problem.decision?.notes ?? "");
  const [shown, show] = useState<string | null>(null);
  const [comparison, setComparison] = useState(false);
  const [showScan, setShowScan] = useState(false);
  const [busy, setBusy] = useState(false);
  const [limit, setLimit] = useState(12);
  async function save(state: string) {
    setBusy(true);
    try {
      await api(
        `/progress/problems/${problem.piece_id}/${problem.id}?${tz}`,
        json("PUT", {
          state,
          practice_range: { first_measure: first, last_measure: last },
          notes,
        }),
      );
      reload();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }
  const representative = problem.evidence
    .filter((item) => item.excerpt?.length)
    .reverse();
  const attempt =
    representative.find((item) => item.analysis_id === shown) ??
    representative.find((item) => item.error) ??
    representative[0];
  const comparisonAttempt =
    representative.find(
      (item) =>
        item.success &&
        item.analysis_id !== attempt?.analysis_id &&
        item.excerpt?.length,
    ) ??
    representative.find(
      (item) =>
        item.analysis_id !== attempt?.analysis_id && item.excerpt?.length,
    );
  return (
    <section>
      <h2>
        {workTitle(piece)} ·{" "}
        {rangeLabel(problem.first_measure, problem.last_measure)}
      </h2>
      <p>
        <strong>{problem.description}</strong>
        {problem.pitch !== null && ` · ${pitchLabel(problem.pitch)}`}
        {problem.observed_pitch !== null &&
          ` → ${pitchLabel(problem.observed_pitch)}`}{" "}
        · {stateLabel(problem.state)}
      </p>
      <p>
        {describeEvidence(problem)} · {problem.error_days} affected practice
        days · latest {localDate(problem.last_error)}
      </p>
      <p>
        {problem.edition ?? "Edition unavailable"} ·{" "}
        {problem.reference_quality === "verified"
          ? "Reviewed reference"
          : "Unreviewed reference"}
        {problem.beat != null
          ? ` · score beat ${problem.beat}`
          : " · measure-level candidate"}
        {problem.voices?.[1] != null ? ` · staff ${problem.voices[1]}` : ""}
        {problem.voices?.[2] ? ` · voice ${problem.voices[2]}` : ""}
      </p>
      <div className="button-row">
        <Button
          className="primary"
          disabled={problem.historical || last < first}
          onClick={() =>
            links.practise({
              ...problemTarget(problem),
              first_measure: first,
              last_measure: last,
            })
          }
        >
          Practise passage
        </Button>
        <Button
          onClick={() => links.recall(piece.id, [first, last])}
          disabled={last < first}
        >
          Review from memory
        </Button>
        {links.canLearn(piece.id) && (
          <Button onClick={() => links.learning(piece.id)}>
            Open Learning
          </Button>
        )}
        <Button
          onClick={() =>
            links.reference(piece.id, problem.reference_id, problem.measure)
          }
        >
          Inspect reference note
        </Button>
        {scanPage && (
          <Button
            aria-pressed={showScan}
            onClick={() => setShowScan(!showScan)}
          >
            Original score page
          </Button>
        )}
        <Button onClick={objective}>Create objective</Button>
      </div>
      {scanPage && showScan && (
        <SourcePage
          url={`/api/volumes/${scanPage.volume}/pdf`}
          first={scanPage.page}
          last={scanPage.page}
          page={scanPage.page}
          zoom={0.85}
        />
      )}
      <div className="progress-cards">
        {Object.entries(problem.conditions).map(([name, count]) => (
          <div className="progress-card" key={name}>
            <strong>{name}</strong>
            <span>
              {count.errors}/{count.opportunities ?? "?"} assessed attempts
            </span>
            <span>{stateLabel(count.state)}</span>
          </div>
        ))}
      </div>
      <p>
        {problem.recent.errors}/{problem.recent.opportunities} recent ·{" "}
        {problem.earlier.errors}/{problem.earlier.opportunities} earlier ·{" "}
        {problem.successes_after_error} successes since the last difference.
        Most recent success {localDate(problem.last_success)}.
      </p>
      <p>
        {duration(problem.focused_seconds)} estimated focused time in the
        selected passage context. Resolution requires{" "}
        {problem.resolution_rules.successes} successful comparable attempts over{" "}
        {problem.resolution_rules.days} days.
      </p>
      {!!Object.keys(problem.tempo_conditions).length && (
        <details>
          <summary>Evidence by local tempo</summary>
          {Object.entries(problem.tempo_conditions).map(([name, count]) => (
            <p key={name}>
              {name} · {count.errors}/{count.opportunities ?? "?"} assessed ·{" "}
              {stateLabel(count.state)}
            </p>
          ))}
        </details>
      )}
      {!!related.length && (
        <section>
          <h3>Other differences at this attack</h3>
          <div className="button-row">
            {related.map((item) => (
              <Button key={item.id} onClick={() => openRelated?.(item)}>
                {item.description}
                {item.pitch != null && ` · ${pitchLabel(item.pitch)}`}
              </Button>
            ))}
          </div>
        </section>
      )}
      {!!versions.length && (
        <section>
          <h3>Matching occurrence in another reference revision</h3>
          <div className="button-row">
            {versions.map((item) => (
              <Button key={item.id} onClick={() => openRelated?.(item)}>
                {item.edition} · {item.reference_revision?.slice(0, 8)} ·{" "}
                {stateLabel(item.state)}
              </Button>
            ))}
          </div>
        </section>
      )}
      <h3>Saved attempts</h3>
      <div className="button-row">
        {representative.map((item) => (
          <Button
            key={item.analysis_id}
            aria-pressed={attempt?.analysis_id === item.analysis_id}
            onClick={() => show(item.analysis_id)}
          >
            {localDate(item.date)} ·{" "}
            {item.error ? "Difference" : item.success ? "Success" : "Uncertain"}
          </Button>
        ))}
      </div>
      {attempt && (
        <>
          <p>
            Expected{" "}
            {attempt.expected.map((pitch) => pitchLabel(pitch)).join(", ") ||
              "—"}{" "}
            · Played{" "}
            {attempt.observed.map((pitch) => pitchLabel(pitch)).join(", ") ||
              "—"}{" "}
            · Local tempo {attempt.bpm?.toFixed(1) ?? "unavailable"} BPM ·
            Alignment confidence{" "}
            {attempt.alignment_confidence?.toFixed(2) ?? "unavailable"}
          </p>
          <div className="button-row">
            <Button
              onClick={() =>
                links.analysis(
                  attempt.session_id,
                  attempt.segment_id,
                  attempt.analysis_id,
                )
              }
            >
              Open in Analysis
            </Button>
            {comparisonAttempt && (
              <Button
                aria-pressed={comparison}
                onClick={() => setComparison(!comparison)}
              >
                Compare attempts
              </Button>
            )}
          </div>
          {!!attempt.excerpt?.length && (
            <ScoreComparison
              groups={attempt.excerpt}
              allGroups={attempt.excerpt}
              mode="strict"
              title={workTitle(piece)}
            />
          )}
          {comparison && comparisonAttempt?.excerpt && (
            <ScoreComparison
              groups={comparisonAttempt.excerpt}
              allGroups={comparisonAttempt.excerpt}
              mode="strict"
              title={`${workTitle(piece)} · ${localDate(comparisonAttempt.date)}`}
            />
          )}
        </>
      )}
      <div className="passage-table-scroll">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Context</th>
              <th>Outcome</th>
              <th>Local BPM</th>
              <th>Evidence</th>
            </tr>
          </thead>
          <tbody>
            {problem.evidence
              .slice()
              .reverse()
              .slice(0, limit)
              .map((item) => (
                <tr key={item.analysis_id}>
                  <td>{localDate(item.date)}</td>
                  <td>
                    {item.condition}
                    {item.targeted && " · targeted"}
                  </td>
                  <td>
                    {item.error
                      ? item.assessed
                        ? "Difference"
                        : "Uncertain position"
                      : item.success
                        ? "Successful"
                        : "Different discrepancy"}
                  </td>
                  <td>
                    {item.bpm?.toFixed(1) ?? "—"}
                    {item.target_bpm != null && ` / ${item.target_bpm} target`}
                  </td>
                  <td>
                    <Button
                      onClick={() =>
                        links.analysis(
                          item.session_id,
                          item.segment_id,
                          item.analysis_id,
                        )
                      }
                    >
                      Analysis
                    </Button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {problem.evidence.length > limit && (
        <Button onClick={() => setLimit(limit + 12)}>
          Show earlier attempts
        </Button>
      )}
      <h3>Practice range and assessment</h3>
      <div className="form-grid">
        <label>
          First practice measure
          <input
            type="number"
            min={0}
            value={first}
            onChange={(e) => setFirst(Number(e.target.value))}
          />
        </label>
        <label>
          Last practice measure
          <input
            type="number"
            min={0}
            value={last}
            onChange={(e) => setLast(Number(e.target.value))}
          />
        </label>
        <label>
          Decision notes
          <input value={notes} onChange={(e) => setNotes(e.target.value)} />
        </label>
      </div>
      <div className="button-row">
        {[
          [problem.decision?.state ?? "automatic", "Save range and notes"],
          ["confirmed", "Confirm playing problem"],
          ["under_practice", "Mark under practice"],
          ["intentional", "Mark intentional"],
          ["reference_issue", "Flag reference issue"],
          ["edition_difference", "Mark edition difference"],
          ["insufficient_evidence", "Mark unresolved ambiguity"],
          ["resolved_by_user", "Mark resolved"],
          ["dismissed", "Dismiss"],
          ["automatic", "Use automatic assessment"],
        ].map(([state, label]) => (
          <Button
            key={label}
            disabled={busy || first < 0 || last < first}
            onClick={() => void save(state)}
          >
            {label}
          </Button>
        ))}
      </div>
      {!!problem.decision_history.length && (
        <details>
          <summary>Decision history</summary>
          {problem.decision_history.map((item, index) => (
            <p key={index}>
              {localDate(item.changed)} · {stateLabel(item.state)} {item.notes}
            </p>
          ))}
        </details>
      )}
    </section>
  );
}
