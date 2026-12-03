import { useEffect, useState } from "react";
import { TouchButton } from "../TouchButton";
import { api, type Piece } from "../api";
import { referenceEdition } from "../referenceLabels";
import type { CopyReview } from "./DigitalCopies";

export type DigitizationJob = {
  id: string;
  status: string;
  first: number;
  last: number;
  edition: string;
  running: boolean;
  issue_count?: number | null;
  error?: string | null;
  engines: Record<string, { error?: string | null; version?: string | null }>;
};

export function JobSummary({ job }: { job: DigitizationJob }) {
  return (
    <>
      <strong>
        {job.edition} · pages {job.first}–{job.last}
      </strong>
      <p role="status">
        {job.status}
        {job.issue_count != null && ` · ${job.issue_count} discrepancies`}
      </p>
      {job.error && <p>{job.error}</p>}
      {Object.entries(job.engines).map(([engine, result]) => (
        <p key={engine}>
          {engine} · {result.error ?? result.version}
        </p>
      ))}
    </>
  );
}

export function RemoveJobButton({
  job,
  onRemoved,
  fail,
}: {
  job: DigitizationJob;
  onRemoved: () => void;
  fail: (error: unknown) => void;
}) {
  const [busy, setBusy] = useState(false);
  async function remove() {
    if (
      !window.confirm(
        "Remove this job from the list? Its files and saved revisions will be kept.",
      )
    )
      return;
    setBusy(true);
    try {
      await api("/digital-studio/" + job.id + "/job", { method: "DELETE" });
      onRemoved();
    } catch (error) {
      fail(error);
    } finally {
      setBusy(false);
    }
  }
  return (
    <TouchButton
      className="secondary"
      disabled={busy || job.running}
      onClick={() => void remove()}
    >
      Remove job
    </TouchButton>
  );
}

type ReviewJob = DigitizationJob | CopyReview;
type LibraryJob = ReviewJob & { piece_id: string };

export function DigitizationJobs({
  pieces,
  open,
  onRemoved,
  fail,
}: {
  pieces: Piece[];
  open: (piece: Piece, job: ReviewJob) => void;
  onRemoved: () => void;
  fail: (error: unknown) => void;
}) {
  const [jobs, setJobs] = useState<LibraryJob[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function update() {
      try {
        const result = await api<LibraryJob[]>(
          "/digital-studio/jobs?include_reviews=true",
          {
            signal: controller.signal,
          },
        );
        if (controller.signal.aborted) return;
        setJobs(result);
        setFailed(false);
      } catch {
        if (controller.signal.aborted) return;
        setFailed(true);
      }
      timer = setTimeout(update, 2200);
    }
    void update();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [refresh]);

  const catalogue = new Map(pieces.map((piece) => [piece.id, piece]));
  const entries = (jobs ?? [])
    .map((job) => {
      const piece = catalogue.get(job.piece_id);
      return {
        job,
        piece,
        title: piece ? `${piece.title} ${piece.opus}`.trim() : job.piece_id,
      };
    })
    .sort(
      (a, b) =>
        Number("running" in b.job && b.job.running) -
          Number("running" in a.job && a.job.running) ||
        a.title.localeCompare(b.title) ||
        a.job.id.localeCompare(b.job.id),
    );

  const digitizationJobs = entries.flatMap(({ job, piece, title }) =>
    "copy_edition" in job
      ? []
      : [
          <article className="studio-job" key={job.id} aria-label={title}>
            <h3>{title}</h3>
            <JobSummary job={job} />
            {piece && (
              <TouchButton
                className="secondary"
                onClick={() => open(piece, job)}
              >
                {job.status === "needs review"
                  ? "Review digital score"
                  : "Open Digital Score Studio"}
              </TouchButton>
            )}
            <RemoveJobButton
              job={job}
              fail={fail}
              onRemoved={() => {
                setJobs(
                  (current) =>
                    current?.filter((item) => item.id !== job.id) ?? null,
                );
                setRefresh((value) => value + 1);
                onRemoved();
              }}
            />
          </article>,
        ],
  );
  const currentReviews = entries.flatMap(({ job, piece, title }) =>
    "copy_edition" in job
      ? [
          <article className="studio-job" key={job.id} aria-label={title}>
            <h3>{title}</h3>
            <p>Digital copy · {referenceEdition(job.copy_edition)}</p>
            <p>
              Library scan · {job.edition} · pages {job.first}–{job.last}
            </p>
            {piece && (
              <TouchButton
                className="secondary"
                onClick={() => open(piece, job)}
              >
                Continue review
              </TouchButton>
            )}
          </article>,
        ]
      : [],
  );
  return (
    <>
      {failed && <p role="status">Could not refresh jobs and reviews.</p>}
      {!failed && jobs === null && (
        <p role="status">Loading jobs and reviews…</p>
      )}
      {jobs !== null && (
        <>
          <section aria-label="Digitization job list">
            <h2>Digitization jobs</h2>
            {digitizationJobs.length ? (
              digitizationJobs
            ) : (
              <p>No digitization jobs yet.</p>
            )}
          </section>
          <section aria-label="Current score reviews">
            <h2>Current score reviews</h2>
            {currentReviews.length ? (
              currentReviews
            ) : (
              <p>No score reviews in progress.</p>
            )}
          </section>
        </>
      )}
    </>
  );
}
