import {
  BookOpen,
  BookmarkCheck,
  ClipboardCheck,
  GraduationCap,
  History,
  SlidersHorizontal,
  Upload,
} from "lucide-react";
import React from "react";
import type { CopyReview } from "../digitization/DigitalCopies";
import { DigitalStudio } from "../digitization/DigitalStudio";
import { DigitizationJobs } from "../digitization/DigitizationJobs";
import type { LibraryView } from "../appTypes";
import { FilterChips } from "../FilterChips";
import {
  chopin,
  knownComposers,
  libraryMatches,
  newPiece,
  repertoireStatusLabel,
  tags,
  learnt as isLearnt,
  type Tag,
} from "../libraryFilters";
import { PieceSessions } from "../PieceSessions";
import { RecordingsLibrary } from "../RecordingsLibrary";
import { References } from "../References";
import { referenceLabel } from "../referenceLabels";
import { TouchButton } from "../TouchButton";
import { api, json, type Piece, type Session, type Volume } from "../api";

type Props = {
  libraryView: LibraryView;
  setLibraryView: React.Dispatch<React.SetStateAction<LibraryView>>;
  pieces: Piece[];
  recordingPiece: string | null;
  setRecordingPiece: React.Dispatch<React.SetStateAction<string | null>>;
  setLibraryPiece: React.Dispatch<React.SetStateAction<Piece | null>>;
  setCleanupOpen: React.Dispatch<React.SetStateAction<boolean>>;
  inspect: (
    s: Session,
    target?: string,
    segmentId?: string | null,
  ) => Promise<void>;
  libraryPiece: Piece | null;
  setReviewSegment: React.Dispatch<React.SetStateAction<string | null>>;
  search: string;
  setSearch: React.Dispatch<React.SetStateAction<string>>;
  volumes: Volume[];
  run: (action: () => Promise<unknown>) => Promise<void>;
  refresh: () => Promise<void>;
  choose: (p: Piece) => void;
  openEdit: (p: Piece) => void;
  onProgress: (id: string) => void;
  learningPieceIds: string[];
  certificationPieceIds: string[];
  onCertification: (pieceId: string) => void;
  onLearningRule: (
    pieceId: string,
    noteId: string,
    correction: boolean,
  ) => void;
  busy: boolean;
  setLearningPieceId: React.Dispatch<React.SetStateAction<string>>;
  setTab: (next: string) => void;
  importVolume: React.RefObject<string>;
  pdfImport: React.RefObject<HTMLInputElement | null>;
  fail: (e: unknown) => void;
};

type Performance = {
  pitch_score: number;
  coverage: number | null;
  reference_quality: "verified" | "provisional";
  tempo_bpm: number | null;
  performed: string;
};

type LibraryPerformance = Record<string, Performance>;

const libraryViews = [
  { id: "scores", label: "Score Library" },
  { id: "recordings", label: "Recordings Library" },
  { id: "digitization", label: "Score Review" },
] as const;
const quickScopes = ["All", "Learnt"];
const extraScopes = [
  "Learning",
  "Maintaining",
  "Review",
  "Planned",
  "Next",
  "Dream",
  "Unplanned",
];

function PerformanceSummary({ performance }: { performance: Performance }) {
  return (
    <div className="library-performance">
      <div className="library-benchmark-date">
        <span>Best complete take</span>
        <time dateTime={performance.performed}>
          {performance.performed.slice(0, 10)}
        </time>
      </div>
      <div className="library-pitch-score">
        <span>Pitch score</span>
        <strong>{performance.pitch_score}%</strong>
      </div>
      <meter
        min={0}
        max={100}
        value={performance.pitch_score}
        aria-hidden="true"
      />
      <dl>
        <div>
          <dt>Inferred tempo</dt>
          <dd>
            {performance.tempo_bpm == null
              ? "—"
              : `${Math.round(performance.tempo_bpm)} BPM`}
          </dd>
        </div>
        <div>
          <dt>Score coverage</dt>
          <dd>
            {performance.coverage == null
              ? "—"
              : `${Math.round(performance.coverage * 100)}%`}
          </dd>
        </div>
      </dl>
      <small>{referenceLabel(performance.reference_quality)}</small>
    </div>
  );
}

function referenceCounts(piece: Piece) {
  if (piece.digital_copy_quality !== undefined)
    return piece.digital_copy_quality
      ? referenceLabel(piece.digital_copy_quality)
      : "No digital scores";
  const total = piece.reference_count ?? 0;
  if (!total) return "No digital scores";
  const reviewed = piece.verified_reference_count;
  if (reviewed == null)
    return `${total} digital ${total === 1 ? "score" : "scores"}`;
  const unreviewed = piece.provisional_reference_count ?? 0;
  return (
    [
      ["verified", reviewed],
      [reviewed ? "legacy" : "provisional", unreviewed],
      ["rejected", total - reviewed - unreviewed],
    ] as const
  )
    .filter(([, count]) => count > 0)
    .map(([quality, count]) => `${count} ${referenceLabel(quality, count)}`)
    .join(" · ");
}

export function LibraryPage({
  libraryView,
  setLibraryView,
  pieces,
  recordingPiece,
  setRecordingPiece,
  setLibraryPiece,
  setCleanupOpen,
  inspect,
  libraryPiece,
  setReviewSegment,
  search,
  setSearch,
  volumes,
  run,
  refresh,
  choose,
  openEdit,
  onProgress,
  learningPieceIds,
  certificationPieceIds,
  onCertification,
  onLearningRule,
  busy,
  setLearningPieceId,
  setTab,
  importVolume,
  pdfImport,
  fail,
}: Props) {
  const [performance, setPerformance] = React.useState<
    LibraryPerformance | "unavailable" | null
  >(null);
  const showCards = libraryView === "scores" && !libraryPiece;
  React.useEffect(() => {
    if (!showCards) return;
    const controller = new AbortController();
    setPerformance(null);
    void api<LibraryPerformance>("/library/performance", {
      signal: controller.signal,
    })
      .then((result) => {
        if (!controller.signal.aborted) setPerformance(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) setPerformance("unavailable");
      });
    return () => controller.abort();
  }, [showCards, pieces]);
  const [studio, setStudio] = React.useState<{
    piece: Piece;
    jobId?: string;
    copy?: CopyReview;
  } | null>(null);
  const [filtersExpanded, setFiltersExpanded] = React.useState(false);
  const [composer, setComposer] = React.useState(
    () => localStorage.getItem("library-composer") ?? chopin,
  );
  const [genre, setGenre] = React.useState("");
  const [scope, writeScope] = React.useState(
    () => sessionStorage.getItem("library-scope") ?? "Learnt",
  );
  function setScope(value: string) {
    writeScope(value);
    sessionStorage.setItem("library-scope", value);
  }
  const [selected, setSelected] = React.useState<Tag[]>([]);
  const [editionForm, setEditionForm] = React.useState(false);
  const [recordings, setRecordings] = React.useState(new Set<string>());
  React.useEffect(() => {
    if (!selected.includes("Recordings available")) return;
    const controller = new AbortController();
    void api("/recordings/library", { signal: controller.signal })
      .then((data) => {
        const ids = new Set<string>();
        const sessionPiece = new Map<string, string>(
          data.sessions.map((s: any) => [s.id, s.learning_piece_id]),
        );
        for (const s of data.sessions)
          if (s.audio_sources?.length && s.learning_piece_id)
            ids.add(s.learning_piece_id);
        for (const seg of data.segments)
          if (seg.audio_sources?.length)
            ids.add(seg.piece_id ?? sessionPiece.get(seg.session_id));
        if (!controller.signal.aborted) setRecordings(ids);
      })
      .catch((e) => {
        if (!controller.signal.aborted) fail(e);
      });
    return () => controller.abort();
  }, [selected]);
  function selectComposer(value: string) {
    setComposer(value);
    localStorage.setItem("library-composer", value);
    setGenre("");
  }
  function clear() {
    selectComposer("");
    setScope("All");
    setSelected([]);
    setSearch("");
  }
  const composers = [
    ...new Set([...knownComposers, ...pieces.map((p) => p.composer)]),
  ];
  const genres = [
    ...new Set(
      pieces
        .filter((p) => !composer || p.composer === composer)
        .map((p) => p.genre),
    ),
  ].sort();
  const filtered = pieces.filter((p) =>
    libraryMatches(
      p,
      composer,
      genre,
      scope,
      search,
      selected,
      volumes.find((v) => v.id === p.volume_id),
      learningPieceIds,
      recordings,
    ),
  );
  const hasExtraFilters =
    genre !== "" ||
    selected.length > 0 ||
    extraScopes.includes(scope) ||
    (composer !== "" && composer !== chopin);
  function closeStudio() {
    setStudio(null);
    void refresh().catch(fail);
  }
  if (studio)
    return (
      <DigitalStudio
        piece={studio.piece}
        initialJobId={studio.jobId}
        initialReview={studio.copy}
        backLabel={
          libraryView === "digitization"
            ? "Back to Score Review"
            : "Back to Score Library"
        }
        openRule={(id, correction) =>
          onLearningRule(studio.piece.id, id, correction)
        }
        volumes={volumes}
        back={closeStudio}
        fail={fail}
      />
    );
  return (
    <section className="content">
      <div className="page-heading">
        <div>
          <span className="eyebrow">My repertoire</span>
          <h1>
            {libraryView === "digitization"
              ? "Score Review"
              : libraryView === "scores"
                ? "Your score library."
                : "Your recordings library."}
          </h1>
          {libraryView !== "digitization" && (
            <p>
              {libraryView === "scores"
                ? "Individual pieces. Familiar editions. All in one place."
                : "Saved performances and passages, organised by piece."}
            </p>
          )}
        </div>
        {libraryView === "scores" && (
          <div className="button-row">
            <TouchButton
              className="primary"
              onClick={() => {
                setScope("All");
                setGenre("");
                setSelected([]);
                setSearch("");
                openEdit(newPiece(composer));
              }}
            >
              Add piece
            </TouchButton>
            <TouchButton
              className="secondary"
              onClick={() =>
                document
                  .getElementById("volume-imports")
                  ?.scrollIntoView({ behavior: "smooth" })
              }
            >
              <Upload size={19} />
              Import a score
            </TouchButton>
          </div>
        )}
      </div>
      <div
        className="button-row library-views"
        role="group"
        aria-label="Library views"
      >
        {libraryViews.map(({ id, label }) => (
          <TouchButton
            key={id}
            data-usage-action={`library-${id}`}
            className={libraryView === id ? "primary" : "secondary"}
            aria-pressed={libraryView === id}
            onClick={() => setLibraryView(id)}
          >
            {label}
          </TouchButton>
        ))}
      </div>
      {libraryView === "digitization" ? (
        <DigitizationJobs
          pieces={pieces}
          fail={fail}
          onRemoved={() => void refresh().catch(fail)}
          open={(piece, job) =>
            setStudio(
              "copy_edition" in job
                ? { piece, copy: job }
                : { piece, jobId: job.id },
            )
          }
        />
      ) : libraryView === "recordings" ? (
        <RecordingsLibrary
          pieces={pieces}
          initialPiece={recordingPiece}
          onSelectPiece={setRecordingPiece}
          onOpen={(s, segmentId) => {
            setLibraryPiece(null);
            setCleanupOpen(false);
            void inspect(s, "Sessions", segmentId);
          }}
          onAnalyse={(s, segmentId) => {
            setLibraryPiece(null);
            void inspect(s, "Analysis", segmentId);
          }}
        />
      ) : libraryPiece ? (
        <PieceSessions
          key={libraryPiece.id}
          piece={libraryPiece}
          onClose={() => setLibraryPiece(null)}
          onOpen={(s, segmentId) => {
            void inspect(s);
            setReviewSegment(segmentId);
          }}
        />
      ) : (
        <>
          <div className="search-row">
            <input
              aria-label="Search pieces"
              placeholder="Search a title, opus or key…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <TouchButton className="secondary" onClick={clear}>
              Clear all
            </TouchButton>
          </div>
          {filtersExpanded && (
            <FilterChips
              label="Composers"
              values={[...composers, ""]}
              active={[composer]}
              select={selectComposer}
              display={(v) =>
                v
                  ? knownComposers.includes(v)
                    ? v.split(" ").at(-1)!
                    : v
                  : "All composers"
              }
            />
          )}
          <div className="button-row">
            <FilterChips
              label="Repertoire scope"
              values={
                filtersExpanded ? [...quickScopes, ...extraScopes] : quickScopes
              }
              active={[scope]}
              select={(v) => setScope(v === scope ? "All" : v)}
            />
            <TouchButton
              className="secondary"
              aria-expanded={filtersExpanded}
              data-usage-action="library-filters"
              onClick={() => setFiltersExpanded(!filtersExpanded)}
            >
              {filtersExpanded
                ? "Show fewer filters"
                : hasExtraFilters
                  ? "Show more filters (active)"
                  : "Show more filters"}
            </TouchButton>
          </div>
          {filtersExpanded && (
            <>
              <FilterChips
                label="Genres"
                values={["", ...genres]}
                active={[genre]}
                select={(v) => setGenre(v === genre ? "" : v)}
                display={(v) => v || "All genres"}
              />
              <FilterChips
                label="Score tags"
                values={[...tags]}
                active={selected}
                select={(v) => {
                  const tag = v as Tag;
                  setSelected((prev) =>
                    prev.includes(tag)
                      ? prev.filter((x) => x !== tag)
                      : [...prev, tag],
                  );
                }}
              />
            </>
          )}
          <p role="status">
            {filtered.length} of {pieces.length} works
          </p>
          <details>
            <summary>Batch digitization</summary>
            <p>
              Queue the visible works with mapped PDF pages. Each work keeps its
              own job and review queue.
            </p>
            <div className="button-row">
              <TouchButton
                className="secondary"
                disabled={
                  busy || !filtered.some((p) => p.start_page && p.end_page)
                }
                onClick={() =>
                  void run(async () => {
                    const errors: string[] = [];
                    for (const p of filtered.filter(
                      (p) => p.start_page && p.end_page,
                    )) {
                      try {
                        await api(
                          "/digital-studio/pieces/" + p.id,
                          json("POST", {
                            first: p.start_page,
                            last: p.end_page,
                            volume_id: p.volume_id,
                          }),
                        );
                      } catch (e) {
                        errors.push(p.title + " " + p.opus + " · " + String(e));
                      }
                    }
                    await refresh();
                    if (errors.length) throw Error(errors.join("\n"));
                  })
                }
              >
                Digitize mapped results
              </TouchButton>
              <TouchButton
                className="secondary"
                onClick={() => setLibraryView("digitization")}
              >
                View OMR jobs
              </TouchButton>
            </div>
          </details>
          {performance === "unavailable" && (
            <p role="status" className="empty-message">
              Performance scores are unavailable.
            </p>
          )}
          <div className="piece-grid">
            {filtered.map((p) => {
              const v = volumes.find((v) => v.id === p.volume_id);
              const score =
                performance !== "unavailable" ? performance?.[p.id] : undefined;
              return (
                <React.Fragment key={p.id}>
                  {filtered.findIndex(
                    (x) => x.genre === p.genre && x.composer === p.composer,
                  ) === filtered.indexOf(p) && (
                    <h2 className="genre-heading">
                      {p.composer} / {p.genre}
                    </h2>
                  )}
                  <article className="piece-card" data-piece-id={p.id}>
                    <span className="eyebrow">
                      {p.composer} · {p.genre}
                    </span>
                    <h2>{p.title}</h2>
                    {isLearnt(p) && (
                      <span className="learnt-badge">
                        <BookmarkCheck size={16} aria-hidden="true" /> Learnt
                      </span>
                    )}
                    <p className="piece-key">{p.musical_key}</p>
                    <p>{p.catalogue_path}</p>
                    {(p.collection || p.parent_id) && (
                      <p>
                        {[
                          p.collection,
                          pieces.find((x) => x.id === p.parent_id)?.title,
                        ]
                          .filter(Boolean)
                          .join(" / ")}
                      </p>
                    )}
                    <p>
                      {[
                        repertoireStatusLabel(p.practice_status),
                        p.mastery != null && `Level ${p.mastery}`,
                        p.favourite ? "Favourite" : "",
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                    {score ? (
                      <PerformanceSummary performance={score} />
                    ) : performance && performance !== "unavailable" ? (
                      <p className="library-no-performance">
                        No scored complete take yet
                      </p>
                    ) : null}
                    <div className="score-badges">
                      <span className={v?.filename ? "available" : ""}>
                        {v?.filename ? "PDF imported" : "PDF missing"}
                      </span>
                      <span
                        className={
                          (
                            p.digital_copy_quality === undefined
                              ? p.reference_count
                              : p.digital_copy_quality
                          )
                            ? "available"
                            : ""
                        }
                      >
                        {referenceCounts(p)}
                      </span>
                    </div>
                    {Boolean(p.omr_jobs) && (
                      <p>
                        {p.omr_jobs} digitization jobs · {p.omr_issues ?? 0}{" "}
                        reported discrepancies
                      </p>
                    )}
                    <div className="card-buttons">
                      <TouchButton
                        className="primary"
                        data-usage-action="score"
                        onClick={() => choose(p)}
                      >
                        <BookOpen size={18} />
                        Open score
                      </TouchButton>
                      <TouchButton
                        className="icon-button"
                        aria-label={`Edit ${p.title} Op. ${p.opus}`}
                        onClick={() => openEdit(p)}
                      >
                        <SlidersHorizontal size={19} />
                      </TouchButton>
                      <TouchButton
                        className="secondary piece-sessions-button"
                        data-usage-action="open-sessions"
                        onClick={() => setLibraryPiece(p)}
                      >
                        <History size={18} />
                        Saved sessions
                      </TouchButton>
                      {learningPieceIds.includes(p.id) && (
                        <TouchButton
                          data-usage-action="open-lesson"
                          className="secondary piece-learning-button"
                          disabled={busy}
                          onClick={() =>
                            void run(async () => {
                              await api(
                                "/learning/selection",
                                json("POST", { piece_id: p.id }),
                              );
                              setLearningPieceId(p.id);
                              setTab("Learning");
                            })
                          }
                        >
                          <GraduationCap size={18} />
                          Open in Learning
                        </TouchButton>
                      )}
                      <TouchButton
                        className="secondary"
                        data-usage-action="piece-progress"
                        onClick={() => onProgress(p.id)}
                      >
                        View Progress
                      </TouchButton>
                      {(v?.filename ||
                        !!p.omr_jobs ||
                        !!p.musicxml_reference_count ||
                        !!p.digital_copy_quality) && (
                        <TouchButton
                          className="secondary"
                          onClick={() => setStudio({ piece: p })}
                        >
                          Digitize/Review score
                        </TouchButton>
                      )}
                      {certificationPieceIds.includes(p.id) && (
                        <TouchButton
                          data-usage-action="open-lesson"
                          className="secondary piece-learning-button"
                          onClick={() => onCertification(p.id)}
                        >
                          <ClipboardCheck size={18} />
                          MIDI read-through
                        </TouchButton>
                      )}
                    </div>
                  </article>
                </React.Fragment>
              );
            })}
          </div>
          {!filtered.length && (
            <p className="empty-message">No pieces match this filter.</p>
          )}
          <div className="section-heading" id="volume-imports">
            <h2>Score editions &amp; volumes</h2>
            <TouchButton
              className="secondary"
              onClick={() => setEditionForm(!editionForm)}
            >
              Add edition
            </TouchButton>
            {editionForm && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const body = Object.fromEntries(
                    new FormData(e.currentTarget),
                  );
                  void run(async () => {
                    await api("/volumes", json("POST", body));
                    await refresh();
                    setEditionForm(false);
                  });
                }}
              >
                <label>
                  Volume or work title
                  <input name="title" required />
                </label>
                <label>
                  Edition and publisher
                  <input name="edition" required />
                </label>
                <label>
                  Source URL or provenance
                  <input name="source" />
                </label>
                <TouchButton disabled={busy}>Save edition</TouchButton>
              </form>
            )}
            <p>
              Import a legally obtained PDF, then set each piece’s PDF page
              range. No scans are bundled.
            </p>
          </div>
          <div className="volume-list">
            {volumes.map((v) => (
              <div className="volume-row" key={v.id}>
                <div className="volume-icon">
                  <BookOpen />
                </div>
                <div>
                  <strong>{v.title}</strong>
                  <p>
                    {v.filename
                      ? `${v.pages} PDF pages · Stored locally`
                      : "Awaiting your PDF"}{" "}
                    ·{" "}
                    {/^https?:\/\//i.test(v.source) ? (
                      <a href={v.source} target="_blank" rel="noreferrer">
                        Source & attribution ↗
                      </a>
                    ) : (
                      v.source || v.edition
                    )}
                  </p>
                </div>
                <TouchButton
                  className="secondary"
                  onClick={() => {
                    importVolume.current = v.id;
                    pdfImport.current?.click();
                  }}
                >
                  <Upload size={18} />
                  {v.filename ? "Replace PDF" : "Import PDF"}
                </TouchButton>
              </div>
            ))}
          </div>
          <References pieces={pieces} onError={fail} onChanged={refresh} />
        </>
      )}
    </section>
  );
}
