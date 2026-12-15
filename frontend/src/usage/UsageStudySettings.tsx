import { useEffect, useState, useSyncExternalStore } from "react";
import { TouchButton } from "../TouchButton";
import {
  clearHistory,
  getPreference,
  getReport,
  loadPreference,
  setEnabled,
  subscribe,
} from "./client";
import { actions, panels, tasks, type Report, type Totals } from "./model";

function duration(ms: number) {
  if (ms < 1_000) return "< 1 s";
  const seconds = Math.round(ms / 1_000);
  const minutes = Math.floor(seconds / 60);
  if (minutes < 1) return `${seconds} s`;
  if (minutes < 60) return `${minutes} min ${seconds % 60} s`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

function Ranking<Key extends string>({
  title,
  totals,
  labels,
  format,
}: {
  title: string;
  totals: Totals<Key>;
  labels: Record<Key, string>;
  format: (value: number) => string | number;
}) {
  const entries = (Object.entries(totals) as [Key, number][]).sort(
    (a, b) => b[1] - a[1],
  );
  return (
    <details open>
      <summary>{title}</summary>
      {entries.length ? (
        <ol>
          {entries.map(([key, value]) => (
            <li key={key}>
              {labels[key]} · {format(value)}
            </li>
          ))}
        </ol>
      ) : (
        <p>No measurements yet.</p>
      )}
    </details>
  );
}

export default function UsageStudySettings() {
  const preference = useSyncExternalStore(subscribe, getPreference);
  const [report, setReport] = useState<Report>();
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState("");

  const refresh = async (change?: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      if (change) await change();
      else await loadPreference();
      setReport(await getReport());
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Could not open the local usage study.",
      );
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    void refresh();
  }, []);

  return (
    <section
      className="settings-section"
      aria-label="Local usage study"
      data-usage-exclude
    >
      <h3>Local usage study</h3>
      <p role="status">
        {preference
          ? preference.enabled
            ? "Collecting on this device"
            : "Collection off"
          : "Checking collection status…"}
      </p>
      <p className="muted">
        The analytical build stores counts, foreground times and completed paths
        on this device.
      </p>
      <div className="button-row">
        <TouchButton
          disabled={busy || !preference}
          onClick={() => void refresh(() => setEnabled(!preference?.enabled))}
        >
          {preference?.enabled ? "Pause collection" : "Enable collection"}
        </TouchButton>
        <TouchButton disabled={busy} onClick={() => void refresh()}>
          Refresh report
        </TouchButton>
        <TouchButton
          disabled={busy || !preference?.generation}
          onClick={() => setConfirm(true)}
        >
          Clear history
        </TouchButton>
      </div>
      {confirm && (
        <div className="info-box">
          <p>
            Clear all control counts, panel times and completed paths from this
            device?
          </p>
          <div className="button-row">
            <TouchButton disabled={busy} onClick={() => setConfirm(false)}>
              Cancel
            </TouchButton>
            <TouchButton
              disabled={busy}
              onClick={() =>
                void refresh(async () => {
                  await clearHistory();
                  setConfirm(false);
                })
              }
            >
              Clear usage history
            </TouchButton>
          </div>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {report && (
        <>
          <Ranking
            title="Control activations"
            totals={report.actions}
            labels={actions}
            format={(count) => count}
          />
          <Ranking
            title="Foreground time by panel"
            totals={report.panels}
            labels={panels}
            format={duration}
          />
          <details open>
            <summary>Completed tasks</summary>
            <p className="muted">
              Medians and common paths from the most recent 500 completions.
            </p>
            {Object.keys(report.tasks).length ? (
              <ul>
                {Object.entries(report.tasks).map(([id, task]) => (
                  <li key={id}>
                    <strong>{tasks[id as keyof typeof tasks]}</strong>
                    <p>
                      {task.completed} completed · median {task.median_presses}{" "}
                      presses · median {task.median_changes} screen changes
                    </p>
                    <ul>
                      {task.paths.map(({ screens, controls, count }) => (
                        <li key={`${screens.join(",")}/${controls.join(",")}`}>
                          <div>
                            {screens
                              .map((screen) => panels[screen])
                              .join(" → ")}{" "}
                            · {count}
                          </div>
                          <div className="muted">
                            {controls
                              .map((control) => actions[control])
                              .join(" → ")}
                          </div>
                        </li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ul>
            ) : (
              <p>No completed tasks yet.</p>
            )}
          </details>
        </>
      )}
    </section>
  );
}
