import { useEffect, useState } from "react";
import { api, json, type Piece, type Volume } from "../api";
import { StudioReview } from "./StudioReview";

type Job = {
  id: string;
  status: string;
  first: number;
  last: number;
  edition: string;
  running: boolean;
  issue_count?: number;
  error?: string;
  engines: Record<string, { error?: string; version?: string }>;
};
type Inventory = { jobs: Job[]; engines: Record<string, string> };
export function DigitalStudio({
  piece,
  volumes,
  back,
  openRule,
  fail,
}: {
  piece: Piece;
  volumes: Volume[];
  back: () => void;
  openRule: (noteId: string, correction: boolean) => void;
  fail: (e: unknown) => void;
}) {
  const [inventory, setInventory] = useState<Inventory | null>(null),
    [jobId, setJobId] = useState(""),
    [refresh, setRefresh] = useState(0);
  const [volume, setVolume] = useState(piece.volume_id ?? ""),
    [first, setFirst] = useState(piece.start_page ?? 1),
    [last, setLast] = useState(piece.end_page ?? 1);
  const [pixels, setPixels] = useState(2400),
    [rotate, setRotate] = useState(0),
    [crop, setCrop] = useState("0,0,1,1"),
    [noise, setNoise] = useState(false),
    [trim, setTrim] = useState(false),
    [deskew, setDeskew] = useState(false),
    [busy, setBusy] = useState(false);
  const base = "/digital-studio/pieces/" + piece.id;
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function update() {
      try {
        const value = await api<Inventory>(base, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setInventory(value);
        if (value.jobs.some((j) => j.running)) timer = setTimeout(update, 2200);
      } catch (e) {
        if (!controller.signal.aborted) fail(e);
      }
    }
    void update();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [base, refresh]);
  async function perform(fn: () => Promise<unknown>) {
    setBusy(true);
    try {
      await fn();
      setRefresh((v) => v + 1);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }
  const job = inventory?.jobs.find((j) => j.id === jobId);
  return (
    <section className="content">
      <button onClick={back}>Back to Score Library</button>
      <p className="eyebrow">
        {piece.composer} · {piece.title} {piece.opus}
      </p>
      <h1>Digital Score Studio</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void perform(async () => {
            const result = await api(
              base,
              json("POST", {
                volume_id: volume,
                first,
                last,
                pixels,
                rotate,
                crop: crop.split(",").map(Number),
                denoise: noise,
                trim,
                deskew,
              }),
            );
            setJobId(result.id);
          });
        }}
      >
        <div className="form-grid">
          <label>
            Original PDF
            <select
              required
              value={volume}
              onChange={(e) => setVolume(e.target.value)}
            >
              <option value="">Choose an imported edition</option>
              {volumes
                .filter((v) => v.filename)
                .map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.title} · {v.edition}
                  </option>
                ))}
            </select>
          </label>
          <label>
            First page
            <input
              type="number"
              min={1}
              value={first}
              onChange={(e) => setFirst(Number(e.target.value))}
            />
          </label>
          <label>
            Last page
            <input
              type="number"
              min={first}
              value={last}
              onChange={(e) => setLast(Number(e.target.value))}
            />
          </label>
        </div>
        <details>
          <summary>Preprocessing</summary>
          <div className="form-grid">
            <label>
              Longest edge (pixels)
              <input
                type="number"
                min={1000}
                max={3600}
                value={pixels}
                onChange={(e) => setPixels(Number(e.target.value))}
              />
            </label>
            <label>
              Rotation
              <select
                value={rotate}
                onChange={(e) => setRotate(Number(e.target.value))}
              >
                {[0, 90, 180, 270].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              Crop (left, top, right, bottom from 0 to 1)
              <input value={crop} onChange={(e) => setCrop(e.target.value)} />
            </label>
            <label>
              Trim white borders
              <input
                type="checkbox"
                checked={trim}
                onChange={(e) => setTrim(e.target.checked)}
              />
            </label>
            <label>
              Deskew scan
              <input
                type="checkbox"
                checked={deskew}
                onChange={(e) => setDeskew(e.target.checked)}
              />
            </label>
            <label>
              Reduce noise
              <input
                type="checkbox"
                checked={noise}
                onChange={(e) => setNoise(e.target.checked)}
              />
            </label>
          </div>
        </details>
        <button className="primary" disabled={busy || !volume}>
          Generate digital score
        </button>
      </form>
      {inventory && (
        <p>
          {Object.entries(inventory.engines)
            .map(([engine, state]) => engine + " · " + state)
            .join(" / ")}
        </p>
      )}
      {inventory?.jobs.map((j) => (
        <article key={j.id} className="studio-job">
          <strong>
            {j.edition} · pages {j.first}–{j.last}
          </strong>
          <p role="status">
            {j.status}{" "}
            {j.issue_count != null && `· ${j.issue_count} discrepancies`}
          </p>
          {j.error && <p>{j.error}</p>}
          {Object.entries(j.engines).map(([engine, r]) => (
            <p key={engine}>
              {engine} · {r.error ?? r.version}
            </p>
          ))}
          {j.status === "needs review" ? (
            <button onClick={() => setJobId(j.id)}>
              Review &amp; certify digital score
            </button>
          ) : (
            <button
              disabled={busy}
              onClick={() =>
                void perform(() =>
                  api(
                    "/digital-studio/" +
                      j.id +
                      (j.running ? "/cancel" : "/retry"),
                    { method: "POST" },
                  ),
                )
              }
            >
              {j.running ? "Cancel processing" : "Resume processing"}
            </button>
          )}
        </article>
      ))}
      {job?.status === "needs review" && (
        <StudioReview key={job.id} job={job} openRule={openRule} fail={fail} />
      )}
    </section>
  );
}
