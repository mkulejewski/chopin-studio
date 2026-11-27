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
import { PieceSessions } from "../PieceSessions";
import { RecordingsLibrary } from "../RecordingsLibrary";
import { References } from "../References";
import { referenceLabel } from "../referenceLabels";
import { TouchButton } from "../TouchButton";
import { api, json, type Piece, type Session, type Volume } from "../api";

type Props = {
  libraryView: "scores" | "recordings";
  setLibraryView: React.Dispatch<React.SetStateAction<"scores" | "recordings">>;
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
  filter: string;
  setFilter: React.Dispatch<React.SetStateAction<string>>;
  learntOnly: boolean;
  setLearntOnly: (learntOnly: boolean) => void;
  volumes: Volume[];
  run: (action: () => Promise<unknown>) => Promise<void>;
  refresh: () => Promise<void>;
  choose: (p: Piece) => void;
  openEdit: (p: Piece) => void;
  learningPieceIds: string[];
  certificationPieceIds: string[];
  onCertification: (pieceId: string) => void;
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

function isLearnt(piece: Piece) {
  return piece.mastery != null || Boolean(piece.forgotten);
}

function referenceCounts(piece: Piece) {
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
  filter,
  setFilter,
  learntOnly,
  setLearntOnly,
  volumes,
  run,
  refresh,
  choose,
  openEdit,
  learningPieceIds,
  certificationPieceIds,
  onCertification,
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
  const filtered = pieces.filter(
    (p) =>
      (!learntOnly || isLearnt(p)) &&
      (filter === "All pieces" ||
        p.genre === filter ||
        p.intent === filter ||
        (filter === "Favourites" && p.favourite) ||
        (filter === "Learning" && p.practice_status === "Learning")) &&
      `${p.title} ${p.opus} ${p.musical_key}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  return (
    <section className="content">
      <div className="page-heading">
        <div>
          <span className="eyebrow">A LIFETIME OF CHOPIN</span>
          <h1>
            {libraryView === "scores"
              ? "Your score library."
              : "Your recordings library."}
          </h1>
          <p>
            {libraryView === "scores"
              ? "Individual pieces. Familiar editions. All in one place."
              : "Saved performances and passages, organised by piece."}
          </p>
        </div>
        {libraryView === "scores" && (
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
        )}
      </div>
      <div
        className="button-row library-views"
        role="group"
        aria-label="Library views"
      >
        <TouchButton
          className={libraryView === "scores" ? "primary" : "secondary"}
          aria-pressed={libraryView === "scores"}
          onClick={() => setLibraryView("scores")}
        >
          Score Library
        </TouchButton>
        <TouchButton
          className={libraryView === "recordings" ? "primary" : "secondary"}
          aria-pressed={libraryView === "recordings"}
          onClick={() => setLibraryView("recordings")}
        >
          Recordings Library
        </TouchButton>
      </div>
      {libraryView === "recordings" ? (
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
            <select
              aria-label="Filter library"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              {[
                "All pieces",
                "Favourites",
                "Learning",
                "Nocturnes",
                "Études",
                "Preludes",
                "Waltzes",
                "Polonaises",
                "Mazurkas",
                "Impromptus",
                "Sonatas",
                "Ballades",
                "Review",
                "Next",
                "Planned",
                "Dream",
              ].map((f) => (
                <option key={f}>{f}</option>
              ))}
            </select>
            <div
              className="button-row"
              role="group"
              aria-label="Repertoire scope"
            >
              <TouchButton
                className={learntOnly ? "secondary" : "primary"}
                aria-pressed={!learntOnly}
                onClick={() => setLearntOnly(false)}
              >
                All
              </TouchButton>
              <TouchButton
                className={learntOnly ? "primary" : "secondary"}
                aria-pressed={learntOnly}
                onClick={() => setLearntOnly(true)}
              >
                Learnt
              </TouchButton>
            </div>
          </div>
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
                  {filtered.findIndex((x) => x.genre === p.genre) ===
                    filtered.indexOf(p) && (
                    <h2 className="genre-heading">Chopin / {p.genre}</h2>
                  )}
                  <article className="piece-card" data-piece-id={p.id}>
                    <span className="eyebrow">{p.genre}</span>
                    <h2>{p.title}</h2>
                    {isLearnt(p) && (
                      <span className="learnt-badge">
                        <BookmarkCheck size={16} aria-hidden="true" /> Learnt
                      </span>
                    )}
                    <p className="piece-key">{p.musical_key}</p>
                    <p>{p.catalogue_path}</p>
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
                      <span className={p.reference_count ? "available" : ""}>
                        {referenceCounts(p)}
                      </span>
                    </div>
                    <div className="card-buttons">
                      <TouchButton
                        className="primary"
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
                        onClick={() => setLibraryPiece(p)}
                      >
                        <History size={18} />
                        Saved sessions
                      </TouchButton>
                      {learningPieceIds.includes(p.id) && (
                        <TouchButton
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
                      {certificationPieceIds.includes(p.id) && (
                        <TouchButton
                          className="secondary piece-learning-button"
                          onClick={() => onCertification(p.id)}
                        >
                          <ClipboardCheck size={18} />
                          Score certification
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
            <h2>The Paderewski collection</h2>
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
                    <a href={v.source} target="_blank" rel="noreferrer">
                      Source & attribution ↗
                    </a>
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
