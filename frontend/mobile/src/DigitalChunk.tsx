import { useEffect, useRef, useState } from "react";
import type { Target } from "../../src/learning/types";
import { phone } from "./native";

type Measure = { number: number; xml: string };

function EngravedMeasure({
  measure,
  zoom,
}: {
  measure: Measure;
  zoom: number;
}) {
  const canvas = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  const attacks = (measure.xml.match(/<duration>64<\/duration>/g) ?? []).length;
  const width = Math.max(270, Math.min(1800, 175 + attacks * 28));
  useEffect(() => {
    let cancelled = false;
    const node = canvas.current;
    if (!node) return;
    void (async () => {
      try {
        const { OpenSheetMusicDisplay } = await import("opensheetmusicdisplay");
        if (cancelled) return;
        const engraving = new OpenSheetMusicDisplay(node, {
          backend: "svg",
          autoResize: false,
          drawingParameters: "compacttight",
          drawTitle: false,
          drawComposer: false,
          drawPartNames: false,
          drawMeasureNumbers: false,
          drawTimeSignatures: false,
          autoBeam: false,
        });
        await engraving.load(measure.xml);
        if (!cancelled) {
          engraving.Zoom = zoom;
          engraving.render();
        }
      } catch {
        if (!cancelled) setError("Unable to display this measure.");
      }
    })();
    return () => {
      cancelled = true;
      node.replaceChildren();
    };
  }, [measure.xml, zoom]);
  return (
    <figure className="measure" aria-label={`Measure ${measure.number}`}>
      <figcaption>Measure {measure.number}</figcaption>
      <div ref={canvas} style={{ width: Math.ceil(width * zoom) }} />
      {error && <p role="alert">{error}</p>}
    </figure>
  );
}

export function DigitalChunk({
  target,
  hand,
  chunks,
}: {
  target: Target;
  hand: string;
  chunks: { start: number; end: number }[];
}) {
  const [selected, setSelected] = useState<number>();
  const [measures, setMeasures] = useState<Measure[]>([]);
  const [manualZoom, setZoom] = useState<number>();
  const [scoreHeight, setScoreHeight] = useState(0);
  const zoom =
    manualZoom ?? (scoreHeight > 0 && scoreHeight < 155 ? 0.65 : 0.8);
  const [error, setError] = useState("");
  const scroll = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const frame = scroll.current;
    if (!frame) return;
    const observer = new ResizeObserver(([entry]) =>
      setScoreHeight(entry.contentRect.height),
    );
    observer.observe(frame);
    return () => observer.disconnect();
  }, []);
  const sections = chunks.filter(
    (chunk) => chunk.start <= target.end && chunk.end >= target.start,
  );
  useEffect(() => {
    let alive = true;
    setMeasures([]);
    setError("");
    if (scroll.current) scroll.current.scrollLeft = 0;
    void phone<Measure[]>("score", {
      target_id: target.id,
      hand,
      measure: selected,
    })
      .then((data) => {
        if (alive) setMeasures(data);
      })
      .catch((error: Error) => {
        if (alive) setError(error.message);
      });
    return () => {
      alive = false;
    };
  }, [target.id, hand, selected]);
  return (
    <section
      className="score-panel"
      aria-label="Digital pitch and attack study"
    >
      <div className="score-tools">
        <span>Digital pitch/attack study</span>
        {sections.length > 1 && (
          <select
            aria-label="Displayed measure range"
            value={selected ?? chunks[target.chunk]?.start}
            onChange={(event) => setSelected(Number(event.target.value))}
          >
            {sections.map((chunk) => (
              <option value={chunk.start} key={chunk.start}>
                {Math.max(chunk.start, target.start)}–
                {Math.min(chunk.end, target.end)}
              </option>
            ))}
          </select>
        )}
        <div className="score-zoom" aria-label="Score zoom">
          <button
            type="button"
            aria-label="Zoom out"
            disabled={zoom <= 0.55}
            onClick={() => setZoom(Math.max(0.55, zoom - 0.15))}
          >
            −
          </button>
          <button
            type="button"
            aria-label="Zoom in"
            disabled={zoom >= 1.55}
            onClick={() => setZoom(Math.min(1.55, zoom + 0.15))}
          >
            +
          </button>
        </div>
      </div>
      <div
        className="score-scroll"
        ref={scroll}
        tabIndex={0}
        aria-label="Scroll through chunk measures"
      >
        {measures.map((measure) => (
          <EngravedMeasure key={measure.number} measure={measure} zoom={zoom} />
        ))}
        {error && <p role="alert">{error}</p>}
        {!measures.length && !error && <p>Loading notation…</p>}
      </div>
      <small className="score-foot">
        Spacing and noteheads show ordered attacks. Use the printed edition for
        rhythm and expression.
      </small>
    </section>
  );
}
