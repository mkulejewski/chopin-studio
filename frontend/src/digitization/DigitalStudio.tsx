import { useEffect, useState } from "react";
import { api, json, type Piece, type Volume } from "../api";
import { DigitalCopies, type Copy, type CopyReview } from "./DigitalCopies";
import {
  JobSummary,
  RemoveJobButton,
  type DigitizationJob,
} from "./DigitizationJobs";
import { StudioReview } from "./StudioReview";

type Inventory = {
  jobs: DigitizationJob[];
  engines: Record<string, string>;
  copies?: Copy[];
};
export function DigitalStudio({
  piece,
  volumes,
  back,
  backLabel,
  initialJobId,
  initialReview,
  initialMeasure,
  openRule,
  fail,
}: {
  piece: Piece;
  volumes: Volume[];
  back: () => void;
  backLabel: string;
  initialJobId?: string;
  initialReview?: CopyReview;
  initialMeasure?: number;
  openRule: (noteId: string, correction: boolean) => void;
  fail: (e: unknown) => void;
}) {
  const [inventory, setInventory] = useState<Inventory | null>(null),
    [jobId, setJobId] = useState(initialJobId ?? ""),
    [refresh, setRefresh] = useState(0);
  const [copyReview, setCopyReview] = useState<CopyReview | undefined>(
    initialReview,
  );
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
    if (initialReview) return;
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
  }, [base, refresh, initialReview]);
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
  if (copyReview) {
    return (
      <section className="content">
        <button
          onClick={
            initialReview
              ? back
              : () => {
                  setCopyReview(undefined);
                  setRefresh((value) => value + 1);
                }
          }
        >
          {initialReview ? backLabel : "Back to Digitize/Review score"}
        </button>
        <h1>
          {piece.title} {piece.opus}
        </h1>
        <StudioReview
          key={copyReview.id}
          job={copyReview}
          initialMeasure={initialMeasure}
          openRule={openRule}
          fail={fail}
        />
      </section>
    );
  }
  return (
    <section className="content">
      <button onClick={back}>{backLabel}</button>
      <p className="eyebrow">
        {piece.composer} · {piece.title} {piece.opus}
      </p>
      <h1>Digital Score Studio</h1>
      {!!inventory?.copies?.length && (
        <DigitalCopies
          copies={inventory.copies}
          open={setCopyReview}
          fail={fail}
        />
      )}
      <h2>Digitize from a scan</h2>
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
          <JobSummary job={j} />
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
          <RemoveJobButton
            job={j}
            fail={fail}
            onRemoved={() => {
              setInventory(
                (value) =>
                  value && {
                    ...value,
                    jobs: value.jobs.filter((item) => item.id !== j.id),
                  },
              );
              setJobId((current) => (current === j.id ? "" : current));
              setRefresh((value) => value + 1);
            }}
          />
        </article>
      ))}
      {job?.status === "needs review" && (
        <StudioReview key={job.id} job={job} openRule={openRule} fail={fail} />
      )}
    </section>
  );
}
