import {
  BookmarkMinus,
  BookmarkPlus,
  CornerUpLeft,
  RotateCcw,
} from "lucide-react";
import type { Dispatch, SetStateAction } from "react";
import { TouchButton as Button } from "../TouchButton";
import { api, json } from "../api";
import {
  downloadJson,
  progressFilename,
  ProgressTransfer,
  type TransferPreview,
} from "./ProgressTransfer";
import { range } from "./format";
import { RoutineEditor } from "./RoutineEditor";
import type { Config, NoteError, Snapshot, Target } from "./types";

type Props = {
  busy: boolean;
  data: Snapshot;
  setConfig: Dispatch<SetStateAction<Config | null>>;
  setChunkText: Dispatch<SetStateAction<string>>;
  setEditing: Dispatch<SetStateAction<boolean>>;
  editing: boolean;
  target: Target | null;
  reviewEnd: number | null;
  rule: NoteError | null;
  run: (
    path: string,
    body?: unknown,
    method?: string,
  ) => Promise<boolean | undefined>;
  includeCurrent: boolean;
  setIncludeCurrent: Dispatch<SetStateAction<boolean>>;
  config: Config | null;
  chunkText: string;
  onError: (error: unknown) => void;
};

export function ChunkMap({
  busy,
  data,
  setConfig,
  setChunkText,
  setEditing,
  editing,
  target,
  reviewEnd,
  rule,
  run,
  includeCurrent,
  setIncludeCurrent,
  config,
  chunkText,
  onError,
}: Props) {
  return (
    <div className="learning-card learning-chunk-map">
      <div className="section-heading">
        <h2>Your chunk map</h2>
        <Button
          disabled={busy || !!data.active || !!data.pending_at}
          onClick={() => {
            setConfig({ ...data.profile.config });
            setChunkText(
              data.profile.chunks.map((c) => `${c.start}-${c.end}`).join(", "),
            );
            setEditing(!editing);
          }}
        >
          Edit routine & chunks
        </Button>
      </div>
      {data.lesson.section_order && (
        <details open className="learning-progression">
          <summary>Proposed section progression</summary>
          <p>{data.lesson.plan_summary}</p>
          <ol>
            {data.lesson.section_order.map((index) => {
              const section = data.lesson.sections[index];
              return (
                <li key={index}>
                  <strong>
                    {section.title} · {range(section.start, section.end)}
                  </strong>
                </li>
              );
            })}
          </ol>
          <p>
            Then practise the transitions and assemble the larger blocks. Use
            each hand separately before coordinating; practise short, relaxed
            gestures before longer runs.
          </p>
        </details>
      )}
      <div className="learning-chunk-legend" aria-label="Chunk map actions">
        <span>
          <BookmarkPlus size={16} aria-hidden="true" /> Mark as learnt
        </span>
        <span>
          <BookmarkMinus size={16} aria-hidden="true" /> Mark as unlearnt
        </span>
      </div>
      <div className="learning-chunks">
        {(includeCurrent || data.lesson.piece_id !== "n15-1") && (
          <Button
            className={`learning-chunk learning-chunk-review ${data.review.active && target?.start === data.review.learned_start && target?.end === reviewEnd ? "current" : ""}`}
            disabled={
              busy ||
              editing ||
              !!rule ||
              !data.ready ||
              !!data.active ||
              reviewEnd === null
            }
            title="Recall the learned span. Your learning position and streak are kept."
            onClick={() =>
              void run("/review", { include_current: includeCurrent })
            }
          >
            <RotateCcw size={16} />
            <span>
              {includeCurrent
                ? "Review through current chunk"
                : data.lesson.section_order
                  ? "Review learned in this section"
                  : "Review all learned from the beginning"}
              <small>
                {reviewEnd === null
                  ? "No learned chunks yet"
                  : range(
                      includeCurrent
                        ? data.review.current_start
                        : (data.review.learned_start ??
                            data.review.current_start),
                      reviewEnd,
                    )}
              </small>
            </span>
          </Button>
        )}
        {data.lesson.piece_id === "e25-1" && (
          <Button
            className="learning-chunk learning-chunk-review"
            disabled={
              busy ||
              editing ||
              !!rule ||
              !data.ready ||
              !!data.active ||
              data.review.learned_end === null
            }
            onClick={() => void run("/review", { mode: "expanding" })}
          >
            Review all learned · build backward
            <small>Last 2 chunks, then 4, 6… through all learned chunks</small>
          </Button>
        )}
        {data.profile.chunks.map((c, i) => {
          const resumeLearning =
            data.review.active && data.learning_target?.chunk === i;
          const done = data.profile.completed.some((id) =>
            id.includes(`:hidden:${c.start}:${c.end}`),
          );
          const automatic = Object.keys(
            data.profile.automatic_completed ?? {},
          ).some((id) => id.includes(`:hidden:${c.start}:${c.end}`));
          const chunkStatus = data.manual_chunks?.[i];
          const learnt = !!chunkStatus?.learnt;
          const current = target?.chunk === i;
          const className = `learning-chunk learning-chunk-card ${learnt ? "done" : ""} ${current ? "current" : ""}`;
          const canReview = learnt && data.ready;
          const measures = range(c.start, c.end);
          const flagAction = learnt ? "Mark as unlearnt" : "Mark as learnt";
          const FlagIcon = learnt ? BookmarkMinus : BookmarkPlus;
          const StatusIcon = resumeLearning ? CornerUpLeft : RotateCcw;
          const status = chunkStatus?.review
            ? "Check flag"
            : learnt
              ? "Learnt"
              : "Unlearnt";
          const statusDetails = [
            status,
            done &&
              (automatic ? "Automatically completed" : "Recall stage complete"),
            chunkStatus?.review && "Previous flag needs review",
            current && "Current",
          ]
            .filter(Boolean)
            .join(" · ");
          const chunkLabel = (
            <span className="learning-chunk-label">
              <strong>
                {measures}
                {(canReview || resumeLearning) && (
                  <StatusIcon size={12} aria-hidden="true" />
                )}
              </strong>
              <small
                title={statusDetails || status}
                aria-label={statusDetails || status}
              >
                {status}
              </small>
            </span>
          );
          return (
            <div
              key={i}
              className={className}
              title={c.focus}
              aria-current={current ? "step" : undefined}
            >
              {canReview || resumeLearning ? (
                <Button
                  className="learning-chunk-select"
                  aria-description={statusDetails || status}
                  aria-label={
                    resumeLearning
                      ? `Return to learning chunk ${measures}`
                      : `Review learned chunk ${measures}`
                  }
                  disabled={busy || editing || !!rule}
                  onClick={() =>
                    void (resumeLearning
                      ? run("/review/leave")
                      : run("/review", { chunk_index: i }))
                  }
                >
                  {chunkLabel}
                </Button>
              ) : (
                chunkLabel
              )}
              <Button
                className="learning-chunk-flag"
                disabled={busy || editing}
                aria-label={`${flagAction} for measures ${c.start}–${c.end}`}
                title={flagAction}
                onClick={() =>
                  void run(`/manual/${i}`, { learnt: !learnt }, "PUT")
                }
              >
                <FlagIcon size={18} aria-hidden="true" />
              </Button>
            </div>
          );
        })}
      </div>
      <div className="learning-review">
        <h3>Previously learned chunks</h3>
        {data.review.active ? (
          <>
            <p>
              Reviewing measures {target && range(target.start, target.end)}.
              Your learning position and streak are kept.
            </p>
          </>
        ) : (
          <>
            <p>
              {data.review.learned_passages?.length
                ? `Connected learned passages: ${data.review.learned_passages.map(([start, end]) => range(start, end)).join(", ")}.`
                : data.review.learned_end !== null
                  ? `Learned so far: ${range(data.review.learned_start ?? data.review.current_start, data.review.learned_end)}.`
                  : "No learnt chunks yet."}
            </p>
            <label className="learning-checkbox">
              <input
                type="checkbox"
                checked={includeCurrent}
                onChange={(event) => setIncludeCurrent(event.target.checked)}
              />
              Include the current chunk
            </label>
          </>
        )}
        <details>
          <summary>Future review plans</summary>
          <p>
            Learning restores this piece and hand’s saved position after
            restarting Studio. It offers learned passage review when available.
            Press Start review when ready, or Return to learning to continue
            your assignment. Spaced review scheduling is planned.
          </p>
        </details>
      </div>
      <details>
        <summary>Learning progress import and export</summary>
        <ProgressTransfer
          save={async () => {
            downloadJson(
              progressFilename,
              await api("/learning/progress/export"),
            );
            return "Learning progress exported.";
          }}
          preview={(document) =>
            api<TransferPreview>(
              "/learning/progress/import",
              json("POST", { document }),
            )
          }
          apply={(document, token, decisions) =>
            api<TransferPreview>(
              "/learning/progress/import",
              json("POST", { document, token, decisions }),
            )
          }
        />
      </details>
      {editing && config && (
        <RoutineEditor
          chunkText={chunkText}
          data={data}
          run={run}
          setEditing={setEditing}
          onError={onError}
          config={config}
          setConfig={setConfig}
          setChunkText={setChunkText}
          busy={busy}
        />
      )}
    </div>
  );
}
