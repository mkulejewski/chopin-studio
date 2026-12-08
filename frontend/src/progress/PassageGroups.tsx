import { useState } from "react";
import { api, json } from "../api";
import { TouchButton as Button } from "../TouchButton";
import type {
  PassageGroup,
  Problem,
  ProgressLinks,
  ProgressWork,
} from "../types/progress";
import { rangeLabel, tz, workTitle } from "./shared";

export function PassageGroups({
  groups,
  problems,
  pieces,
  links,
  reload,
  fail,
  open,
}: {
  groups: PassageGroup[];
  problems: Problem[];
  pieces: ProgressWork[];
  links: ProgressLinks;
  reload: () => void;
  fail: (e: unknown) => void;
  open: (p: Problem) => void;
}) {
  const [editing, edit] = useState<PassageGroup | "new" | null>(null);
  const [piece, setPiece] = useState("");
  const [members, setMembers] = useState<string[]>([]);
  const [first, setFirst] = useState(0);
  const [last, setLast] = useState(0);
  const [busy, setBusy] = useState(false);
  const selected = editing && editing !== "new" ? editing : null;
  const byId = new Map(problems.map((p) => [p.id, p]));
  const firstMember = byId.get(members[0]);
  const available = problems.filter(
    (p) =>
      p.piece_id === piece &&
      !p.historical &&
      (!firstMember ||
        (firstMember.reference_id === p.reference_id &&
          firstMember.reference_revision === p.reference_revision)),
  );

  function toggle(p: Problem) {
    if (members.includes(p.id)) {
      setMembers(members.filter((id) => id !== p.id));
    } else {
      setMembers([...members, p.id]);
      setFirst(
        members.length ? Math.min(first, p.practice_first) : p.practice_first,
      );
      setLast(
        members.length ? Math.max(last, p.practice_last) : p.practice_last,
      );
    }
  }

  return (
    <section>
      <div className="button-row">
        <Button
          aria-expanded={editing !== null}
          onClick={() => {
            edit(editing ? null : "new");
            setPiece("");
            setMembers([]);
          }}
        >
          {editing ? "Close passage editor" : "Group problems into a passage"}
        </Button>
      </div>
      {editing && (
        <form
          className="progress-form"
          key={selected?.id ?? "new"}
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            setBusy(true);
            const url = selected
              ? `/progress/passage-groups/${selected.id}`
              : "/progress/passage-groups";
            void api(
              url + "?" + tz,
              json(selected ? "PUT" : "POST", {
                title: f.get("title"),
                piece_id: piece,
                first_measure: first,
                last_measure: last,
                members,
                revision: selected?.revision ?? 1,
              }),
            )
              .then(() => {
                edit(null);
                reload();
              })
              .catch(fail)
              .finally(() => setBusy(false));
          }}
        >
          <div className="form-grid">
            <label>
              Piece
              <select
                required
                disabled={!!selected}
                value={piece}
                onChange={(e) => {
                  setPiece(e.target.value);
                  setMembers([]);
                }}
              >
                <option value="">Choose a piece</option>
                {pieces
                  .filter((p) =>
                    problems.some(
                      (item) => item.piece_id === p.id && !item.historical,
                    ),
                  )
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {workTitle(p)}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Passage title
              <input
                name="title"
                required
                maxLength={200}
                defaultValue={selected?.title}
              />
            </label>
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
          </div>
          <fieldset>
            <legend>Problems to work on together</legend>
            <div className="button-row">
              {available.map((p) => (
                <Button
                  key={p.id}
                  type="button"
                  aria-pressed={members.includes(p.id)}
                  onClick={() => toggle(p)}
                >
                  {rangeLabel(p.first_measure, p.last_measure)} ·{" "}
                  {p.description}
                </Button>
              ))}
            </div>
          </fieldset>
          <Button
            type="submit"
            className="primary"
            disabled={busy || !members.length || last < first}
          >
            Save passage
          </Button>
        </form>
      )}
      <div className="progress-cards">
        {groups.map((group) => {
          const work = pieces.find((p) => p.id === group.piece_id);
          const usable = group.members.some(
            (id) => byId.has(id) && !byId.get(id)?.historical,
          );
          return (
            <article className="progress-card" key={group.id}>
              <strong>{group.title}</strong>
              <span>
                {work && workTitle(work)} ·{" "}
                {rangeLabel(group.first_measure, group.last_measure)}
              </span>
              {group.members.map((id) => {
                const problem = byId.get(id);
                return problem ? (
                  <Button key={id} onClick={() => open(problem)}>
                    {problem.description} · m. {problem.measure}
                  </Button>
                ) : (
                  <small key={id}>
                    Earlier problem evidence is unavailable
                  </small>
                );
              })}
              <div className="button-row">
                <Button
                  className="primary"
                  disabled={!usable}
                  onClick={() =>
                    links.practise({
                      piece_id: group.piece_id,
                      problem_id: "",
                      first_measure: group.first_measure,
                      last_measure: group.last_measure,
                      tempo: null,
                      label: group.title,
                    })
                  }
                >
                  Practise grouped passage
                </Button>
                <Button
                  onClick={() => {
                    edit(group);
                    setPiece(group.piece_id);
                    setMembers(
                      group.members.filter(
                        (id) => byId.has(id) && !byId.get(id)?.historical,
                      ),
                    );
                    setFirst(group.first_measure);
                    setLast(group.last_measure);
                  }}
                >
                  Edit passage group
                </Button>
                <Button
                  onClick={() =>
                    void api(`/progress/passage-groups/${group.id}`, {
                      method: "DELETE",
                    })
                      .then(reload)
                      .catch(fail)
                  }
                >
                  Ungroup passage
                </Button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
