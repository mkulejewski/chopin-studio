import { useState } from "react";
import { api, json } from "../api";
import { TouchButton as Button } from "../TouchButton";
import type {
  Calendar,
  Problem,
  ProgressWork,
  TimeTotals,
} from "../types/progress";
import { dateInput, duration, localDate, tz, workTitle } from "./shared";

export const ranges = [
  "7 days",
  "30 days",
  "90 days",
  "Year",
  "All time",
  "Custom",
] as const;
export type DateRange = (typeof ranges)[number];
export type CalendarSelection = {
  range: DateRange;
  start: string;
  end: string;
};

export function calendarQuery({ range, start, end }: CalendarSelection) {
  const today = new Date();
  const first = new Date(today);
  const days = {
    "7 days": 7,
    "30 days": 30,
    "90 days": 90,
    Year: 365,
    "All time": 0,
    Custom: 0,
  };
  if (range === "Custom")
    return start && end && start <= end
      ? `start=${start}&end=${end}&${tz}`
      : null;
  first.setDate(first.getDate() - days[range] + 1);
  return range === "All time"
    ? tz
    : `start=${dateInput(first)}&end=${dateInput(today)}&${tz}`;
}

export function DateRangeControls({
  selection,
  select,
}: {
  selection: CalendarSelection;
  select: (next: CalendarSelection) => void;
}) {
  return (
    <>
      <div className="button-row" aria-label="Progress date range">
        {ranges.map((range) => (
          <Button
            key={range}
            aria-pressed={range === selection.range}
            onClick={() => select({ ...selection, range })}
          >
            {range}
          </Button>
        ))}
      </div>
      {selection.range === "Custom" && (
        <div className="form-grid">
          <label>
            From
            <input
              type="date"
              value={selection.start}
              max={selection.end || dateInput()}
              onChange={(e) => select({ ...selection, start: e.target.value })}
            />
          </label>
          <label>
            Through
            <input
              type="date"
              value={selection.end}
              max={dateInput()}
              onChange={(e) => select({ ...selection, end: e.target.value })}
            />
          </label>
        </div>
      )}
    </>
  );
}

export function TimeTiles({ time }: { time: TimeTotals }) {
  const entries = [
    ["Recorded", time.recorded_seconds],
    ["Active playing", time.playing_seconds],
    ["Estimated focused", time.focused_seconds],
    ["Estimated idle", time.idle_seconds],
    ["Manually logged", time.manual_seconds],
  ] as const;
  return (
    <div className="progress-cards">
      {entries.map(([label, value]) => (
        <div className="progress-card time-tile" key={label}>
          <span>{label}</span>
          <strong>{duration(value)}</strong>
        </div>
      ))}
      {time.measured_seconds < time.recorded_seconds && (
        <p className="muted">
          {duration(time.recorded_seconds - time.measured_seconds)} recorded
          with no usable MIDI time estimate.
        </p>
      )}
    </div>
  );
}

function ManualLog({
  pieces,
  reload,
  fail,
}: {
  pieces: ProgressWork[];
  reload: () => void;
  fail: (error: unknown) => void;
}) {
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  return (
    <>
      <Button aria-expanded={open} onClick={() => setOpen(!open)}>
        Log practice
      </Button>
      {open && (
        <form
          className="progress-form"
          onSubmit={(e) => {
            e.preventDefault();
            setSaving(true);
            const f = new FormData(e.currentTarget);
            const values = {
              piece_id: f.get("piece") || null,
              started: new Date(String(f.get("started"))).toISOString(),
              seconds: Math.round(Number(f.get("minutes")) * 60),
              kind: f.get("kind"),
              notes: f.get("notes"),
            };
            void api("/progress/manual", json("POST", values))
              .then(() => {
                setOpen(false);
                reload();
              })
              .catch(fail)
              .finally(() => setSaving(false));
          }}
        >
          <div className="form-grid">
            <label>
              Piece
              <select name="piece">
                <option value="">Unattributed</option>
                {pieces.map((p) => (
                  <option key={p.id} value={p.id}>
                    {workTitle(p)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Started
              <input type="datetime-local" name="started" required />
            </label>
            <label>
              Minutes
              <input type="number" name="minutes" min={1} max={1440} required />
            </label>
            <label>
              Practice type
              <select name="kind">
                {["acoustic piano", "score study", "Android", "other"].map(
                  (kind) => (
                    <option key={kind}>{kind}</option>
                  ),
                )}
              </select>
            </label>
            <label>
              Notes
              <input name="notes" maxLength={4000} />
            </label>
          </div>
          <Button type="submit" className="primary" disabled={saving}>
            Save logged practice
          </Button>
        </form>
      )}
    </>
  );
}

function PracticeSettings({
  reload,
  fail,
}: {
  reload: () => void;
  fail: (e: unknown) => void;
}) {
  const [settings, setSettings] = useState<Record<
    string,
    number | number[]
  > | null>(null);
  const labels = {
    playing_gap: "Playing gap in seconds",
    study_gap: "Study gap in seconds",
    max_key_hold: "Maximum key hold in seconds",
    successes: "Successes for provisional resolution",
    days: "Independent days for resolution",
    recent_attempts: "Recent attempt window",
  };
  return (
    <>
      <Button
        aria-expanded={!!settings}
        onClick={() =>
          settings
            ? setSettings(null)
            : void api<Record<string, number | number[]>>("/progress/settings")
                .then(setSettings)
                .catch(fail)
        }
      >
        Evidence settings
      </Button>
      {settings && (
        <form
          className="progress-form"
          onSubmit={(e) => {
            e.preventDefault();
            const fields = new FormData(e.currentTarget);
            const data = Object.fromEntries(
              [...fields].map(([key, value]) => [
                key,
                key === "recall_days"
                  ? String(value).split(",").map(Number)
                  : Number(value),
              ]),
            );
            void api("/progress/settings", json("PUT", data))
              .then(() => {
                setSettings(null);
                reload();
              })
              .catch(fail);
          }}
        >
          <div className="form-grid">
            {Object.entries(labels).map(([field, label]) => (
              <label key={field}>
                {label}
                <input
                  required
                  type="number"
                  name={field}
                  min={
                    field.endsWith("gap") || field === "max_key_hold" ? 0.1 : 2
                  }
                  step={
                    field.endsWith("gap") || field === "max_key_hold" ? 0.1 : 1
                  }
                  defaultValue={String(settings[field])}
                />
              </label>
            ))}
            <label>
              Recall review intervals in days
              <input
                required
                name="recall_days"
                defaultValue={String(settings.recall_days)}
              />
            </label>
          </div>
          <Button type="submit">Save evidence settings</Button>
        </form>
      )}
    </>
  );
}

export function ProgressOverview({
  calendar,
  selection,
  select,
  pieces,
  problems,
  reload,
  fail,
  openPiece,
  openProblems,
}: {
  calendar: Calendar | null;
  selection: CalendarSelection;
  select: (next: CalendarSelection) => void;
  pieces: ProgressWork[];
  problems: Problem[] | null;
  reload: () => void;
  fail: (error: unknown) => void;
  openPiece: (id: string) => void;
  openProblems: () => void;
}) {
  const [day, selectDay] = useState("");
  const [view, setView] = useState("Daily");
  const [distribution, setDistribution] = useState("Piece");
  const [month, setMonth] = useState("");
  const data = calendar?.days ?? [];
  const selected = data.find((row) => row.day === day);
  const weeks = calendar?.weeks ?? [];
  const totals = data.reduce<TimeTotals>(
    (acc, row) => ({
      recorded_seconds: acc.recorded_seconds + row.recorded_seconds,
      playing_seconds:
        row.playing_seconds === null
          ? acc.playing_seconds
          : (acc.playing_seconds ?? 0) + row.playing_seconds,
      focused_seconds:
        row.focused_seconds === null
          ? acc.focused_seconds
          : (acc.focused_seconds ?? 0) + row.focused_seconds,
      idle_seconds:
        row.idle_seconds === null
          ? acc.idle_seconds
          : (acc.idle_seconds ?? 0) + row.idle_seconds,
      measured_seconds: acc.measured_seconds + row.measured_seconds,
      manual_seconds: acc.manual_seconds + row.manual_seconds,
    }),
    {
      recorded_seconds: 0,
      playing_seconds: null,
      focused_seconds: null,
      idle_seconds: null,
      measured_seconds: 0,
      manual_seconds: 0,
    },
  );
  const practice = calendar?.pieces ?? [];
  const groups = new Map<string, number>();
  for (const piece of practice) {
    const key =
      distribution === "Composer"
        ? piece.composer
        : distribution === "Intent"
          ? piece.intent
          : piece.id;
    groups.set(key, (groups.get(key) ?? 0) + (piece.focused_seconds ?? 0));
  }
  const learning = data.reduce((sum, day) => sum + day.learning_seconds, 0);
  const improving = problems?.filter((p) => p.state === "improving").length;
  const resolved = problems?.filter(
    (p) =>
      ["provisionally_resolved", "resolved_by_user"].includes(p.state) &&
      (p.decision?.changed || p.last_success || "").slice(0, 10) >=
        (data[0]?.day ?? "") &&
      (p.decision?.changed || p.last_success || "").slice(0, 10) <=
        (data.at(-1)?.day ?? ""),
  ).length;
  const active = problems?.filter((p) =>
    [
      "new",
      "recurring",
      "confirmed",
      "under_practice",
      "improving",
      "reappeared",
    ].includes(p.state),
  ).length;
  const months = [...new Set(data.map((d) => d.day.slice(0, 7)))];
  const shownMonth = months.includes(month) ? month : (months.at(-1) ?? "");
  const shown = data.filter((d) => d.day.startsWith(shownMonth));
  const recordedMax = Math.max(
    1,
    ...shown.map((r) => r.recorded_seconds + r.manual_seconds),
  );
  const weekly = weeks
    .filter(
      (r) => r.day >= (shown[0]?.day ?? "") || r.day.slice(0, 7) === shownMonth,
    )
    .slice(0, 6);
  return (
    <>
      <DateRangeControls selection={selection} select={select} />
      <div className="button-row">
        <ManualLog pieces={pieces} reload={reload} fail={fail} />
        <PracticeSettings reload={reload} fail={fail} />
        {["summary", "week", "month"].map((kind) => (
          <a
            className="button secondary"
            href={`/api/progress/export?kind=${kind}&${tz}`}
            key={kind}
          >
            Export {kind}
          </a>
        ))}
      </div>
      {calendar ? (
        <>
          <TimeTiles time={totals} />
          <div className="progress-cards">
            {[
              ["Practice days", calendar.practice_days],
              ["Pieces practised", practice.length],
              ["New Learning chunks", calendar.acquired_chunks],
              ["Delayed recall passes", calendar.delayed_passes],
              ["Active musical problems", active],
              ["Problems improving", improving],
              ["Resolved in range", resolved],
              ["Open technical objectives", calendar.open_objectives],
            ].map(([label, value]) => (
              <div className="progress-card time-tile" key={label}>
                <span>{label}</span>
                <strong>{value ?? "—"}</strong>
              </div>
            ))}
          </div>
          <div className="progress-two">
            <section>
              <h2>Practice calendar</h2>
              <div className="button-row">
                {["Daily", "Weekly"].map((unit) => (
                  <Button
                    aria-pressed={view === unit}
                    onClick={() => setView(unit)}
                    key={unit}
                  >
                    {unit}
                  </Button>
                ))}
                {!!months.length && (
                  <label>
                    Month
                    <select
                      value={shownMonth}
                      onChange={(e) => setMonth(e.target.value)}
                    >
                      {months.map((m) => (
                        <option key={m}>{m}</option>
                      ))}
                    </select>
                  </label>
                )}
              </div>
              {view === "Daily" ? (
                <div className="progress-calendar">
                  {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(
                    (name) => (
                      <small key={name}>{name}</small>
                    ),
                  )}
                  {shown[0] &&
                    Array.from(
                      {
                        length:
                          (new Date(shown[0].day + "T12:00").getDay() + 6) % 7,
                      },
                      (_, i) => <span key={i} />,
                    )}
                  {shown.map((row) => (
                    <Button
                      key={row.day}
                      aria-pressed={day === row.day}
                      aria-label={`${row.day}, ${duration(row.recorded_seconds + row.manual_seconds)} logged or recorded`}
                      title={row.day}
                      onClick={() => selectDay(row.day)}
                      style={{
                        backgroundColor:
                          row.recorded_seconds || row.manual_seconds
                            ? `rgba(123, 135, 85, ${0.17 + (0.5 * (row.recorded_seconds + row.manual_seconds)) / recordedMax})`
                            : undefined,
                      }}
                    >
                      <span>{row.day.slice(8)}</span>
                      <small>
                        {Math.round(
                          (row.recorded_seconds + row.manual_seconds) / 60,
                        )}{" "}
                        min
                      </small>
                    </Button>
                  ))}
                </div>
              ) : (
                <ul className="progress-bars">
                  {weekly.map((row) => (
                    <li key={row.day}>
                      <span>Week of {row.day}</span>
                      <meter
                        min={0}
                        max={Math.max(
                          1,
                          ...weekly.map(
                            (r) => r.recorded_seconds + r.manual_seconds,
                          ),
                        )}
                        value={row.recorded_seconds + row.manual_seconds}
                      />
                      <small>
                        {duration(row.recorded_seconds)} recorded ·{" "}
                        {duration(row.manual_seconds)} manual
                      </small>
                    </li>
                  ))}
                </ul>
              )}
              {selected && (
                <p>
                  {selected.day} · {selected.sessions} recordings ·{" "}
                  {duration(selected.playing_seconds)} active ·{" "}
                  {duration(selected.focused_seconds)} focused ·{" "}
                  {duration(selected.manual_seconds)} manual
                </p>
              )}
              <meter
                aria-label="Learning share of total recorded time"
                value={learning}
                max={Math.max(1, totals.recorded_seconds)}
              />
              <p>
                Learning {duration(learning)} recorded · Practice{" "}
                {duration(totals.recorded_seconds - learning)} recorded
              </p>
            </section>
            <section>
              <h2>Focused practice distribution</h2>
              <div className="button-row">
                {["Piece", "Composer", "Intent"].map((item) => (
                  <Button
                    key={item}
                    aria-pressed={item === distribution}
                    onClick={() => setDistribution(item)}
                  >
                    {item}
                  </Button>
                ))}
              </div>
              <ul className="progress-bars">
                {[...groups]
                  .filter(([, value]) => value > 0)
                  .sort((a, b) => b[1] - a[1])
                  .slice(0, 12)
                  .map(([key, value]) => {
                    const piece = pieces.find((p) => p.id === key);
                    return (
                      <li key={key}>
                        {piece ? (
                          <Button onClick={() => openPiece(piece.id)}>
                            {workTitle(piece)}
                          </Button>
                        ) : (
                          <span>{key}</span>
                        )}
                        <meter
                          min={0}
                          max={Math.max(1, ...groups.values())}
                          value={value}
                        />
                        <small>{duration(value)}</small>
                      </li>
                    );
                  })}
              </ul>
              {!groups.size && (
                <p>No practice recorded or logged in this range.</p>
              )}
              {!!groups.size && ![...groups.values()].some(Boolean) && (
                <p>
                  There are no focused time estimates for the selected range.
                </p>
              )}
              {!!problems?.length && (
                <>
                  <h3>Recent problem evidence</h3>
                  <ul>
                    {[...problems]
                      .filter((p) => p.opportunities && p.recent.opportunities)
                      .sort((a, b) => b.error_days - a.error_days)
                      .slice(0, 4)
                      .map((p) => (
                        <li key={p.id}>
                          {pieces.find((item) => item.id === p.piece_id)?.title}{" "}
                          · m. {p.measure} · {p.recent.errors}/
                          {p.recent.opportunities} recent, {p.earlier.errors}/
                          {p.earlier.opportunities} earlier
                        </li>
                      ))}
                  </ul>
                  <Button onClick={openProblems}>Open problem passages</Button>
                </>
              )}
            </section>
          </div>
        </>
      ) : (
        <p role="status">
          Choose a complete date range to view practice history.
        </p>
      )}
    </>
  );
}
