import {
  BookOpen,
  ChartNoAxesCombined,
  ChevronRight,
  Circle,
  Eye,
  GraduationCap,
  History,
  LockKeyhole,
  Maximize,
  Minimize,
  Piano,
  Power,
  Settings as SettingsIcon,
  Sprout,
  Square,
  X,
} from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Learning } from "./Learning";
import { ProgressHistory, type ProgressLocation } from "./ProgressHistory";
import {
  PassagePractice,
  SelfRecall,
  type RecallTarget,
} from "./progress/PassagePractice";
import type { PracticeTarget } from "./types/progress";
import type { CopyReview } from "./digitization/DigitalCopies";
import { DigitalStudio } from "./digitization/DigitalStudio";
import { TouchButton } from "./TouchButton";
import { VoiceControl } from "./VoiceControl";
import {
  api,
  clock,
  json,
  upload,
  type Piece,
  type Session,
  type Settings,
  type Volume,
} from "./api";
import { AppDialogs } from "./dialogs/AppDialogs";
import { AnalysisPage } from "./pages/AnalysisPage";
import { LibraryPage } from "./pages/LibraryPage";
import { PracticePage } from "./pages/PracticePage";
import { ScoreCertificationPage } from "./pages/ScoreCertificationPage";
import type { LessonChoice } from "./learning/types";
import { SessionsPage } from "./pages/SessionsPage";
import { preloadScore } from "./pdfCache";
import { resolveVoiceCommand } from "./voiceCommands";

import type { LibraryView, SessionSummary, Status } from "./appTypes";
import { useAppStatus } from "./hooks/useAppStatus";
import { learnt } from "./libraryFilters";
import { usage } from "./usage/bridge";
import type { Panel } from "./usage/model";
const defaults: Settings = {
  preferred_device: "",
  pedal_enabled: false,
  swipe: true,
  pinch: true,
  double_tap: true,
  tap_overlay: false,
  auto_hide: false,
};
const nav = [
  { name: "Practice", icon: Piano },
  { name: "Learning", icon: GraduationCap },
  { name: "Library", icon: BookOpen },
  { name: "Sessions", icon: History },
  { name: "Analysis", icon: ChartNoAxesCombined },
  { name: "Progress", icon: Sprout },
];
export function App() {
  const [progressLocation, setProgressLocation] = useState<ProgressLocation>(
    {},
  );
  const [passageTarget, setPassageTarget] = useState<PracticeTarget | null>(
    null,
  );
  const [recallTarget, setRecallTarget] = useState<RecallTarget | null>(null);
  const [recallRevealed, setRecallRevealed] = useState(false);
  const [requestedPage, setRequestedPage] = useState<number>();
  const [targetSession, setTargetSession] = useState<string | null>(null);
  const [progressScore, setProgressScore] = useState<{
    piece: Piece;
    review?: CopyReview;
    measure: number;
  } | null>(null);
  const [sessionGroup, setSessionGroup] = useState<string | null>(null);
  const [cleanupOpen, setCleanupOpen] = useState(false);
  const [recordMidi, setRecordMidi] = useState(true);
  const [recordMicrophone, setRecordMicrophone] = useState(true);
  const [microphoneDevice, setMicrophoneDevice] = useState("default");
  const [libraryView, setLibraryView] = useState<LibraryView>("scores");
  const [recordingPiece, setRecordingPiece] = useState<string | null>(null);
  const [libraryPiece, setLibraryPiece] = useState<Piece | null>(null);
  const [lessons, setLessons] = useState<LessonChoice[]>([]);
  const [certification, setCertification] = useState<{
    pieceId: string;
    back: string;
  } | null>(null);
  const [reviewSegment, setReviewSegment] = useState<string | null>(null);
  const [reviewAnalysis, setReviewAnalysis] = useState<string>();
  const [learningPieceId, setLearningPieceId] = useState(
    localStorage.getItem("chopin-learning-piece") || "e25-1",
  );
  const [learningRule, setLearningRule] = useState<{
    pieceId: string;
    noteId: string;
    correction: boolean;
  } | null>(null);
  const [libraryReady, setLibraryReady] = useState(false);
  const [tab, setTabState] = useState("Practice"),
    [pieces, setPieces] = useState<Piece[]>([]),
    [volumes, setVolumes] = useState<Volume[]>([]),
    [sessions, setSessions] = useState<Session[]>([]),
    [pieceId, setPieceId] = useState<string | null>();
  const [scoreFullscreenHost, setScoreFullscreenHost] =
    useState<HTMLElement | null>(null);
  const [settings, setSettings] = useState<Settings>(defaults),
    [modal, setModal] = useState<
      "settings" | "stop" | "edit" | "shutdown" | null
    >(null),
    [service, setService] = useState<"running" | "stopping" | "stopped">(
      "running",
    ),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  const [search, setSearch] = useState(""),
    [edit, setEdit] = useState<Piece | null>(null),
    [selectedSession, setSelectedSession] = useState<Session | null>(null),
    [summary, setSummary] = useState<SessionSummary | null>(null),
    [full, setFull] = useState(false),
    [hidden, setHidden] = useState(false),
    [command, setCommand] = useState<{
      actions?: { action: string }[];
      id: number;
      action: string;
      page?: number;
      piece_id?: string;
    } | null>(null);
  const [automaticCommand, setAutomaticCommand] = useState<{
    id: number;
    action: string;
    page?: number;
    piece_id?: string;
  } | null>(null);
  const commandAfter = useRef(0),
    midiImport = useRef<HTMLInputElement>(null),
    pdfImport = useRef<HTMLInputElement>(null),
    importVolume = useRef("");
  const piece = pieces.find((p) => p.id === pieceId) || null,
    volume = volumes.find((v) => v.id === piece?.volume_id);
  useEffect(() => {
    if (volume?.filename)
      void preloadScore(volume.id, volume.filename).catch(() => {});
  }, [volume?.id, volume?.filename]);
  const fail = (e: unknown) =>
    setError(e instanceof Error ? e.message : String(e));
  const setTab = (next: string) => {
    if (next === "Sessions") setCleanupOpen(false);
    if (tab === "Learning" && next !== "Learning") {
      void api(`/learning/${learningPieceId}/pause`, { method: "POST" })
        .then(() => setTabState(next))
        .catch(fail);
    } else setTabState(next);
  };
  const openCertification = (pieceId: string) => {
    setCertification({
      pieceId,
      back:
        tab === "Score certification"
          ? (certification?.back ?? "Library")
          : tab,
    });
    setHidden(false);
    setTab("Score certification");
  };
  const showScoreLibrary = () => {
    setLibraryView("scores");
    setLibraryPiece(null);
    setTab("Library");
  };
  const certificationPiece = pieces.find(
    (item) => item.id === certification?.pieceId,
  );
  const refresh = async () => {
    await Promise.all([
      api<{ pieces: Piece[]; volumes: Volume[] }>("/library")
        .then(({ pieces, volumes }) => {
          setPieces(pieces);
          setVolumes(volumes);
        })
        .finally(() => setLibraryReady(true)),
      api<Session[]>("/sessions").then(setSessions),
    ]);
  };
  const { status, setStatus } = useAppStatus(
    service,
    setService,
    setError,
    refresh,
    fail,
  );
  useEffect(() => {
    if (pieceId !== undefined || !libraryReady || !status) return;
    if (status.active) {
      if (status.context_piece_id !== undefined)
        setPieceId(status.context_piece_id);
      return;
    }
    const candidates = pieces.filter(learnt);
    const selected = candidates[Math.floor(Math.random() * candidates.length)];
    const previous = localStorage.getItem("chopin-piece");
    setPieceId(
      selected?.id ?? pieces.find((p) => p.id === previous)?.id ?? null,
    );
  }, [libraryReady, pieceId, pieces, status]);
  useEffect(() => {
    if (service !== "running") return;
    void Promise.all([
      refresh(),
      api<Settings>("/settings").then(setSettings),
      api<{ pieces: LessonChoice[] }>("/learning").then((catalogue) =>
        setLessons(catalogue.pieces),
      ),
    ]).catch(fail);
  }, [service]);
  useEffect(() => {
    if (tab === "Library")
      void api<{ pieces: LessonChoice[] }>("/learning")
        .then((c) => setLessons(c.pieces))
        .catch(fail);
  }, [tab, pieces]);
  useEffect(() => {
    if (service !== "stopping") return;
    let live = true;
    const id = setInterval(() => {
      fetch("/api/status", { signal: AbortSignal.timeout(2000) })
        .then((response) => {
          if (!response.ok && live)
            setError(
              "Could not verify shutdown. Relaunch Chopin Studio to check the service.",
            );
        })
        .catch((e: unknown) => {
          if (!live) return;
          if (e instanceof DOMException && e.name === "TimeoutError") {
            setError(
              "The service is taking longer to stop. Please wait before closing this window.",
            );
          } else {
            setError("");
            setService("stopped");
          }
        });
    }, 700);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, [service]);
  useEffect(() => {
    if (
      service === "stopped" &&
      new URLSearchParams(window.location.search).get("desktop") === "1"
    ) {
      window.close();
    }
  }, [service]);
  useEffect(() => {
    if (service !== "running") return;
    const id = setInterval(() => {
      api<{ id: number; action: string }[]>(
        `/page-commands?after=${commandAfter.current}`,
      )
        .then((commands) => {
          const actions = commands.filter(
            (c) => c.action !== "toggle_controls",
          );
          for (const c of commands) {
            commandAfter.current = c.id;
            if (c.action === "toggle_controls") setHidden((x) => !x);
          }
          if (actions.length)
            setCommand({
              id: actions[actions.length - 1].id,
              action: "batch",
              actions,
            });
        })
        .catch(() => {});
    }, 180);
    return () => clearInterval(id);
  }, [service]);
  useEffect(() => {
    const handler = () => {
      setFull(document.fullscreenElement === document.documentElement);
      if (
        !document.fullscreenElement ||
        document.fullscreenElement === document.documentElement
      )
        setHidden(false);
    };
    document.addEventListener("fullscreenchange", handler);
    return () => document.removeEventListener("fullscreenchange", handler);
  }, []);
  useEffect(() => {
    if (
      settings.auto_hide &&
      status?.active &&
      !status.certification_piece_id &&
      tab === "Practice" &&
      !full &&
      !scoreFullscreenHost
    ) {
      const id = setTimeout(() => setHidden(true), 10000);
      return () => clearTimeout(id);
    }
  }, [
    settings.auto_hide,
    status?.active,
    status?.certification_piece_id,
    tab,
    full,
    scoreFullscreenHost,
  ]);
  useEffect(() => {
    if (service !== "running") return;
    const handler = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "r" && e.ctrlKey && !e.repeat) {
        e.preventDefault();
        if (status?.certification_piece_id) {
          if (tab !== "Score certification")
            openCertification(status.certification_piece_id);
        } else if (status?.active) setModal("stop");
        else if (tab !== "Score certification") void record();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [status?.active, status?.certification_piece_id, service, tab, pieceId]);
  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    if (!hidden || tab !== "Practice") return;
    const bar = document.querySelector<HTMLDivElement>(".floating-status");
    if (!bar) return;
    const reserve = () =>
      document.documentElement.style.setProperty(
        "--practice-controls-space",
        `${Math.ceil(bar.getBoundingClientRect().height) + 40}px`,
      );
    const observer = new ResizeObserver(reserve);
    observer.observe(bar);
    reserve();
    return () => {
      observer.disconnect();
      document.documentElement.style.removeProperty(
        "--practice-controls-space",
      );
    };
  }, [hidden, tab]);
  const record = async (microphoneOverride = recordMicrophone) => {
    if (pieceId === undefined) return;
    usage({ kind: "record-start" });
    await run(async () => {
      try {
        await api(
          "/live/context",
          json("PUT", { piece_id: piece?.id || null }),
        );
        await api(
          "/record/start",
          json("POST", {
            midi_enabled: recordMidi,
            microphone_enabled: microphoneOverride,
            microphone_device: microphoneDevice,
          }),
        );
      } catch (error) {
        usage({ kind: "record-cancel" });
        throw error;
      }
      setStatus(await api<Status>("/status"));
      setNotice(
        "Recording started. Everything received is saved, even if you close this window.",
      );
    });
  };
  const stop = () =>
    run(async () => {
      const result = await api<{ id: string }>("/record/stop", {
        method: "POST",
      });
      setModal(null);
      setHidden(false);
      setStatus(await api<Status>("/status"));
      await refresh();
      const list = await api<Session[]>("/sessions");
      setSelectedSession(list.find((s) => s.id === result.id) || null);
      setSummary(null);
      if (passageTarget) {
        setTargetSession(result.id);
        setTab("Practice");
      } else setTab("Sessions");
      usage({
        kind: "finish",
        task: "save-recording",
        destination: passageTarget ? "practice-passage" : "session-details",
      });
      setNotice(
        list.find((s) => s.id === result.id)?.status === "incomplete"
          ? "Session saved with capture issues. Review the recording error and retained files."
          : "Session saved. Review Audio cleanup before shutting down: flagged audio, including partial attempts, is removed at application shutdown. Uncertain audio stays for review. Use Keep this audio to protect a take. MIDI is preserved.",
      );
    });
  const shutdown = () =>
    run(async () => {
      await api("/shutdown", {
        method: "POST",
        headers: { "X-Chopin-Shutdown": "1" },
      });
      setModal(null);
      setHidden(false);
      setService("stopping");
    });
  const scoreOpened = useRef(false);
  const choose = (p: Piece, track = true) => {
    if (p.id !== pieceId) {
      setPassageTarget(null);
      setRecallTarget(null);
      setRequestedPage(undefined);
      setTargetSession(null);
    }
    setPieceId(p.id);
    localStorage.setItem("chopin-piece", p.id);
    setTab("Practice");
    setHidden(false);
    if (import.meta.env.MODE === "usage-study" && track) {
      if (tab === "Practice")
        usage({
          kind: "finish",
          task: "open-practice-score",
          destination: "practice",
        });
      else scoreOpened.current = true;
    }
  };
  const changeAutoTurns = async (enabled: boolean) => {
    const next = {
      ...settings,
      live_auto_turn: enabled,
      live_enabled: enabled || settings.live_enabled,
    };
    await api("/settings", json("PUT", next));
    setSettings(next);
  };
  const clearScore = () => {
    setPassageTarget(null);
    setRecallTarget(null);
    setRequestedPage(undefined);
    setTargetSession(null);
    setPieceId(null);
    localStorage.removeItem("chopin-piece");
    setAutomaticCommand(null);
    setCommand(null);
  };
  const inspect = async (
    s: Session,
    target = "Sessions",
    segmentId: string | null = null,
    analysisId?: string,
  ) => {
    setReviewSegment(segmentId);
    setReviewAnalysis(analysisId);
    setSelectedSession(s);
    setSummary(null);
    setTab(target);
    await run(async () =>
      setSummary(await api<SessionSummary>(`/sessions/${s.id}/summary`)),
    );
  };
  useEffect(() => {
    if (!status?.active || status.certification_piece_id || tab === "Learning")
      return;
    const target = passageTarget?.piece_id === pieceId ? passageTarget : null;
    // The recorder owns the timestamp. Browsing away from Practice keeps its
    // selected context until the piece or passage changes.
    void api("/progress/context", json("PUT", target)).catch(fail);
  }, [status?.active, status?.certification_piece_id, passageTarget, pieceId]);

  function openPracticeRange(id: string, first: number) {
    const selected = pieces.find((p) => p.id === id);
    if (!selected) return;
    choose(selected, false);
    setRequestedPage(undefined);
    void api<{ measure: number; pdf_page: number }[]>(`/pieces/${id}/pages`)
      .then((mapping) => {
        const match = [...mapping]
          .sort((a, b) => b.measure - a.measure)
          .find((row) => row.measure <= first);
        if (match) setRequestedPage(match.pdf_page);
      })
      .catch(fail);
  }

  function progressForPiece(id: string) {
    setProgressLocation({ pieceId: id });
    setTab("Progress");
  }

  function openProgressAnalysis(
    sessionId: string,
    segmentId: string,
    analysisId?: string,
  ) {
    const session = sessions.find((row) => row.id === sessionId);
    if (session) void inspect(session, "Analysis", segmentId, analysisId);
  }
  const fullscreen = () => {
    if (document.fullscreenElement) void document.exitFullscreen().catch(fail);
    else
      void document.documentElement
        .requestFullscreen()
        .then(() => setHidden(false))
        .catch(() =>
          setError(
            "Fullscreen is unavailable in this browser. Use its installed-app mode or maximise the window.",
          ),
        );
  };
  const saveSettings = () =>
    run(async () => {
      await api("/settings", json("PUT", settings));
      setModal(null);
      setNotice("Settings saved locally.");
    });
  const openEdit = (p: Piece) => {
    setEdit({ ...p });
    setModal("edit");
  };
  const practiceSessions = sessions.filter((s) => s.source !== "learning");
  const analysisSession =
    selectedSession?.source !== "learning" ? selectedSession : null;

  useLayoutEffect(() => {
    if (import.meta.env.MODE !== "usage-study") return;
    const workspace: Panel = (() => {
      switch (tab) {
        case "Practice":
          return recallTarget
            ? "practice-recall"
            : passageTarget
              ? "practice-passage"
              : "practice";
        case "Learning":
          return "learning";
        case "Library":
          return libraryPiece && libraryView === "scores"
            ? "library-details"
            : `library-${libraryView}`;
        case "Sessions":
          return cleanupOpen
            ? "audio-cleanup"
            : selectedSession
              ? "session-details"
              : "sessions";
        case "Analysis":
          return analysisSession ? "take-analysis" : "analysis";
        case "Score certification":
          return "certification";
        case "Reference evidence":
          return "reference";
        default:
          return progressLocation.problemId
            ? "problem-progress"
            : progressLocation.pieceId
              ? "piece-progress"
              : "progress";
      }
    })();
    usage({
      kind: "panel",
      panel: service === "running" ? (modal ?? workspace) : null,
    });
  }, [
    tab,
    modal,
    service,
    recallTarget,
    passageTarget,
    libraryPiece,
    libraryView,
    cleanupOpen,
    selectedSession,
    analysisSession,
    progressLocation,
  ]);

  useLayoutEffect(() => {
    if (import.meta.env.MODE !== "usage-study") return;
    if (tab === "Learning") usage({ kind: "finish", task: "open-learning" });
    if (tab === "Practice" && scoreOpened.current) {
      scoreOpened.current = false;
      usage({ kind: "finish", task: "open-practice-score" });
    }
  }, [tab]);

  const analysisId = tab === "Analysis" ? analysisSession?.id : null;
  useLayoutEffect(() => {
    if (analysisId) usage({ kind: "finish", task: "open-take-analysis" });
  }, [analysisId]);

  if (service !== "running")
    return (
      <main className="shutdown-screen">
        <Power size={36} />
        <h1>
          {service === "stopped"
            ? "Chopin Studio is shut down"
            : "Shutting down Chopin Studio…"}
        </h1>
        <p>
          Your recording has been saved.{" "}
          {service === "stopped"
            ? "You can close this window."
            : "Waiting for the local service to stop."}
        </p>
        <p>To start again, click the Chopin Studio application icon.</p>
        {error && <p role="alert">{error}</p>}
      </main>
    );
  return (
    <div
      className={`app ${hidden && tab === "Practice" ? "distraction-free" : ""}`}
    >
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-symbol">♮</div>
          <div>
            Chopin<span>STUDIO</span>
          </div>
        </div>
        <div className="sidebar-label">YOUR PRACTICE SPACE</div>
        <nav>
          {nav.map(({ name, icon: Icon }) => (
            <TouchButton
              key={name}
              data-usage-action={`nav-${name.toLowerCase()}`}
              className={tab === name ? "active" : ""}
              onClick={() => {
                setTab(name);
                setHidden(false);
              }}
            >
              <Icon size={21} />
              <span>{name}</span>
              {tab === name && <i />}
            </TouchButton>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="local-note">
            <LockKeyhole size={15} />
            <span>Local. Private. Yours.</span>
          </div>
          <TouchButton
            data-usage-action="settings"
            onClick={() => setModal("settings")}
          >
            <SettingsIcon size={20} />
            Settings & devices
          </TouchButton>
          <div className="app-brand">
            CHOPIN STUDIO <span>LOCAL EDITION</span>
          </div>
        </div>
      </aside>
      <VoiceControl
        onCommand={(text) => {
          const result = resolveVoiceCommand(text, pieces);
          if (!result.piece) return result.message;
          choose(result.piece);
          return `Opened ${result.piece.title} Op. ${result.piece.opus}.`;
        }}
      />
      <main>
        <header className="topbar">
          <div className="breadcrumb">
            Your studio <ChevronRight size={14} />
            <span>{tab}</span>
          </div>
          <div className="top-actions">
            <TouchButton
              className={`connection ${status?.connected ? "connected" : ""}`}
              data-usage-action="settings"
              onClick={() => setModal("settings")}
            >
              <span className="dot" />
              {status?.connected
                ? "Piano connected"
                : status?.simulation
                  ? "Simulated input"
                  : "No piano connected"}
            </TouchButton>
            <TouchButton
              className="icon-button"
              aria-label="Shut down Chopin Studio"
              title="Shut down Chopin Studio"
              disabled={busy || !status}
              onClick={() => setModal("shutdown")}
            >
              <Power size={19} />
            </TouchButton>
            <TouchButton
              className="icon-button"
              aria-label={full ? "Exit app fullscreen" : "Enter app fullscreen"}
              title="Expand the entire application to fullscreen"
              onClick={fullscreen}
            >
              {full ? <Minimize size={19} /> : <Maximize size={19} />}
              {full ? "Exit app fullscreen" : "App fullscreen"}
            </TouchButton>
          </div>
        </header>
        {error && (
          <div className="banner error" role="alert">
            <span>{error}</span>
            <TouchButton
              aria-label="Dismiss error"
              onClick={() => setError("")}
            >
              <X size={18} />
            </TouchButton>
          </div>
        )}
        {notice && !hidden && (
          <div className="banner" role="status">
            <span>{notice}</span>
            <TouchButton
              aria-label="Dismiss notification"
              onClick={() => setNotice("")}
            >
              <X size={18} />
            </TouchButton>
          </div>
        )}
        {status?.error && (
          <div className="banner error" role="alert">
            {status.error}
          </div>
        )}
        {status?.active &&
          status.certification_piece_id &&
          (tab !== "Score certification" ||
            certification?.pieceId !== status.certification_piece_id) && (
            <div className="recording-ribbon">
              <span className="record-dot" />
              Score certification recording · {clock(status.duration)}
              <TouchButton
                onClick={() =>
                  openCertification(status.certification_piece_id!)
                }
              >
                Return to score certification
              </TouchButton>
            </div>
          )}
        {status?.active &&
          !status.certification_piece_id &&
          tab !== "Practice" &&
          tab !== "Learning" && (
            <div className="recording-ribbon">
              <span className="record-dot" />
              Recording · {clock(status.duration)}
              <TouchButton
                onClick={() => {
                  setTab("Practice");
                  setHidden(false);
                }}
              >
                Return to practice
              </TouchButton>
              <TouchButton
                data-usage-action="stop"
                onClick={() => setModal("stop")}
              >
                Stop session
              </TouchButton>
            </div>
          )}
        {tab === "Practice" ? (
          <PracticePage
            piece={piece}
            pieceId={pieceId}
            setTab={setTab}
            hidden={hidden}
            scoreFullscreenHost={scoreFullscreenHost}
            pieces={pieces}
            settings={settings}
            setSettings={setSettings}
            choose={choose}
            setAutomaticCommand={setAutomaticCommand}
            fail={fail}
            status={status}
            recordMidi={recordMidi}
            busy={busy}
            setRecordMidi={setRecordMidi}
            recordMicrophone={recordMicrophone}
            setRecordMicrophone={setRecordMicrophone}
            microphoneDevice={microphoneDevice}
            setMicrophoneDevice={setMicrophoneDevice}
            record={record}
            changeAutoTurns={changeAutoTurns}
            setScoreFullscreenHost={setScoreFullscreenHost}
            setModal={(next) => {
              if (next === "stop" && status?.certification_piece_id)
                openCertification(status.certification_piece_id);
              else setModal(next);
            }}
            clearScore={clearScore}
            automaticCommand={automaticCommand}
            volume={volume}
            command={command}
            setHidden={setHidden}
            requestedPage={requestedPage}
            scoreConcealed={!!recallTarget && !recallRevealed}
            passageControls={
              recallTarget ? (
                <SelfRecall
                  key={recallTarget.pieceId}
                  target={recallTarget}
                  revealed={recallRevealed}
                  reveal={setRecallRevealed}
                  close={() => setRecallTarget(null)}
                  fail={fail}
                />
              ) : passageTarget ? (
                <PassagePractice
                  key={passageTarget.problem_id || passageTarget.piece_id}
                  target={passageTarget}
                  lastSession={targetSession}
                  inspect={openProgressAnalysis}
                  update={(value) => {
                    setPassageTarget(value);
                    if (value)
                      openPracticeRange(value.piece_id, value.first_measure);
                    else setRequestedPage(undefined);
                  }}
                />
              ) : null
            }
          />
        ) : tab === "Score certification" && certificationPiece ? (
          <ScoreCertificationPage
            key={certificationPiece.id}
            piece={certificationPiece}
            volumes={volumes}
            settings={settings}
            recording={status?.active ?? null}
            recordingCertificationPiece={status?.certification_piece_id ?? null}
            saving={!!status?.saving}
            onBack={() => setTab(certification?.back ?? "Library")}
            onLibrary={showScoreLibrary}
          />
        ) : tab === "Reference evidence" && progressScore ? (
          <DigitalStudio
            piece={progressScore.piece}
            volumes={volumes}
            initialReview={progressScore.review}
            initialMeasure={progressScore.measure}
            backLabel="Back to Progress"
            back={() => setTab("Progress")}
            openRule={(noteId, correction) =>
              void run(async () => {
                await api(
                  "/learning/selection",
                  json("POST", { piece_id: progressScore.piece.id }),
                );
                setLearningPieceId(progressScore.piece.id);
                setLearningRule({
                  pieceId: progressScore.piece.id,
                  noteId,
                  correction,
                });
                setTab("Learning");
              })
            }
            fail={fail}
          />
        ) : tab === "Learning" ? (
          <Learning
            onPieceChange={setLearningPieceId}
            ruleFocus={learningRule}
            pieces={pieces}
            volumes={volumes}
            settings={settings}
            onError={fail}
            onLibrary={showScoreLibrary}
            onProgress={progressForPiece}
          />
        ) : tab === "Library" ? (
          <LibraryPage
            libraryView={libraryView}
            setLibraryView={setLibraryView}
            pieces={pieces}
            recordingPiece={recordingPiece}
            setRecordingPiece={setRecordingPiece}
            setLibraryPiece={setLibraryPiece}
            setCleanupOpen={setCleanupOpen}
            inspect={inspect}
            libraryPiece={libraryPiece}
            setReviewSegment={setReviewSegment}
            search={search}
            setSearch={setSearch}
            volumes={volumes}
            run={run}
            refresh={refresh}
            choose={choose}
            openEdit={openEdit}
            onProgress={progressForPiece}
            learningPieceIds={lessons
              .filter(
                (lesson) =>
                  lesson.reviewed_lesson ?? lesson.certification_available,
              )
              .map((lesson) => lesson.piece_id)}
            certificationPieceIds={lessons
              .filter((lesson) => lesson.certification_available)
              .map((lesson) => lesson.piece_id)}
            onCertification={openCertification}
            onLearningRule={(piece, noteId, correction) =>
              void run(async () => {
                await api(
                  "/learning/selection",
                  json("POST", { piece_id: piece }),
                );
                setLearningPieceId(piece);
                setLearningRule({ pieceId: piece, noteId, correction });
                setTab("Learning");
              })
            }
            busy={busy}
            setLearningPieceId={setLearningPieceId}
            setTab={setTab}
            importVolume={importVolume}
            pdfImport={pdfImport}
            fail={fail}
          />
        ) : tab === "Sessions" ? (
          <SessionsPage
            midiImport={midiImport}
            setCleanupOpen={setCleanupOpen}
            cleanupOpen={cleanupOpen}
            fail={fail}
            refresh={refresh}
            inspect={inspect}
            selectedSession={selectedSession}
            libraryView={libraryView}
            setTab={setTab}
            libraryPiece={libraryPiece}
            setSelectedSession={setSelectedSession}
            setSummary={setSummary}
            sessionGroup={sessionGroup}
            summary={summary}
            busy={busy}
            status={status}
            setReviewSegment={setReviewSegment}
            setNotice={setNotice}
            pieces={pieces}
            reviewSegment={reviewSegment}
            run={run}
            sessions={sessions}
            setSessionGroup={setSessionGroup}
          />
        ) : tab === "Analysis" ? (
          <AnalysisPage
            fail={fail}
            analysisSession={analysisSession}
            sessions={sessions}
            inspect={inspect}
            setSelectedSession={setSelectedSession}
            setReviewSegment={setReviewSegment}
            practiceSessions={practiceSessions}
            setCleanupOpen={setCleanupOpen}
            setTab={setTab}
            busy={busy}
            pieces={pieces}
            reviewSegment={reviewSegment}
            reviewAnalysis={reviewAnalysis}
          />
        ) : (
          <ProgressHistory
            onError={fail}
            location={progressLocation}
            navigate={setProgressLocation}
            links={{
              practise: (target) => {
                openPracticeRange(target.piece_id, target.first_measure);
                setPassageTarget(target);
                setRecallTarget(null);
                setTargetSession(null);
              },
              recall: (id, range) => {
                openPracticeRange(id, range?.[0] ?? 0);
                setPassageTarget(null);
                setRecallRevealed(false);
                setRecallTarget({ pieceId: id, range });
              },
              canLearn: (id) => lessons.some((item) => item.piece_id === id),
              learning: (id) =>
                void run(async () => {
                  await api(
                    "/learning/selection",
                    json("POST", { piece_id: id }),
                  );
                  setLearningPieceId(id);
                  setTab("Learning");
                }),
              analysis: openProgressAnalysis,
              reference: (id, referenceId, measure) =>
                void run(async () => {
                  const selected = pieces.find((p) => p.id === id);
                  if (!selected) return;
                  let review: CopyReview | undefined;
                  if (referenceId) {
                    try {
                      review = await api<CopyReview>(
                        `/digital-studio/copies/${encodeURIComponent(referenceId)}`,
                        { method: "POST" },
                      );
                    } catch {
                      setNotice(
                        "The original review could not be opened. Choose an available copy in Digital Score Studio.",
                      );
                    }
                  }
                  setProgressScore({ piece: selected, review, measure });
                  setTab("Reference evidence");
                }),
            }}
          />
        )}
      </main>
      {hidden && tab === "Practice" && (
        <div className="floating-status">
          <span className={status?.active ? "record-dot" : "ready-dot"} />
          {status?.active
            ? `Recording ${clock(status.duration)}`
            : "Practice mode"}
          <TouchButton
            data-usage-action="show-controls"
            onClick={() => setHidden(false)}
          >
            <Eye size={18} />
            Show controls
          </TouchButton>
          {!status?.active && (
            <TouchButton
              disabled={
                busy ||
                pieceId === undefined ||
                !status ||
                status.saving ||
                (!recordMidi && !recordMicrophone)
              }
              data-usage-action="record"
              onClick={() => void record()}
            >
              <Circle size={16} fill="currentColor" />
              Record session
            </TouchButton>
          )}
          {status?.active && (
            <TouchButton
              data-usage-action="stop"
              aria-label="Stop session"
              onClick={() => {
                if (status.certification_piece_id)
                  openCertification(status.certification_piece_id);
                else setModal("stop");
              }}
            >
              <Square size={16} />
              Stop
            </TouchButton>
          )}
          <TouchButton
            onClick={() => setCommand({ id: Date.now(), action: "toggle_two" })}
          >
            One / two pages
          </TouchButton>
          {piece && (
            <TouchButton data-usage-action="clear-score" onClick={clearScore}>
              <X size={18} />
              Clear score
            </TouchButton>
          )}
          <TouchButton
            data-usage-action="settings"
            onClick={() => setModal("settings")}
          >
            Options
          </TouchButton>
          {full && (
            <TouchButton aria-label="Exit app fullscreen" onClick={fullscreen}>
              <Minimize size={18} />
            </TouchButton>
          )}
        </div>
      )}
      <input
        hidden
        ref={midiImport}
        type="file"
        accept=".mid,.midi,.csv"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f)
            void run(async () => {
              await upload("/import/midi", f);
              await refresh();
              setNotice(
                "Imported successfully. The original file is preserved.",
              );
              setTab("Sessions");
              setSelectedSession(null);
            });
          e.target.value = "";
        }}
      />
      <input
        hidden
        ref={pdfImport}
        type="file"
        accept=".pdf"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f)
            void run(async () => {
              await upload(`/volumes/${importVolume.current}/pdf`, f);
              await refresh();
              setNotice(
                "PDF imported. Set the piece page ranges using its edit button.",
              );
            });
          e.target.value = "";
        }}
      />
      {modal && (
        <AppDialogs
          scoreFullscreenHost={scoreFullscreenHost}
          modal={modal}
          busy={busy}
          setModal={setModal}
          error={error}
          shutdown={shutdown}
          stop={stop}
          edit={edit}
          run={run}
          refresh={refresh}
          setEdit={setEdit}
          pieces={pieces}
          volumes={volumes}
          settings={settings}
          setSettings={setSettings}
          status={status}
          midiImport={midiImport}
          sessions={sessions}
          saveSettings={saveSettings}
        />
      )}
      {busy && (
        <div className="busy-indicator" role="status">
          Working…
        </div>
      )}
    </div>
  );
}
