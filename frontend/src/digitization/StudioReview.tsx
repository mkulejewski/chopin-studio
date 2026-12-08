import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, json } from "../api";
import { Engraving } from "./Engraving";
import { NoteEditor } from "./NoteEditor";
import { SourcePage } from "./SourcePage";
import { FilterChips } from "../FilterChips";
import { referenceEdition } from "../referenceLabels";
import { partOrdinal, reviewPages } from "./reviewPages";

type Issue = {
  id: number;
  measure: number;
  part: number;
  severity: string;
  reason: string;
  audiveris: unknown;
  homr: unknown;
  staff?: string;
  voice?: string;
  onset?: string;
};
type Review = {
  approval?: { reviewer: string; approved: string; active: number } | null;
  rules?: {
    kind: string;
    note_id: string;
    event_id: string | null;
    relation: string;
    reason: string;
  }[];
  version: number;
  head: string;
  xml: string;
  audiveris_page_ends?: number[];
  sha256: string;
  issues: Issue[];
  dimensions: string[];
  coverage: Record<string, Record<string, { page: number }>>;
  decisions: Record<string, { reason: string }>;
  history: { id: string; reason: string; parent: string | null }[];
  redo: string[];
};
type LessonPlan = {
  revision: string;
  sections: { title: string; start: number; end: number }[];
  chunks: unknown[];
  section_order: number[];
  grace_measures: number[];
  ornaments: {
    id: string;
    measure: number;
    staff: number;
    beat: string;
    mark: string;
    principal: number;
    pitches: number[];
  }[];
  migration?: {
    token: string;
    changed_measures: Record<string, number[]>;
    rules: Record<string, string>;
    targets: Record<string, [number, number, string, number]>;
  };
};
function notesAtIssue(measure: Element, issue: Issue) {
  const [whole, denominator = "1"] = (issue.onset ?? "").split("/");
  if (!whole || !issue.audiveris) return "";
  const onset = Number(whole) / Number(denominator);
  const pitch =
    issue.reason === "pitch"
      ? issue.audiveris
      : typeof issue.audiveris === "object" && "pitch" in issue.audiveris
        ? issue.audiveris.pitch
        : null;
  let divisions = 1;
  for (const preceding of measure.parentElement!.children) {
    if (preceding === measure) break;
    for (const d of preceding.querySelectorAll("attributes > divisions")) {
      divisions = Number(d.textContent);
    }
  }
  let position = 0;
  let previous = 0;
  const ids = [];
  for (const el of measure.children) {
    if (el.tagName === "attributes") {
      const d = el.querySelector("divisions");
      if (d) divisions = Number(d.textContent);
    }
    const duration =
      Number(el.querySelector(":scope > duration")?.textContent ?? 0) /
      divisions;
    if (el.tagName === "backup") position -= duration;
    if (el.tagName === "forward") position += duration;
    if (el.tagName !== "note") continue;
    const chord = !!el.querySelector(":scope > chord");
    const beat = chord ? previous : position;
    if (!chord) {
      previous = beat;
      if (!el.querySelector(":scope > grace")) position += duration;
    }
    const step = el.querySelector("pitch > step")?.textContent ?? "";
    const midi =
      12 * (Number(el.querySelector("pitch > octave")?.textContent) + 1) +
      "C D EF G A B".indexOf(step) +
      Number(el.querySelector("pitch > alter")?.textContent ?? 0);
    if (
      step &&
      Math.abs(beat - onset) < 1e-6 &&
      (!issue.staff ||
        issue.staff === (el.querySelector("staff")?.textContent ?? "1")) &&
      (!issue.voice ||
        issue.voice === (el.querySelector("voice")?.textContent ?? "1")) &&
      (pitch == null || Number(pitch) === midi)
    )
      ids.push(el.id);
  }
  return ids.join(" ");
}
export function StudioReview({
  job,
  initialMeasure,
  openRule,
  fail,
}: {
  initialMeasure?: number;
  job: {
    id: string;
    first: number;
    last: number;
    edition?: string;
    copy_edition?: string;
    learning_study?: boolean;
  };
  openRule: (noteId: string, correction: boolean) => void;
  fail: (e: unknown) => void;
}) {
  const base = "/digital-studio/" + job.id;
  const isCopy = job.copy_edition !== undefined;
  const isLearning = job.learning_study === true;
  const sourcePageCount =
    isCopy && !isLearning && job.first !== job.last
      ? null
      : job.last - job.first + 1;
  const [r, setR] = useState<Review | null>(null),
    [bar, setBar] = useState(1),
    [page, setPage] = useState(job.first);
  const [digitalPage, setDigitalPage] = useState(0);
  const [linkPages, setLinkPages] = useState(!isCopy || isLearning);
  const [note, setNote] = useState(""),
    [zoom, setZoom] = useState(0.9),
    [sourceZoom, setSourceZoom] = useState(1),
    [split, setSplit] = useState(50),
    [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState("Unresolved"),
    [sort, setSort] = useState("Score position"),
    [idx, setIdx] = useState(0),
    [reason, setReason] = useState(""),
    [reviewer, setReviewer] = useState("");
  const [preview, setPreview] = useState("");
  const [message, setMessage] = useState("");
  const [plan, setPlan] = useState(""),
    [lesson, setLesson] = useState<LessonPlan | null>(null),
    [ruleDecisions, setRuleDecisions] = useState<Record<string, string>>({});
  const [specialReviewed, setSpecialReviewed] = useState(false);
  const [ornamentPitches, setOrnamentPitches] = useState<
    Record<string, string>
  >({});
  useEffect(() => {
    let live = true;
    api<Review>(base + "/review")
      .then((x) => {
        if (live) setR(x);
      })
      .catch(fail);
    return () => {
      live = false;
    };
  }, [base]);
  const measures = useMemo(
    () =>
      r
        ? [
            ...new DOMParser()
              .parseFromString(r.xml, "text/xml")
              .querySelectorAll("part > measure"),
          ]
        : [],
    [r?.xml],
  );
  const select = useCallback((id: string) => setNote(id), []);
  const layout = useMemo(
    () => reviewPages(measures, sourcePageCount, r?.audiveris_page_ends ?? []),
    [measures, sourcePageCount, r?.audiveris_page_ends],
  );
  const visiblePage = Math.min(digitalPage, layout.ends.length - 1);
  const pagesLinked = layout.followsSource && linkPages;
  const firstOnPage = (layout.ends[visiblePage - 1] ?? 0) + 1;
  const lastOnPage = layout.ends[visiblePage];
  const noteMeasures = useMemo(() => {
    const result = new Map<string, number>();
    for (const [i, measure] of measures.entries()) {
      for (const event of measure.querySelectorAll(":scope > note[id]")) {
        result.set(event.id, i + 1);
      }
    }
    return result;
  }, [measures]);
  function focusMeasure(n: number, id = "") {
    setBar(n);
    setNote(id);
    setPreview("");
  }
  function go(n: number, id = "") {
    const target = measures[n - 1];
    if (!target) return;
    focusMeasure(n, id);
    const index = layout.ends.findIndex((end) => end >= partOrdinal(target));
    if (index >= 0) setDigitalPage(index);
    if (linkPages) {
      const reviewedPage = Object.values(r?.coverage[n] ?? {})[0]?.page;
      if (reviewedPage !== undefined) setPage(reviewedPage);
      else if (pagesLinked && index >= 0) setPage(job.first + index);
    }
  }
  const initialMeasureOpened = useRef(false);
  useEffect(() => {
    if (
      initialMeasureOpened.current ||
      initialMeasure === undefined ||
      !measures.length
    )
      return;
    initialMeasureOpened.current = true;
    const matches = measures.flatMap((measure, index) =>
      measure.getAttribute("number") === String(initialMeasure)
        ? [index + 1]
        : [],
    );
    if (matches.length === 1) go(matches[0]);
  }, [measures, initialMeasure]);
  function showDigitalPage(index: number) {
    setDigitalPage(index);
    const start = (layout.ends[index - 1] ?? 0) + 1;
    const end = layout.ends[index];
    const current = partOrdinal(measures[bar - 1]);
    if (start <= end && (current < start || current > end)) focusMeasure(start);
  }
  function showSourcePage(value: number) {
    const next = Math.min(job.last, Math.max(job.first, value));
    setPage(next);
    if (pagesLinked) showDigitalPage(next - job.first);
  }
  function chooseEngravedNote(id: string) {
    const n = noteMeasures.get(id);
    if (n === bar) select(id);
    else if (n !== undefined) go(n, id);
  }
  async function act(kind: string, fields: Record<string, unknown> = {}) {
    if (!r || busy) return;
    setBusy(true);
    setMessage("");
    try {
      await api<Review>(
        base + "/review",
        json("POST", {
          version: r.version,
          kind,
          measure: bar,
          page,
          ...fields,
        }),
      );
      setPreview("");
      const state = await api<Review>(base + "/review");
      const count = new DOMParser()
        .parseFromString(state.xml, "text/xml")
        .querySelectorAll("part > measure").length;
      setBar((current) => Math.min(current, count));
      setR(state);
      if (kind === "approve") setMessage("Approved for Practice");
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }
  if (!r || !measures[bar - 1]) return <p>Opening digital score…</p>;
  const visible = r.issues.filter(
    (i) =>
      filter === "All issues" ||
      (filter === "Unresolved"
        ? !r.decisions[i.id]
        : filter === "Reviewed"
          ? !!r.decisions[i.id]
          : filter === "Pitch"
            ? [
                "pitch",
                "spelling",
                "accidental",
                "missing event",
                "extra event",
              ].includes(i.reason)
            : filter === "Rhythm"
              ? ["duration", "tuplet", "dots", "chord"].includes(i.reason)
              : filter === "Ornaments"
                ? i.reason === "ornaments"
                : i.severity === filter.toLowerCase()),
  );
  if (sort === "Severity")
    visible.sort(
      (a, b) =>
        ["critical", "uncertain", "important", "presentation"].indexOf(
          a.severity,
        ) -
        ["critical", "uncertain", "important", "presentation"].indexOf(
          b.severity,
        ),
    );
  const issue = visible[Math.min(idx, visible.length - 1)];
  function issueAt(i: number) {
    const item = visible[i];
    if (!item) return;
    setIdx(i);
    const groups = [...new Set(measures.map((m) => m.parentElement))];
    const target =
      groups[item.part - 1]?.querySelectorAll(":scope > measure")[
        item.measure - 1
      ];
    if (target) go(measures.indexOf(target) + 1);
    setReason("");
  }
  const current = measures[bar - 1];
  const ordinal = partOrdinal(current);
  const currentPart =
    [
      ...current.parentElement!.parentElement!.querySelectorAll(
        ":scope > part",
      ),
    ].indexOf(current.parentElement!) + 1;
  const discrepancyNotes =
    issue?.part === currentPart && issue.measure === ordinal
      ? notesAtIssue(current, issue)
      : "";
  let displayXml = r.xml;
  if (preview) {
    const doc = new DOMParser().parseFromString(r.xml, "text/xml");
    const changed = new DOMParser().parseFromString(
      preview,
      "text/xml",
    ).documentElement;
    if (changed.tagName === "measure") {
      doc
        .querySelectorAll("part > measure")
        [bar - 1].replaceWith(doc.importNode(changed, true));
      displayXml = new XMLSerializer().serializeToString(doc);
    }
  }
  return (
    <div className="studio-review">
      <h2>
        {isCopy ? "Review digital copy" : "Review & certify digital score"}
      </h2>
      {job.copy_edition !== undefined && job.edition !== undefined && (
        <p>
          Digital copy · {referenceEdition(job.copy_edition)} | Library scan ·{" "}
          {job.edition} · pages {job.first}–{job.last}
        </p>
      )}
      {isLearning && (
        <p>
          Unmeasured Learning study for pitches and attack order. Changes are
          saved here as review revisions. Use the scan for rhythm and sustain.
        </p>
      )}
      <div className="button-row">
        <label>
          Source zoom
          <input
            type="range"
            min={0.75}
            max={3}
            step={0.25}
            value={sourceZoom}
            onChange={(e) => setSourceZoom(Number(e.target.value))}
          />
        </label>
        <label>
          Measure
          <select value={bar} onChange={(e) => go(Number(e.target.value))}>
            {measures.map((m, i) => (
              <option key={i} value={i + 1}>
                {m.parentElement?.id} · {m.getAttribute("number")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Source page
          <input
            type="number"
            value={page}
            min={job.first}
            max={job.last}
            onChange={(e) => showSourcePage(Number(e.target.value))}
          />
        </label>
        {!pagesLinked && layout.ends.length > 1 && (
          <label>
            Digital page
            <select
              value={visiblePage}
              onChange={(e) => showDigitalPage(Number(e.target.value))}
            >
              {layout.ends.map((_, index) => (
                <option key={index} value={index}>
                  {index + 1}
                </option>
              ))}
            </select>
          </label>
        )}
        {layout.followsSource && job.first !== job.last && (
          <label>
            <input
              type="checkbox"
              checked={linkPages}
              onChange={(e) => {
                setLinkPages(e.target.checked);
                if (e.target.checked) setPage(job.first + visiblePage);
              }}
            />
            Link source and digital pages
          </label>
        )}
        <label>
          Panel split
          <input
            type="range"
            min={25}
            max={75}
            value={split}
            onChange={(e) => setSplit(Number(e.target.value))}
          />
        </label>
        <label>
          Engraving zoom
          <input
            type="range"
            min={0.5}
            max={2}
            step={0.1}
            value={zoom}
            onChange={(e) => setZoom(Number(e.target.value))}
          />
        </label>
      </div>
      {!layout.followsSource && (
        <p>
          Page boundaries are uncertain. Compare the digital score with the
          source PDF using the measure selector and the independent panels.
        </p>
      )}
      {pagesLinked && page !== job.first + visiblePage && (
        <p>
          The engraving shows the candidate for source page{" "}
          {job.first + visiblePage}. The scan shows the page recorded for this
          measure.
        </p>
      )}
      <div
        className="studio-panels"
        style={{
          gridTemplateColumns: `minmax(0,${split}fr) minmax(0,${100 - split}fr)`,
        }}
      >
        <SourcePage
          url={`/api${base}/pdf`}
          page={page}
          first={job.first}
          last={job.last}
          zoom={sourceZoom}
        />
        <Engraving
          xml={displayXml}
          first={firstOnPage}
          last={lastOnPage}
          zoom={zoom}
          selected={note}
          discrepancyNotes={discrepancyNotes}
          onSelect={chooseEngravedNote}
        />
      </div>
      <NoteEditor
        key={bar + ":" + r.head}
        fragment={new XMLSerializer().serializeToString(current)}
        selected={note}
        choose={select}
        preview={setPreview}
        disabled={busy}
        save={(fragment) =>
          void act("edit", {
            fragment,
            reason:
              "Corrected printed measure " + current.getAttribute("number"),
          })
        }
      />
      <div className="button-row">
        <button
          disabled={busy || !r.history.find((h) => h.id === r.head)?.parent}
          onClick={() => void act("undo")}
        >
          Undo correction
        </button>
        <button
          disabled={busy || !r.redo.length}
          onClick={() => void act("redo")}
        >
          Redo correction
        </button>
        <a href={`/api${base}/revision/${r.head}`} download>
          Export corrected MusicXML
        </a>
      </div>
      {r.rules?.length ? (
        <details>
          <summary>Related Learning rules</summary>
          {r.rules
            .filter((v) => !note || v.event_id === note || !v.event_id)
            .map((v) => (
              <p key={v.kind + v.note_id}>
                {v.kind} · {v.note_id} · {v.relation} · {v.reason}{" "}
                <button
                  onClick={() =>
                    openRule(
                      v.note_id,
                      v.kind === "Learning reference correction",
                    )
                  }
                >
                  Open Learning rule
                </button>
              </p>
            ))}
        </details>
      ) : null}
      {!isCopy && (
        <>
          <h3>Discrepancies</h3>
          <FilterChips
            label="Inspection filters"
            values={[
              "All issues",
              "Critical",
              "Pitch",
              "Rhythm",
              "Ornaments",
              "Unresolved",
              "Reviewed",
            ]}
            active={[filter]}
            select={(v) => {
              setFilter(v);
              setIdx(0);
            }}
          />
          <label>
            Sort issues
            <select value={sort} onChange={(e) => setSort(e.target.value)}>
              <option>Score position</option>
              <option>Severity</option>
            </select>
          </label>
          {issue ? (
            <section>
              <p>
                {Math.min(idx + 1, visible.length)} of {visible.length} ·{" "}
                {issue.severity} · {issue.reason} · measure position{" "}
                {issue.measure} {issue.staff && "· staff " + issue.staff}
              </p>
              <div className="button-row">
                <button disabled={idx <= 0} onClick={() => issueAt(idx - 1)}>
                  Previous discrepancy
                </button>
                <button
                  onClick={() => issueAt(Math.min(idx, visible.length - 1))}
                >
                  Show measure
                </button>
                <button
                  disabled={idx + 1 >= visible.length}
                  onClick={() => issueAt(idx + 1)}
                >
                  Next discrepancy
                </button>
              </div>
              <dl>
                <dt>Audiveris</dt>
                <dd>{JSON.stringify(issue.audiveris)}</dd>
                <dt>homr</dt>
                <dd>{JSON.stringify(issue.homr)}</dd>
              </dl>
              <label>
                Reading in the printed score
                <input
                  value={reason}
                  placeholder={r.decisions[issue.id]?.reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              </label>
              <button
                disabled={busy || !reason.trim()}
                onClick={() =>
                  void act("resolve", { issue: issue.id, reason }).then(() =>
                    setReason(""),
                  )
                }
              >
                Record review decision
              </button>
            </section>
          ) : (
            <p>No matching discrepancies.</p>
          )}
        </>
      )}
      <h3>Visual coverage · measure {current.getAttribute("number")}</h3>
      {r.dimensions.map((d) => (
        <button
          key={d}
          disabled={busy}
          aria-pressed={!!r.coverage[bar]?.[d]}
          onClick={() => void act("coverage", { dimension: d })}
        >
          {r.coverage[bar]?.[d] ? "✓ " : "Check "}
          {d}
        </button>
      ))}
      <p>
        {
          Object.values(r.coverage).filter(
            (v) => Object.keys(v).length === r.dimensions.length,
          ).length
        }{" "}
        of {measures.length} measures checked
        {!isCopy && (
          <>
            {" "}
            · {Object.keys(r.decisions).length} of {r.issues.length}{" "}
            discrepancies resolved
          </>
        )}
      </p>
      {!isLearning && (
        <>
          <label>
            Reviewer
            <input
              value={reviewer}
              onChange={(e) => setReviewer(e.target.value)}
            />
          </label>
          <button
            disabled={busy || !reviewer.trim()}
            onClick={() => void act("approve", { reason: reviewer })}
          >
            Approve for Practice
          </button>
        </>
      )}
      <span role="status">{message}</span>
      {r.approval && (
        <p>
          {r.approval.active
            ? "Approved for Practice"
            : "Superseded Practice approval"}{" "}
          · {r.approval.reviewer} · {r.approval.approved}
        </p>
      )}
      {r.approval?.active ? (
        <div>
          <button
            onClick={() =>
              void api<LessonPlan>(base + "/lesson")
                .then((p) => {
                  setPlan(
                    JSON.stringify(
                      {
                        sections: p.sections,
                        section_order: p.section_order,
                        chunks: p.chunks,
                      },
                      null,
                      2,
                    ),
                  );
                  setLesson(p);
                  setRuleDecisions({});
                  setSpecialReviewed(false);
                  setOrnamentPitches(
                    Object.fromEntries(
                      p.ornaments.map((mark) => [
                        mark.id,
                        mark.pitches.join(", "),
                      ]),
                    ),
                  );
                })
                .catch(fail)
            }
          >
            {lesson?.migration
              ? "Refresh migration preview"
              : "Create or revise Learning lesson"}
          </button>
          {lesson && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void (async () => {
                  try {
                    await api(
                      base + "/lesson",
                      json("POST", {
                        revision: lesson.revision,
                        reviewer,
                        ...JSON.parse(plan),
                        migration_token: lesson.migration?.token ?? "",
                        rule_decisions: ruleDecisions,
                        reviewed_special_notation: specialReviewed,
                        ornament_pitches: Object.fromEntries(
                          lesson.ornaments.map(({ id }) => [
                            id,
                            (ornamentPitches[id] ?? "")
                              .split(",")
                              .map((v) => v.trim())
                              .filter(Boolean)
                              .map(Number),
                          ]),
                        ),
                      }),
                    );
                    setPlan("");
                    setLesson(null);
                    setMessage("Lesson registered in the Learning catalogue");
                  } catch (error) {
                    fail(error);
                  }
                })();
              }}
            >
              {lesson.migration ? (
                <>
                  <p>
                    Existing chunks and manual learnt marks carry over.
                    Automatic passes covering changed passages will require
                    reassessment.
                  </p>
                  {Object.entries(lesson.migration.changed_measures).map(
                    ([staff, measures]) => (
                      <p key={staff}>
                        Staff {staff} changed measures ·{" "}
                        {measures.join(", ") || "None"}
                      </p>
                    ),
                  )}
                  {Object.entries(lesson.migration.rules).map(
                    ([rule, mapped]) => (
                      <label key={rule}>
                        {rule}
                        <select
                          value={ruleDecisions[rule] ?? ""}
                          onChange={(e) => {
                            const value = e.target.value;
                            setRuleDecisions((decisions) => ({
                              ...decisions,
                              [rule]: value,
                            }));
                          }}
                        >
                          <option value="">Decide this personal rule</option>
                          {mapped && (
                            <option value="retain">
                              Retain at matching note
                            </option>
                          )}
                          <option value="retire">Retire rule</option>
                          {Object.entries(lesson.migration?.targets ?? {}).map(
                            ([id, [measure, staff, beat, pitch]]) => (
                              <option key={id} value={id}>
                                Remap to m. {measure} · staff {staff} · beat{" "}
                                {beat} · MIDI {pitch} · {id}
                              </option>
                            ),
                          )}
                        </select>
                      </label>
                    ),
                  )}
                </>
              ) : (
                <label>
                  Proposed teaching sections and chunks
                  <textarea
                    rows={10}
                    value={plan}
                    onChange={(e) => setPlan(e.target.value)}
                  />
                </label>
              )}
              {Boolean(
                lesson.grace_measures.length || lesson.ornaments.length,
              ) && (
                <fieldset>
                  <legend>Special notation</legend>
                  {lesson.grace_measures.length > 0 && (
                    <p>
                      Written grace attacks are required in measures{" "}
                      {lesson.grace_measures.join(", ")}.
                    </p>
                  )}
                  {lesson.ornaments.map((mark) => (
                    <label key={mark.id}>
                      {mark.mark} · m. {mark.measure} · staff {mark.staff} ·
                      beat {mark.beat} · principal MIDI {mark.principal}
                      <input
                        placeholder="Extra MIDI pitches, comma-separated"
                        value={ornamentPitches[mark.id] ?? ""}
                        onChange={(e) => {
                          const value = e.target.value;
                          setOrnamentPitches((values) => ({
                            ...values,
                            [mark.id]: value,
                          }));
                        }}
                      />
                    </label>
                  ))}
                  {lesson.ornaments.length > 0 && (
                    <p>
                      Leave pitches blank to require the written principal
                      alone. Additional pitches apply only around this attack.
                      Changed allowances require reassessment.
                    </p>
                  )}
                  <label>
                    <input
                      type="checkbox"
                      checked={specialReviewed}
                      onChange={(e) => setSpecialReviewed(e.target.checked)}
                    />
                    I reviewed the written grace attacks and ornament
                    allowances.
                  </label>
                </fieldset>
              )}
              <p>
                Each hand has its own visible study, hidden recall and
                connection stages. Check every chunk boundary and teaching focus
                before accepting. Section indices start at zero. A section order
                can establish independent sections in the chosen teaching order.
              </p>
              <button
                disabled={
                  !reviewer.trim() ||
                  (Boolean(
                    lesson.grace_measures.length || lesson.ornaments.length,
                  ) &&
                    !specialReviewed) ||
                  Object.keys(lesson.migration?.rules ?? {}).some(
                    (rule) => !ruleDecisions[rule],
                  )
                }
              >
                {lesson.migration
                  ? "Accept reviewed lesson migration"
                  : "Accept reviewed lesson plan"}
              </button>
            </form>
          )}
        </div>
      ) : null}
      <details>
        <summary>Revision history</summary>
        {r.history.map((h) => (
          <p key={h.id}>
            <a href={`/api${base}/revision/${h.id}`}>{h.reason}</a>
          </p>
        ))}
      </details>
    </div>
  );
}
