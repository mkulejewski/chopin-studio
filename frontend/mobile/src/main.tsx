import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  Cable,
  ChartNoAxesCombined,
  House,
  Piano,
  Settings,
  X,
} from "lucide-react";
import { clock } from "../../src/api";
import { kindName } from "../../src/learning/format";
import {
  ProgressTransfer,
  type TransferPreview,
} from "../../src/learning/ProgressTransfer";
import type { Chunk, Config, Result, Target } from "../../src/learning/types";
import { DigitalChunk } from "./DigitalChunk";
import { phone } from "./native";
import "./mobile.css";

const pages = [
  { id: "home", name: "Home", icon: House },
  { id: "learning", name: "Learning", icon: BookOpen },
  { id: "practice", name: "Practice", icon: Piano },
  { id: "progress", name: "Progress", icon: ChartNoAxesCombined },
  { id: "settings", name: "Settings", icon: Settings },
] as const;
type Workspace = (typeof pages)[number]["id"];
type Hand = "both" | "right" | "left";
type Flag = { learnt: boolean; review: boolean };
type Technical = {
  id?: string;
  duration?: number;
  error?: string | null;
  piece: string | null;
  label: string;
  similarity: number;
  notes: number;
  velocity: number | null;
  excerpt: number;
  resolution: Record<string, number>;
  recommendation?: string;
  differences?: { measure: number; missing: number[]; extra: number[] }[];
};
type PhoneState = {
  workspace: Workspace;
  device: {
    ports: string[];
    connected: string | null;
    error: string | null;
    capabilities: {
      support: Record<string, string>;
      observed_release_values: number[];
      observed_controllers: number[];
    } | null;
  };
  capture: {
    active: string | null;
    duration: number;
    events: number;
    error: string | null;
    notes: Record<string, number>;
    pedals: Record<string, number>;
    recent: { at: number; message: string }[];
  };
  practice: Technical | null;
  live: Technical | null;
  practice_takes: Technical[];
  pending: boolean;
  learning_error: string | null;
  piece: string;
  pieces: { id: string; title: string; certified: boolean }[];
  content: {
    revision: string;
    fingerprint: string;
    source: {
      pdf_filename: string;
      pdf_sha256: string;
      pdf_pages: number[];
      licence: string;
    };
    coverage: number[];
    approval: { status: string; at: string; matched: number } | null;
  };
  bundle_version: string;
  notice: string;
  target: Target | null;
  learning_target: Target | null;
  hand: Hand;
  config: Config;
  chunks: Chunk[];
  flags: Flag[];
  chunk_statuses: (Flag & { automatic: boolean })[];
  progress: { completed: number; total: number };
  streak: number;
  active: { id: string; assisted: boolean } | null;
  score_visible: boolean;
  review_preview: boolean;
  expanding_ready: boolean;
  objective: string;
  latest: Result | null;
  pedal_enabled: boolean;
  last_transfer: string | null;
};
type Act = (action: string, args?: object) => void;
const hands: Record<Hand, string> = {
  both: "Both hands",
  right: "Right hand",
  left: "Left hand",
};

function Transfer({ status }: { status: string | null }) {
  return (
    <ProgressTransfer
      lastStatus={status}
      load={() => phone("pick_progress")}
      save={() => phone("save_progress")}
      share={() => phone("share_progress")}
      preview={(document) => phone<TransferPreview>("import", { document })}
      apply={(document, token, decisions) =>
        phone<TransferPreview>("import", { document, token, decisions })
      }
    />
  );
}

function PickPiece({
  state,
  act,
  busy,
}: {
  state: PhoneState;
  act: Act;
  busy: boolean;
}) {
  return (
    <label className="piece-field">
      <span>Piece</span>
      <select
        aria-label="Piece"
        value={state.piece}
        disabled={busy || !!state.capture.active}
        onChange={(event) => act("select", { piece: event.target.value })}
      >
        {state.pieces.map((piece) => (
          <option key={piece.id} value={piece.id}>
            {piece.title}
          </option>
        ))}
      </select>
    </label>
  );
}

function Learning({
  state,
  act,
  busy,
}: {
  state: PhoneState;
  act: Act;
  busy: boolean;
}) {
  const {
    target,
    active,
    piece,
    pending,
    latest,
    hand,
    flags,
    chunks,
    capture,
  } = state;
  const [controls, setControls] = useState(false);
  const [hideNow, setHideNow] = useState(false);
  const chunk = target?.chunk ?? state.learning_target?.chunk;
  const flag = chunk === undefined ? undefined : flags[chunk];
  const awaiting = !active && pending;
  const canStart = !!state.device.connected && !capture.active && !!target;
  const shown = state.score_visible && !hideNow;
  useEffect(() => {
    if (!busy) setHideNow(false);
  }, [busy]);
  const begin = () => {
    if (target?.kind !== "visible") setHideNow(true);
    act("start");
  };
  return (
    <main className="learning-workspace">
      <div className="learning-assignment">
        <div>
          <h1>
            {target
              ? `${kindName(target.kind)} · ${target.start}–${target.end}`
              : "Lesson complete"}
          </h1>
          <p>
            {chunk === undefined
              ? ""
              : `Chunk ${chunk + 1} of ${chunks.length} · `}
            {hands[hand]} · {state.progress.completed}/{state.progress.total}{" "}
            stages
            {state.streak > 0 && ` · streak ${state.streak}`}
          </p>
        </div>
        <button
          type="button"
          aria-expanded={controls}
          onClick={() => setControls(!controls)}
        >
          Lesson controls
        </button>
      </div>
      {controls && (
        <div className="lesson-options">
          <PickPiece state={state} act={act} busy={busy} />
          <label>
            Hands
            <select
              value={hand}
              disabled={busy || !!active}
              onChange={(e) => act("hand", { hand: e.target.value })}
            >
              {Object.entries(hands).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Chunk
            <select
              value={chunk ?? ""}
              disabled={busy || !!active}
              onChange={(e) => act("browse", { chunk: Number(e.target.value) })}
            >
              {chunk === undefined && <option value="">Choose a chunk</option>}
              {chunks.map((item, index) => {
                const marker = state.chunk_statuses[index];
                return (
                  <option key={index} value={index}>
                    {index + 1} · {item.start}–{item.end}
                    {marker.learnt
                      ? " · Manual learnt"
                      : marker.automatic
                        ? " · Recall complete"
                        : marker.review
                          ? " · Check previous flag"
                          : ""}
                  </option>
                );
              })}
            </select>
          </label>
          {state.expanding_ready && !active && (
            <button
              type="button"
              disabled={busy || !!capture.active || !state.device.connected}
              onClick={() => {
                setHideNow(true);
                act("expanding_review");
              }}
            >
              Review learnt prefix · build backward
            </button>
          )}
          {target?.kind === "review" && (
            <button type="button" disabled={busy} onClick={() => act("resume")}>
              Return to learning
            </button>
          )}
          {!!flag && (
            <button
              type="button"
              disabled={busy}
              aria-pressed={flag.learnt}
              onClick={() => act("manual", { chunk, learnt: !flag.learnt })}
            >
              {flag.learnt ? "Reverse learnt flag" : "Mark as learnt"}
            </button>
          )}
          <label className="toggle">
            <input
              type="checkbox"
              checked={state.config.auto_continue}
              disabled={busy || !!active}
              onChange={(e) => act("continue", { enabled: e.target.checked })}
            />{" "}
            Continue after a pass
          </label>
          <label className="toggle">
            <input
              type="checkbox"
              checked={state.pedal_enabled}
              disabled={busy}
              onChange={(e) => act("pedal", { enabled: e.target.checked })}
            />{" "}
            Middle-pedal repeat during capture
          </label>
        </div>
      )}
      <div className="learning-display">
        {!state.content.approval && (
          <p className="warning">
            Provisional mobile snapshot · automatic advancement disabled
          </p>
        )}
        {shown && target ? (
          <DigitalChunk
            key={`${piece}:${hand}:${target.id}`}
            target={target}
            hand={hand}
            chunks={chunks}
          />
        ) : (
          <section className="recall">
            <BookOpen aria-hidden size={29} />
            <h2>
              {target
                ? "Recall with the score hidden"
                : "Choose a chunk to review"}
            </h2>
            {target && active && (
              <button type="button" disabled={busy} onClick={() => act("peek")}>
                Reveal score · assisted
              </button>
            )}
            {target && !active && <p>Start when you’re ready to play.</p>}
          </section>
        )}
      </div>
      <footer className="learning-actions">
        <div className="button-row">
          {active ? (
            <>
              <button
                className="primary"
                disabled={busy}
                onClick={() => act("finish")}
              >
                Finish &amp; evaluate
              </button>
              <button disabled={busy} onClick={() => act("restart")}>
                Restart attempt
              </button>
              <button disabled={busy} onClick={() => act("pause")}>
                Pause
              </button>
            </>
          ) : (
            <>
              <button
                className="primary"
                disabled={busy || !canStart || awaiting}
                onClick={begin}
              >
                {target?.kind === "review" ? "Start review" : "Start attempt"}
              </button>
              {awaiting && (
                <button disabled={busy} onClick={() => act("pause")}>
                  Pause continuation
                </button>
              )}
              {!!flag && !controls && (
                <button
                  aria-pressed={flag.learnt}
                  disabled={busy}
                  onClick={() => act("manual", { chunk, learnt: !flag.learnt })}
                >
                  {flag.learnt ? "Reverse learnt flag" : "Mark as learnt"}
                </button>
              )}
            </>
          )}
          <span className="quiet">
            {active
              ? `MIDI capture · ${clock(capture.duration)}`
              : awaiting
                ? "Next attempt pending"
                : !state.device.connected
                  ? "Connect USB MIDI to record"
                  : flag?.review
                    ? "Previous flag needs review"
                    : ""}
          </span>
        </div>
        {latest && !active && (
          <details className="feedback">
            <summary>
              {latest.passed
                ? "Pitch pass"
                : latest.assisted
                  ? "Assisted take"
                  : latest.aborted
                    ? "Attempt paused"
                    : "Pitch evaluation"}{" "}
              · {latest.errors.filter((e) => e.kind === "missing").length}{" "}
              missing, {latest.errors.filter((e) => e.kind === "extra").length}{" "}
              extra
            </summary>
            <p>{latest.notice}</p>
            {latest.errors.length > 0 && (
              <ul>
                {latest.errors.map((error, index) => (
                  <li key={index}>
                    {error.kind} {error.name}
                    {error.measure !== undefined &&
                      ` · measure ${error.measure}`}
                  </li>
                ))}
              </ul>
            )}
          </details>
        )}
      </footer>
    </main>
  );
}

function Diagnostics({ state }: { state: PhoneState }) {
  return (
    <div className="diagnostics">
      <p>
        {state.capture.events} MIDI messages ·{" "}
        {Object.keys(state.capture.notes).length} keys down
      </p>
      <div className="pedals">
        {Object.entries({
          "64": "Sustain",
          "66": "Sostenuto",
          "67": "Soft",
        }).map(([cc, name]) => (
          <span key={cc}>
            {name} <strong>{state.capture.pedals[cc] ?? 0}</strong>
          </span>
        ))}
      </div>
      <details>
        <summary>Recent MIDI messages</summary>
        <ul>
          {state.capture.recent.slice(-8).map((event, i) => (
            <li key={i}>
              <code>{event.message}</code>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

function TechnicalFeedback({
  report,
  state,
}: {
  report: Technical;
  state: PhoneState;
}) {
  return (
    <>
      <p>
        {state.pieces.find((piece) => piece.id === report.piece)?.title ??
          report.label}
        {report.similarity > 0 &&
          ` · ${Math.round(report.similarity * 100)}% similarity estimate`}
      </p>
      <p>
        {report.notes} notes · {report.velocity ?? "—"} average MIDI attack
        velocity
      </p>
      {report.excerpt < report.notes && (
        <p className="quiet">
          Recognition used {report.excerpt} notes from this take.
        </p>
      )}
      {report.error && (
        <p role="alert" className="warning">
          {report.error}
        </p>
      )}
      {report.recommendation && <p>{report.recommendation}</p>}
      {!!report.differences?.length && (
        <details>
          <summary>Possible pitch discrepancies</summary>
          <p>
            Uncertain alignment against ordered attacks. Ornaments and repeated
            phrases can change the match.
          </p>
          <ul>
            {report.differences.map((item, index) => (
              <li key={index}>
                Measure {item.measure}
                {item.missing.length > 0 &&
                  ` · possible missing MIDI pitches ${item.missing.join(", ")}`}
                {item.extra.length > 0 &&
                  ` · possible extra MIDI pitches ${item.extra.join(", ")}`}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

function Objective({
  initial,
  onSave,
}: {
  initial: string;
  onSave: (text: string) => void;
}) {
  const [text, setText] = useState(initial);
  return (
    <form
      className="phone-card"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(text);
      }}
    >
      <label>
        Practice objective
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={240}
        />
      </label>
      <div>
        <button type="submit" disabled={text === initial}>
          Save objective
        </button>
      </div>
    </form>
  );
}

function Progress({ state, act }: { state: PhoneState; act: Act }) {
  const [progress, setProgress] =
    useState<Record<Hand, { stages: number; flags: Flag[] }>>();
  const [error, setError] = useState("");
  const key = JSON.stringify(state.flags);
  useEffect(() => {
    let alive = true;
    void phone<NonNullable<typeof progress>>("progress")
      .then((data) => {
        if (alive) setProgress(data);
      })
      .catch((error: Error) => {
        if (alive) setError(error.message);
      });
    return () => {
      alive = false;
    };
  }, [state.piece, state.progress.completed, key, state.last_transfer]);
  return (
    <main className="phone-page">
      <h1>Learning progress</h1>
      <PickPiece state={state} act={act} busy={false} />
      <Objective
        key={state.piece}
        initial={state.objective}
        onSave={(text) => act("objective", { text })}
      />
      {error && <p role="alert">{error}</p>}
      {progress &&
        Object.entries(progress).map(([hand, entry]) => (
          <section className="phone-card" key={hand}>
            <h2>{hands[hand as Hand]}</h2>
            <p>
              {entry.stages} automatic stages credited ·{" "}
              {entry.flags.filter((flag) => flag.learnt).length} manual learnt
              flags
            </p>
            <div className="chunk-list">
              {entry.flags.map(
                (flag, index) =>
                  (flag.learnt || flag.review) && (
                    <span key={index}>
                      {state.chunks[index]?.start}–{state.chunks[index]?.end} ·{" "}
                      {flag.learnt ? "Manually learnt" : "Needs review"}
                    </span>
                  ),
              )}
            </div>
          </section>
        ))}
      <section className="phone-card">
        <h2>Transfer progress</h2>
        <Transfer status={state.last_transfer} />
      </section>
    </main>
  );
}

function SettingsPage({
  state,
  act,
  version,
}: {
  state: PhoneState;
  act: Act;
  version: string;
}) {
  const source = state.content.source;
  return (
    <main className="phone-page">
      <h1>Settings</h1>
      <section className="phone-card">
        <h2>USB MIDI</h2>
        <p>{state.device.connected ?? "No MIDI input connected"}</p>
        {state.device.error && <p className="warning">{state.device.error}</p>}
        <div className="button-row">
          {state.device.ports.map((port) => (
            <button key={port} onClick={() => act("device", { port })}>
              {port} · Connect
            </button>
          ))}
        </div>
        {!state.device.ports.length && (
          <p className="quiet">
            Connect the piano’s USB MIDI port to the phone’s USB-C host adapter.
          </p>
        )}
        <button type="button" onClick={() => void phone("notifications")}>
          Allow recording notifications
        </button>
        {state.device.capabilities && (
          <details>
            <summary>Observed MIDI capabilities</summary>
            <dl>
              {Object.entries(state.device.capabilities.support).map(
                ([feature, support]) => (
                  <div key={feature}>
                    <dt>{feature.replaceAll("_", " ")}</dt>
                    <dd>{support}</dd>
                  </div>
                ),
              )}
            </dl>
            <p>
              Controllers{" "}
              {state.device.capabilities.observed_controllers.join(", ") || "—"}
            </p>
          </details>
        )}
      </section>
      <section className="phone-card">
        <h2>Installed study</h2>
        <p>
          {state.notice} · {state.content.revision}
        </p>
        <p>
          Paderewski · {source.pdf_filename} · pages{" "}
          {source.pdf_pages.join("–")}
        </p>
        <p>
          Measures {state.content.coverage.at(0)}–
          {state.content.coverage.at(-1)} · {source.licence}
        </p>
        {state.content.approval && (
          <p>
            Approved {state.content.approval.at.slice(0, 10)} ·{" "}
            {state.content.approval.matched} matched pitches
          </p>
        )}
        <details>
          <summary>Content fingerprints</summary>
          <dl>
            <dt>Source PDF SHA-256</dt>
            <dd>{source.pdf_sha256}</dd>
            <dt>Reference</dt>
            <dd>{state.content.fingerprint}</dd>
            <dt>Bundle</dt>
            <dd>{state.bundle_version}</dd>
          </dl>
        </details>
      </section>
      <section className="phone-card">
        <h2>Temporary recordings</h2>
        <p>
          Current takes and their analysis live in memory. Exit and discard, or
          Android ending the app process, clears them. Learning progress stays
          on this phone.
        </p>
        <p>Chopin Studio {version}</p>
      </section>
      <section className="phone-card">
        <h2>Transfer progress</h2>
        <Transfer status={state.last_transfer} />
      </section>
    </main>
  );
}

function App() {
  const [state, setState] = useState<PhoneState>();
  const [version, setVersion] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [exit, setExit] = useState(false);
  const busyRef = useRef(false);
  useEffect(() => {
    let alive = true;
    let timer: number;
    const visibility = () => {
      if (document.hidden) document.documentElement.classList.add("suspended");
    };
    document.addEventListener("visibilitychange", visibility);
    void phone<string>("app_version")
      .then(setVersion)
      .catch(() => {});
    async function poll() {
      if (!busyRef.current) {
        try {
          const next = await phone<PhoneState>("state");
          if (alive && !busyRef.current) {
            setState(next);
          }
        } catch (error) {
          if (alive) setError(String(error));
        }
      }
      if (alive) timer = window.setTimeout(() => void poll(), 420);
    }
    void poll();
    return () => {
      alive = false;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, []);
  const act: Act = (action, args) => {
    if (busyRef.current) return;
    setError("");
    busyRef.current = true;
    setBusy(true);
    void phone<PhoneState>(action, args)
      .then(setState)
      .catch((error: Error) => setError(error.message))
      .finally(() => {
        busyRef.current = false;
        setBusy(false);
      });
  };
  useLayoutEffect(() => {
    if (state && !document.hidden) {
      document.documentElement.classList.remove("suspended");
    }
  }, [state]);
  const workspace = state?.workspace ?? "home";
  return (
    <div className={`phone-shell ${workspace}`}>
      <header className="app-bar">
        <nav aria-label="Workspaces">
          {pages.map(({ id, name, icon: Icon }) => (
            <button
              key={id}
              type="button"
              aria-current={id === workspace ? "page" : undefined}
              onClick={() => act("workspace", { value: id })}
              disabled={!state || busy}
            >
              <Icon size={17} aria-hidden />
              <span>{name}</span>
            </button>
          ))}
        </nav>
        <button
          type="button"
          aria-label="Exit and discard"
          onClick={() => setExit(true)}
        >
          <X size={19} aria-hidden />
        </button>
      </header>
      {(error || state?.learning_error || state?.capture.error) && (
        <p className="app-error" role="alert">
          {error || state?.learning_error || state?.capture.error}
        </p>
      )}
      {!state && !error && (
        <main className="phone-page">
          <h1>Chopin Studio</h1>
          <p>Opening local workspace…</p>
        </main>
      )}
      {state && workspace === "learning" && (
        <Learning state={state} act={act} busy={busy} />
      )}
      {state && workspace === "home" && (
        <main className="phone-page">
          <div className="home-title">
            <h1>Chopin Studio</h1>
            <Cable aria-hidden size={28} />
          </div>
          <p>
            {state.device.connected ?? "No USB MIDI input connected"} ·{" "}
            {state.capture.active ? "Recording" : "Idle"}
          </p>
          <PickPiece state={state} act={act} busy={busy} />
          <div className="home-actions">
            <button
              className="primary"
              onClick={() => act("workspace", { value: "learning" })}
            >
              Open Learning
            </button>
            <button onClick={() => act("workspace", { value: "practice" })}>
              Open Practice
            </button>
          </div>
          <section className="phone-card">
            <h2>Transfer progress</h2>
            <Transfer status={state.last_transfer} />
          </section>
        </main>
      )}
      {state && workspace === "practice" && (
        <main className="phone-page">
          <h1>Practice</h1>
          <p>
            {state.device.connected ?? "Connect USB MIDI to record"} ·{" "}
            {clock(state.capture.duration || state.practice?.duration || 0)}
          </p>
          <div className="button-row">
            {state.capture.active ? (
              <button
                className="primary"
                disabled={busy}
                onClick={() => act("practice_finish")}
              >
                Stop and analyse
              </button>
            ) : (
              <button
                className="primary"
                disabled={busy || !state.device.connected}
                onClick={() => act("practice_start")}
              >
                Start recording
              </button>
            )}
            <button onClick={() => setExit(true)}>Exit and discard</button>
          </div>
          <Diagnostics state={state} />
          {(state.capture.active ? state.live : state.practice) && (
            <section className="phone-card">
              <h2>{state.capture.active ? "Current match" : "Current take"}</h2>
              <TechnicalFeedback
                report={(state.capture.active ? state.live : state.practice)!}
                state={state}
              />
            </section>
          )}
          {state.practice_takes.length > 1 && (
            <section className="phone-card">
              <h2>Compare current takes</h2>
              <table>
                <thead>
                  <tr>
                    <th>Take</th>
                    <th>Time</th>
                    <th>Notes</th>
                    <th>Mean velocity</th>
                  </tr>
                </thead>
                <tbody>
                  {state.practice_takes.map((take, i) => (
                    <tr key={take.id}>
                      <th>{i === 0 ? "Latest" : "Previous"}</th>
                      <td>{clock(take.duration ?? 0)}</td>
                      <td>{take.notes}</td>
                      <td>{take.velocity ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </main>
      )}
      {state && workspace === "progress" && (
        <Progress state={state} act={act} />
      )}
      {state && workspace === "settings" && (
        <SettingsPage state={state} act={act} version={version} />
      )}
      {exit && (
        <div className="exit-scrim">
          <section
            role="alertdialog"
            aria-labelledby="exit-heading"
            aria-modal
            className="phone-card"
          >
            <h2 id="exit-heading">Exit and discard?</h2>
            <p>
              Current MIDI and analysis will be discarded. Learning progress
              stays on this phone.
            </p>
            <div className="button-row">
              <button onClick={() => setExit(false)}>Stay</button>
              <button className="primary" onClick={() => void phone("exit")}>
                Exit and discard
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
