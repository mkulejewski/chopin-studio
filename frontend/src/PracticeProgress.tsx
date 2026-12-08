import { useEffect, useState } from "react";
import { api, clock, json } from "./api";
import { TouchButton as Button } from "./TouchButton";
import type { PerformanceTake } from "./types/practice";
import type { Objective, ProgressLinks, ProgressWork } from "./types/progress";
import { localDate, workTitle } from "./progress/shared";

const skills = [
  "tempo",
  "rhythm",
  "voicing",
  "dynamics",
  "articulation",
  "pedal",
  "memory",
  "other",
];
const states = [
  "active",
  "improving",
  "on_hold",
  "achieved",
  "needs_reassessment",
];
export type ObjectiveDraft = {
  range?: [number, number];
  title?: string;
  problemId?: string;
};

export function PracticeProgress({
  piece,
  pieces,
  objectives,
  draft,
  reload,
  links,
  onError,
}: {
  piece: ProgressWork;
  pieces: ProgressWork[];
  objectives: Objective[];
  draft?: ObjectiveDraft;
  reload: () => void;
  links: ProgressLinks;
  onError: (e: unknown) => void;
}) {
  const [editing, setEditing] = useState<Objective | "new" | null>(
    draft ? "new" : null,
  );
  const [takes, setTakes] = useState<PerformanceTake[]>([]);
  const [attributing, setAttributing] = useState<Objective | null>(null);
  const [busy, setBusy] = useState(false);
  const [take, setTake] = useState("");
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(0);
  useEffect(() => {
    if (!attributing) return;
    const controller = new AbortController();
    const ids = new Set([
      attributing.piece_id,
      ...(attributing.linked_pieces ?? []),
    ]);
    void api<PerformanceTake[]>("/performances", { signal: controller.signal })
      .then((rows) =>
        setTakes(rows.filter((row) => row.piece_id && ids.has(row.piece_id))),
      )
      .catch((e) => {
        if (!controller.signal.aborted) onError(e);
      });
    return () => controller.abort();
  }, [attributing]);
  async function save(fn: () => Promise<unknown>, done?: () => void) {
    setBusy(true);
    try {
      await fn();
      done?.();
      reload();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  }
  const values = editing && editing !== "new" ? editing : null;
  return (
    <section>
      <h3>Objectives · {workTitle(piece)}</h3>
      <Button className="primary" onClick={() => setEditing("new")}>
        Add technical objective
      </Button>
      {editing && (
        <form
          className="progress-form"
          key={values?.id ?? "new"}
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const data = Object.fromEntries(f);
            const body = {
              ...data,
              revision: values?.revision ?? 1,
              completed: data.state === "achieved",
              first_measure: data.first ? Number(data.first) : null,
              last_measure: data.last ? Number(data.last) : null,
              linked_pieces: f.getAll("linked_pieces"),
              problem_id: values?.details?.problem_id ?? draft?.problemId,
            };
            void save(
              () =>
                values
                  ? api(`/objectives/${values.id}`, json("PUT", body))
                  : api(`/pieces/${piece.id}/objectives`, json("POST", body)),
              () => setEditing(null),
            );
          }}
        >
          <div className="form-grid">
            <label>
              Title
              <input
                required
                maxLength={200}
                name="title"
                defaultValue={values?.title ?? draft?.title ?? ""}
              />
            </label>
            <label>
              Skill
              <select
                name="category"
                defaultValue={values?.category ?? "other"}
              >
                {skills.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </label>
            <label>
              State
              <select
                name="state"
                defaultValue={
                  values?.details?.state ??
                  (values?.completed ? "achieved" : "active")
                }
              >
                {states.map((item) => (
                  <option value={item} key={item}>
                    {item.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
            <label>
              First measure
              <input
                type="number"
                min={0}
                name="first"
                defaultValue={values?.first_measure ?? draft?.range?.[0]}
              />
            </label>
            <label>
              Last measure
              <input
                type="number"
                min={0}
                name="last"
                defaultValue={values?.last_measure ?? draft?.range?.[1]}
              />
            </label>
            <label>
              Description
              <input
                name="description"
                maxLength={4000}
                defaultValue={values?.details?.description}
              />
            </label>
            <label>
              Target measurement or musical goal
              <input
                name="target"
                maxLength={1000}
                defaultValue={values?.details?.target}
              />
            </label>
            <label>
              Baseline evidence
              <input
                name="baseline"
                maxLength={1000}
                defaultValue={values?.details?.baseline}
              />
            </label>
            <label>
              Your assessment
              <input
                name="assessment"
                maxLength={2000}
                defaultValue={values?.details?.assessment}
              />
            </label>
            <label>
              Dated observation
              <input name="observation" maxLength={2000} />
            </label>
            <label>
              Milestone
              <input name="milestone" maxLength={2000} />
            </label>
            <label>
              Related pieces
              <select
                multiple
                size={5}
                name="linked_pieces"
                defaultValue={values?.linked_pieces ?? []}
              >
                {pieces
                  .filter((p) => p.id !== (values?.piece_id ?? piece.id))
                  .map((p) => (
                    <option value={p.id} key={p.id}>
                      {workTitle(p)}
                    </option>
                  ))}
              </select>
            </label>
          </div>
          <div className="button-row">
            <Button type="submit" className="primary" disabled={busy}>
              Save objective
            </Button>
            <Button
              type="button"
              disabled={busy}
              onClick={() => setEditing(null)}
            >
              Cancel
            </Button>
          </div>
        </form>
      )}
      {objectives.map((o) => (
        <article className="info-box" key={o.id}>
          <strong>{o.title}</strong> · {o.category} ·{" "}
          {(
            o.details?.state ?? (o.completed ? "achieved" : "active")
          ).replaceAll("_", " ")}
          {o.details?.description && <p>{o.details.description}</p>}
          {o.details?.target && <p>Target · {o.details.target}</p>}
          <p>
            {clock(o.seconds)} explicitly attributed
            {(o.linked_pieces ?? []).map(
              (id) => ` · ${pieces.find((p) => p.id === id)?.title ?? id}`,
            )}
          </p>
          <div className="button-row">
            <Button onClick={() => setEditing(o)}>Edit objective</Button>
            <Button
              onClick={() => {
                setAttributing(o);
                setTake("");
              }}
            >
              Attribute recorded interval
            </Button>
            {o.first_measure !== null && o.last_measure !== null && (
              <Button
                onClick={() =>
                  links.practise({
                    piece_id: o.piece_id,
                    problem_id: o.details?.problem_id ?? "",
                    first_measure: o.first_measure!,
                    last_measure: o.last_measure!,
                    tempo: null,
                    label: o.title,
                  })
                }
              >
                Practise objective
              </Button>
            )}
          </div>
          {!!o.history?.length && (
            <details>
              <summary>Objective history</summary>
              {o.history.map((item, i) => (
                <p key={i}>
                  {localDate(item.changed)} · {item.state.replaceAll("_", " ")}{" "}
                  · {item.details.observation} {item.details.milestone}
                </p>
              ))}
            </details>
          )}
          {o.attributions.map((t) => (
            <p key={t.id}>
              Session {t.session_id.slice(0, 8)} · {clock(t.start)}–
              {clock(t.end)}{" "}
              <Button
                disabled={busy}
                onClick={() =>
                  void save(() =>
                    api(`/objectives/${o.id}/time/${t.id}`, {
                      method: "DELETE",
                    }),
                  )
                }
              >
                Remove attribution
              </Button>
            </p>
          ))}
        </article>
      ))}
      {!objectives.length && <p>No objectives for this piece.</p>}
      {attributing && (
        <form
          className="progress-form"
          onSubmit={(e) => {
            e.preventDefault();
            void save(
              () =>
                api(
                  `/objectives/${attributing.id}/time`,
                  json("POST", { segment_id: take, start, end }),
                ),
              () => setAttributing(null),
            );
          }}
        >
          <h4>Attribute recorded time · {attributing.title}</h4>
          <div className="form-grid">
            <label>
              Activity
              <select
                required
                value={take}
                onChange={(e) => {
                  setTake(e.target.value);
                  const row = takes.find((item) => item.id === e.target.value);
                  setStart(row?.start ?? 0);
                  setEnd(row?.end ?? 0);
                }}
              >
                <option value="">Choose recorded activity</option>
                {takes.map((row) => (
                  <option value={row.id} key={row.id}>
                    {row.started.slice(0, 10)} · {clock(row.start)}–
                    {clock(row.end)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Start seconds
              <input
                type="number"
                min={0}
                step="any"
                value={start}
                onChange={(e) => setStart(Number(e.target.value))}
              />
            </label>
            <label>
              End seconds
              <input
                type="number"
                min={0}
                step="any"
                value={end}
                onChange={(e) => setEnd(Number(e.target.value))}
              />
            </label>
          </div>
          <div className="button-row">
            <Button type="submit" disabled={busy || !take || end <= start}>
              Attribute interval
            </Button>
            <Button type="button" onClick={() => setAttributing(null)}>
              Cancel
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}
