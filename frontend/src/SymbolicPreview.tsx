import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { TouchButton as Button } from "./TouchButton";
import { referenceLabel } from "./referenceLabels";
export function SymbolicPreview({
  pieceId,
  referenceId,
  referenceQuality,
  onError,
}: {
  pieceId?: string;
  referenceId?: string;
  referenceQuality?: string;
  onError: (e: unknown) => void;
}) {
  const target = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState(0.8),
    [message, setMessage] = useState("Loading symbolic reference…");
  useEffect(() => {
    let cancelled = false;
    let display: any = null;
    const render = async () => {
      try {
        let id = referenceId;
        let quality = referenceQuality;
        if (!id) {
          const refs = await api<
            {
              id: string;
              quality: string;
              active_practice?: number;
              filename: string;
            }[]
          >(`/pieces/${pieceId}/references`);
          const scores = refs.filter(
            (ref) =>
              ref.active_practice !== 0 && ref.filename.endsWith(".musicxml"),
          );
          const score =
            scores.find((ref) => ref.quality === "verified") ??
            scores.find((ref) => ref.quality === "provisional");
          id = score?.id;
          quality = score?.quality;
        }
        if (!id) {
          setMessage("No MusicXML source is available for this piece.");
          return;
        }
        const response = await fetch(`/api/references/${id}/musicxml`);
        if (!response.ok) throw new Error("MusicXML preview unavailable");
        const xml = await response.text();
        const { OpenSheetMusicDisplay } = await import("opensheetmusicdisplay");
        if (cancelled || !target.current) return;
        target.current.replaceChildren();
        display = new OpenSheetMusicDisplay(target.current, {
          autoResize: true,
          backend: "svg",
          drawingParameters: "compacttight",
        });
        display.Zoom = zoom;
        await display.load(xml);
        if (!cancelled) {
          display.render();
          setMessage(
            `${referenceLabel(quality)}. Preview shows the source MusicXML. Analysis can include saved note corrections.`,
          );
        }
      } catch (e) {
        if (!cancelled) {
          setMessage("Symbolic preview could not be rendered.");
          onError(e);
        }
      }
    };
    void render();
    return () => {
      cancelled = true;
      display?.clear();
    };
  }, [pieceId, referenceId, referenceQuality, zoom]);
  return (
    <div className="symbolic-preview">
      <div className="symbolic-toolbar">
        <span>{message}</span>
        <Button
          className="secondary"
          aria-label="Zoom symbolic score out"
          onClick={() => setZoom((z) => Math.max(0.4, z - 0.1))}
        >
          −
        </Button>
        <Button
          className="secondary"
          aria-label="Zoom symbolic score in"
          onClick={() => setZoom((z) => Math.min(1.5, z + 0.1))}
        >
          +
        </Button>
      </div>
      <div ref={target} />
    </div>
  );
}
