import { useEffect, useState } from "react";
import { api, json } from "./api";
import { PassageGroups } from "./progress/PassageGroups";
import { PracticeProgress, type ObjectiveDraft } from "./PracticeProgress";
import { TouchButton as Button } from "./TouchButton";
import type {
  Calendar,
  Development,
  PassageGroup,
  Problem,
  ProblemDetail,
  ProgressLinks,
  ProgressWork,
  Suggestion,
} from "./types/progress";
import { PieceDevelopment, RecallHistory } from "./progress/PieceDevelopment";
import {
  ProblemEvidencePanel,
  ProblemPassages,
} from "./progress/ProblemPassages";
import {
  calendarQuery,
  DateRangeControls,
  ProgressOverview,
  type CalendarSelection,
} from "./progress/ProgressOverview";
import {
  dateInput,
  duration,
  localDate,
  problemTarget,
  tz,
  workTitle,
} from "./progress/shared";

const sections = [
  "Overview",
  "Repertoire",
  "Problem passages",
  "Learning & recall",
  "Technical skills",
  "Objectives",
] as const;
type Section = (typeof sections)[number];

export type ProgressLocation = { pieceId?: string; problemId?: string };

export function ProgressHistory({
  onError,
  links,
  location,
  navigate,
}: {
  onError: (e: unknown) => void;
  links: ProgressLinks;
  location: ProgressLocation;
  navigate: (next: ProgressLocation) => void;
}) {
  const [section, setSection] = useState<Section>(
    location.problemId
      ? "Problem passages"
      : location.pieceId
        ? "Repertoire"
        : "Overview",
  );
  const [pieces, setPieces] = useState<ProgressWork[]>([]);
  const [problems, setProblems] = useState<Problem[] | null>(null);
  const [problem, setProblem] = useState<ProblemDetail | null>(null);
  const [groups, setGroups] = useState<PassageGroup[]>([]);
  const [savedDevelopment, setDevelopment] = useState<{
    pieceId: string;
    data: Development;
  } | null>(null);
  const [calendar, setCalendar] = useState<Calendar | null>(null);
  const [selection, select] = useState<CalendarSelection>({
    range: "30 days",
    start: "",
    end: "",
  });
  const [draft, setDraft] = useState<ObjectiveDraft | undefined>();
  const [draftVersion, setDraftVersion] = useState(0);
  const [revision, setRevision] = useState(0);
  const [reloadSuggestions, setReloadSuggestions] = useState(0);
  const [showSuggestions, setShowSuggestions] = useState(
    section === "Overview",
  );
  const [search, setSearch] = useState("");
  const [limit, setLimit] = useState(24);
  const reload = () => setRevision((value) => value + 1);
  const piece = pieces.find((p) => p.id === location.pieceId);
  const development =
    savedDevelopment?.pieceId === location.pieceId
      ? savedDevelopment?.data
      : null;
  const range = calendarQuery(selection);

  useEffect(() => {
    const controller = new AbortController();
    const get = <T,>(url: string, receive: (result: T) => void) =>
      void api<T>(url, { signal: controller.signal })
        .then((result) => {
          if (!controller.signal.aborted) receive(result);
        })
        .catch((e) => {
          if (!controller.signal.aborted) onError(e);
        });
    get("/progress/repertoire", setPieces);
    get(`/progress/problems?${tz}`, setProblems);
    get("/progress/passage-groups", setGroups);
    return () => controller.abort();
  }, [revision]);

  useEffect(() => {
    if (section !== "Overview" || !range) return;
    const controller = new AbortController();
    void api<Calendar>(`/progress/calendar?${range}`, {
      signal: controller.signal,
    })
      .then(setCalendar)
      .catch((e) => {
        if (!controller.signal.aborted) onError(e);
      });
    return () => controller.abort();
  }, [section, range, revision]);

  useEffect(() => {
    if (
      !location.pieceId ||
      ![
        "Repertoire",
        "Objectives",
        "Learning & recall",
        "Technical skills",
      ].includes(section)
    )
      return;
    const controller = new AbortController();
    const pieceId = location.pieceId;
    void api<Development>(`/progress/pieces/${pieceId}?${tz}`, {
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) setDevelopment({ pieceId, data });
      })
      .catch((e) => {
        if (!controller.signal.aborted) onError(e);
      });
    return () => controller.abort();
  }, [location.pieceId, section, revision]);

  useEffect(() => {
    setProblem(null);
    if (
      !location.problemId ||
      !location.pieceId ||
      section !== "Problem passages"
    )
      return;
    const controller = new AbortController();
    const request = { signal: controller.signal };
    void api<ProblemDetail>(
      `/progress/problems/${location.pieceId}/${location.problemId}?${tz}`,
      request,
    )
      .then(setProblem)
      .catch((e) => {
        if (!controller.signal.aborted) onError(e);
      });
    return () => controller.abort();
  }, [location.pieceId, location.problemId, section, revision]);

  function changeSection(next: Section) {
    setDraft(undefined);
    setSection(next);
    navigate({ pieceId: location.pieceId });
    setShowSuggestions(next === "Overview");
  }
  function openProblem(p: Problem) {
    setSection("Problem passages");
    setShowSuggestions(false);
    navigate({ pieceId: p.piece_id, problemId: p.id });
  }
  function openPiece(id: string) {
    setSection("Repertoire");
    setShowSuggestions(false);
    navigate({ pieceId: id });
  }
  function openObjective(value?: ObjectiveDraft, id = piece?.id) {
    if (!id) return;
    setDraft(value);
    setDraftVersion((v) => v + 1);
    setSection("Objectives");
    navigate({ pieceId: id });
  }
  const normalize = (value: string) =>
    value
      .toLocaleLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, " ")
      .trim();
  const searchWords = normalize(search).split(" ");
  const filtered = pieces.filter((p) => {
    const label = normalize(`${p.composer} ${workTitle(p)}`);
    return searchWords.every((word) => label.includes(word));
  });
  const piecePicker = (
    <label>
      Piece
      <select
        aria-label="Progress piece"
        value={piece?.id ?? ""}
        onChange={(e) => {
          setDraft(undefined);
          navigate(e.target.value ? { pieceId: e.target.value } : {});
        }}
      >
        <option value="">Choose a piece</option>
        {pieces.map((p) => (
          <option value={p.id} key={p.id}>
            {workTitle(p)}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <section className="content progress-workspace">
      <div className="page-heading">
        <div>
          <h1>Progress</h1>
        </div>
      </div>
      <nav
        className="button-row progress-navigation"
        aria-label="Progress destinations"
      >
        {sections.map((name) => (
          <Button
            key={name}
            aria-current={section === name ? "page" : undefined}
            onClick={() => changeSection(name)}
          >
            {name}
          </Button>
        ))}
        <Button
          aria-expanded={showSuggestions}
          onClick={() => setShowSuggestions(!showSuggestions)}
        >
          Practice Suggestions
        </Button>
      </nav>
      {showSuggestions && (
        <Suggestions
          refresh={revision + reloadSuggestions}
          pieces={pieces}
          directly={(item) => {
            const selected = problems?.find((p) => p.id === item.problem_id);
            if (!selected) return;
            if (item.action === "Practise passage")
              links.practise(problemTarget(selected));
            else
              links.reference(
                selected.piece_id,
                selected.reference_id,
                selected.measure,
              );
          }}
          onError={onError}
          reload={() => setReloadSuggestions((v) => v + 1)}
          act={(item) => {
            if (item.problem_id) {
              const selected = problems?.find((p) => p.id === item.problem_id);
              if (!selected) return;
              openProblem(selected);
            } else if (
              item.action === "Open Learning" &&
              links.canLearn(item.piece_id)
            )
              links.learning(item.piece_id);
            else if (item.action === "Open objectives")
              openObjective(undefined, item.piece_id);
            else openPiece(item.piece_id);
          }}
        />
      )}
      {section === "Overview" && (
        <ProgressOverview
          calendar={range ? calendar : null}
          selection={selection}
          select={select}
          pieces={pieces}
          problems={problems}
          reload={reload}
          fail={onError}
          openPiece={openPiece}
          openProblems={() => changeSection("Problem passages")}
        />
      )}
      {section === "Repertoire" &&
        (piece ? (
          <>
            <Button onClick={() => navigate({})}>Back to repertoire</Button>
            <DateRangeControls selection={selection} select={select} />
            {development ? (
              <PieceDevelopment
                key={piece.id}
                piece={piece}
                data={development}
                links={links}
                selection={{
                  ...selection,
                  start: range?.match(/start=([\d-]+)/)?.[1] ?? "",
                  end: range?.match(/end=([\d-]+)/)?.[1] ?? "",
                }}
                problems={
                  problems?.filter((p) => p.piece_id === piece.id) ?? []
                }
                openProblem={openProblem}
                objective={(range) =>
                  openObjective(range ? { range } : undefined)
                }
              />
            ) : (
              <p role="status">Loading piece history…</p>
            )}
          </>
        ) : (
          <>
            <h2>Repertoire development</h2>
            <label>
              Find a piece
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setLimit(24);
                }}
              />
            </label>
            <div className="progress-cards">
              {filtered.slice(0, limit).map((p) => (
                <Button
                  className="progress-card"
                  key={p.id}
                  onClick={() => openPiece(p.id)}
                >
                  <strong>{workTitle(p)}</strong>
                  <span>
                    {p.composer} · {p.intent}
                  </span>
                  <span>
                    {p.mastery == null
                      ? "Unassessed"
                      : `Personal mastery ${p.mastery}/3`}
                    {p.forgotten ? " · largely forgotten" : ""}
                  </span>
                  <small>
                    {duration(p.recorded_seconds)} recorded ·{" "}
                    {p.last_practised
                      ? localDate(p.last_practised)
                      : "No recorded practice"}
                  </small>
                </Button>
              ))}
            </div>
            {filtered.length > limit && (
              <Button onClick={() => setLimit(limit + 24)}>
                Show more pieces
              </Button>
            )}
          </>
        ))}
      {section === "Problem passages" && (
        <>
          {location.problemId && (
            <Button onClick={() => navigate({})}>
              Back to problem passages
            </Button>
          )}
          {location.problemId ? (
            problem && piece ? (
              <ProblemEvidencePanel
                key={problem.id}
                problem={problem}
                piece={piece}
                links={links}
                scanPage={problem.scan_page}
                related={
                  problems?.filter((p) => problem.related_ids.includes(p.id)) ??
                  []
                }
                openRelated={openProblem}
                versions={
                  problems?.filter((p) =>
                    problem.related_versions.includes(p.id),
                  ) ?? []
                }
                fail={onError}
                reload={reload}
                objective={() =>
                  openObjective({
                    range: [problem.first_measure, problem.last_measure],
                    title: problem.description,
                    problemId: problem.id,
                  })
                }
              />
            ) : (
              <p role="status">Loading saved problem evidence…</p>
            )
          ) : problems ? (
            <>
              <ProblemPassages
                problems={problems}
                pieces={pieces}
                open={openProblem}
              />
              <PassageGroups
                groups={groups}
                problems={problems}
                pieces={pieces}
                links={links}
                reload={reload}
                fail={onError}
                open={openProblem}
              />
            </>
          ) : (
            <p role="status">Checking saved analyses…</p>
          )}
          <p>
            <a
              className="button secondary"
              href={`/api/progress/export?kind=problems&format=csv&${tz}`}
            >
              Export problem report
            </a>
          </p>
        </>
      )}
      {section === "Learning & recall" && (
        <>
          <h2>Learning &amp; recall</h2>
          {piecePicker}
          {piece && (
            <div className="button-row">
              {links.canLearn(piece.id) && (
                <Button onClick={() => links.learning(piece.id)}>
                  Open Learning
                </Button>
              )}
              <Button onClick={() => links.recall(piece.id)}>
                Start self-assessed recall
              </Button>
            </div>
          )}
          {development && <RecallHistory data={development} />}
        </>
      )}
      {section === "Technical skills" && (
        <>
          <h2>Technical skills</h2>
          {piecePicker}
          <div className="progress-cards">
            {[
              "tempo",
              "rhythm",
              "voicing",
              "dynamics",
              "articulation",
              "pedal",
              "memory",
              "other",
            ].map((item) => {
              const relevant =
                problems?.filter(
                  (p) =>
                    p.category.toLowerCase() === item &&
                    (!piece || p.piece_id === piece.id),
                ) ?? [];
              const objectives =
                development?.objectives.filter((o) => o.category === item) ??
                [];
              return (
                <article className="progress-card" key={item}>
                  <strong>{item}</strong>
                  <span>{relevant.length} saved problem candidates</span>
                  {relevant.slice(0, 3).map((p) => (
                    <Button key={p.id} onClick={() => openProblem(p)}>
                      {p.description} · m. {p.measure}
                    </Button>
                  ))}
                  {!!objectives.length && (
                    <Button onClick={() => openObjective()}>
                      {objectives.filter((o) => !o.completed).length} open
                      objectives
                    </Button>
                  )}
                </article>
              );
            })}
          </div>
        </>
      )}
      {section === "Objectives" && (
        <>
          <h2>Objectives</h2>
          {piecePicker}
          {piece && development && (
            <PracticeProgress
              key={`${piece.id}:${draftVersion}`}
              piece={piece}
              pieces={pieces}
              objectives={development.objectives}
              draft={draft}
              links={links}
              reload={reload}
              onError={onError}
            />
          )}
        </>
      )}
    </section>
  );
}

function Suggestions({
  pieces,
  onError,
  reload,
  act,
  refresh,
  directly,
}: {
  refresh: number;
  directly: (entry: Suggestion) => void;
  pieces: ProgressWork[];
  onError: (e: unknown) => void;
  reload: () => void;
  act: (entry: Suggestion) => void;
}) {
  const [data, setData] = useState<{
    items: Suggestion[];
    preferences: Record<string, { state: string }>;
  } | null>(null);
  const [category, select] = useState("All");
  const [limit, setLimit] = useState(4);
  const [manage, setManage] = useState(false);
  useEffect(() => {
    const ctl = new AbortController();
    void api<NonNullable<typeof data>>(`/progress/suggestions?${tz}`, {
      signal: ctl.signal,
    })
      .then(setData)
      .catch((e) => {
        if (!ctl.signal.aborted) onError(e);
      });
    return () => ctl.abort();
  }, [refresh]);
  const categories = [
    "Problems",
    "Recall",
    "Learning",
    "Technique",
    "Repertoire",
  ];
  const items =
    data?.items.filter(
      (item) => category === "All" || category === item.category,
    ) ?? [];
  function save(id: string, state: string) {
    const next = new Date();
    next.setDate(next.getDate() + 7);
    void api(
      `/progress/suggestions/${encodeURIComponent(id)}`,
      json("PUT", {
        state,
        until: state === "postponed" ? dateInput(next) : null,
      }),
    )
      .then(reload)
      .catch(onError);
  }
  return (
    <section className="progress-suggestions">
      <h2>Practice Suggestions</h2>
      <div className="button-row">
        {["All", ...categories].map((item) => (
          <Button
            key={item}
            aria-pressed={category === item}
            onClick={() => select(item)}
          >
            {item}
          </Button>
        ))}
        <Button aria-expanded={manage} onClick={() => setManage(!manage)}>
          Suggestion categories
        </Button>
      </div>
      {manage && (
        <div className="button-row">
          {categories.map((item) => (
            <label key={item}>
              <input
                type="checkbox"
                checked={
                  data?.preferences[`category:${item}`]?.state !== "dismissed"
                }
                onChange={(e) =>
                  save(
                    `category:${item}`,
                    e.target.checked ? "available" : "dismissed",
                  )
                }
              />{" "}
              {item}
            </label>
          ))}
        </div>
      )}
      <div className="progress-cards">
        {items.slice(0, limit).map((item) => {
          const piece = pieces.find((p) => p.id === item.piece_id);
          return (
            <article className="progress-card" key={item.id}>
              <strong>{piece ? workTitle(piece) : item.piece_id}</strong>
              <p>{item.reason}</p>
              <div className="button-row">
                <Button onClick={() => act(item)}>
                  {item.problem_id ? "Inspect evidence" : item.action}
                </Button>
                {item.problem_id && (
                  <Button onClick={() => directly(item)}>{item.action}</Button>
                )}
                <Button
                  aria-pressed={item.pinned}
                  onClick={() =>
                    save(item.id, item.pinned ? "available" : "pinned")
                  }
                >
                  {item.pinned ? "Unpin" : "Pin"}
                </Button>
                <Button onClick={() => save(item.id, "postponed")}>
                  Postpone 7 days
                </Button>
                <Button onClick={() => save(item.id, "dismissed")}>
                  Dismiss
                </Button>
              </div>
            </article>
          );
        })}
      </div>
      {items.length > limit && (
        <Button onClick={() => setLimit(limit + 4)}>More suggestions</Button>
      )}
      {data && !items.length && (
        <p>No suggestions from the current evidence and preferences.</p>
      )}
      {!data && <p role="status">Loading suggestions…</p>}
    </section>
  );
}
