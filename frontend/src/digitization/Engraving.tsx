import { useEffect, useRef, useState } from "react";
import type { VexFlowGraphicalNote } from "opensheetmusicdisplay";

// Encode source identities only in the renderer's private copy. OSMD retains
// each note's XML color on its source Note, including individual chord heads.
export function Engraving({
  xml,
  ordinal,
  zoom,
  selected,
  discrepancyNotes,
  onSelect,
}: {
  xml: string;
  ordinal: number;
  zoom: number;
  selected: string;
  discrepancyNotes: string;
  onSelect: (id: string) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let cancelled = false;
    let cleanup = () => {};
    void (async () => {
      const { OpenSheetMusicDisplay } = await import("opensheetmusicdisplay");
      if (cancelled || !host.current) return;
      const doc = new DOMParser().parseFromString(xml, "application/xml");
      const identity = new Map<string, string>();
      doc.querySelectorAll("part > measure > note").forEach((n, index) => {
        const color =
          "#" + (index + 1).toString(16).padStart(6, "0").toUpperCase();
        identity.set(color, n.id);
        n.setAttribute("color", color);
        n.querySelector("notehead")?.setAttribute("color", color);
      });
      const display = new OpenSheetMusicDisplay(host.current, {
        backend: "svg",
        autoResize: false,
        drawingParameters: "compacttight",
        drawFromMeasureNumber: ordinal,
        drawUpToMeasureNumber: ordinal,
      });
      cleanup = () => display.clear();
      display.Zoom = zoom;
      await display.load(doc);
      if (cancelled) return;
      display.render();
      setError("");
      const discrepancies = new Set(discrepancyNotes.split(" "));
      for (const group of display.GraphicSheet.MeasureList) {
        for (const measure of group ?? []) {
          for (const entry of measure?.staffEntries ?? []) {
            for (const voice of entry.graphicalVoiceEntries) {
              for (const item of voice.notes) {
                const note = item as VexFlowGraphicalNote;
                const id = identity.get(
                  note.sourceNote.NoteheadColorXml?.toUpperCase(),
                );
                if (!id) continue;
                const heads = note.getNoteheadSVGs();
                const el =
                  heads[note.vfnoteIndex] ??
                  (heads.length === 1 ? heads[0] : undefined);
                if (!el) continue;
                el.setAttribute("data-event-id", id);
                el.setAttribute("role", "button");
                el.setAttribute("tabindex", "0");
                el.setAttribute("aria-label", "Select note " + id);
                el.style.cursor = "pointer";
                for (const shape of [el, ...el.querySelectorAll("path")])
                  shape.setAttribute(
                    "fill",
                    selected === id
                      ? "#ba3b43"
                      : discrepancies.has(id)
                        ? "#995500"
                        : "#20251d",
                  );
                el.onclick = () => onSelect(id);
                el.onkeydown = (e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelect(id);
                  }
                };
              }
            }
          }
        }
      }
    })().catch(() => {
      if (!cancelled)
        setError(
          "Cannot engrave this measure. Its MusicXML is available below.",
        );
    });
    return () => {
      cancelled = true;
      cleanup();
    };
  }, [xml, ordinal, zoom, selected, discrepancyNotes, onSelect]);
  return (
    <>
      <div ref={host} aria-label="Digital engraving" />
      {error && <p role="alert">{error}</p>}
    </>
  );
}
