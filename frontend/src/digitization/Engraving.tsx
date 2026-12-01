import { useEffect, useRef, useState } from "react";
import type { VexFlowGraphicalNote } from "opensheetmusicdisplay";

export function Engraving({
  xml,
  first,
  last,
  zoom,
  selected,
  discrepancyNotes,
  onSelect,
}: {
  xml: string;
  first: number;
  last: number;
  zoom: number;
  selected: string;
  discrepancyNotes: string;
  onSelect: (id: string) => void;
}) {
  const panel = useRef<HTMLDivElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [error, setError] = useState("");
  const [rendered, setRendered] = useState(0);

  useEffect(() => {
    const element = panel.current;
    if (!element) return;
    const observer = new ResizeObserver(() => setWidth(element.clientWidth));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    panel.current?.scrollTo(0, 0);
  }, [first, last]);

  useEffect(() => {
    if (!width || first > last) return;
    let cancelled = false;
    let cleanup = () => {};
    setError("");
    void (async () => {
      const { OpenSheetMusicDisplay, VexFlowConverter } =
        await import("opensheetmusicdisplay");
      if (cancelled || !host.current) return;
      const container = host.current;
      const doc = new DOMParser().parseFromString(xml, "application/xml");
      const identity = new Map<string, string>();
      // Use synthetic colors in the renderer's copy to recover individual chord heads.
      doc
        .querySelectorAll("part > measure > note[id]")
        .forEach((note, index) => {
          const color =
            "#" + (index + 1).toString(16).padStart(6, "0").toUpperCase();
          identity.set(color, note.id);
          note.setAttribute("color", color);
          note.querySelector("notehead")?.setAttribute("color", color);
        });
      const display = new OpenSheetMusicDisplay(container, {
        backend: "svg",
        autoResize: false,
        drawingParameters: "compacttight",
        newSystemFromXML: true,
        newSystemFromNewPageInXML: true,
      });
      cleanup = () => {
        display.clear();
        // The renderer clears the contents but leaves the SVG page wrappers.
        container.replaceChildren();
      };
      display.Zoom = zoom;
      const ghostNotes = VexFlowConverter.GhostNotes;
      let loading: ReturnType<typeof display.load>;
      try {
        // OSMD creates spacing notes synchronously when loading an XML Document.
        // Ignore numerical dust that VexFlow cannot represent as a duration.
        VexFlowConverter.GhostNotes = (duration) =>
          Math.abs(duration.RealValue) < 1e-10 ? [] : ghostNotes(duration);
        loading = display.load(doc);
      } finally {
        VexFlowConverter.GhostNotes = ghostNotes;
      }
      await loading;
      if (cancelled) return;
      // Use ordinal indices so an implicit pickup or gaps in printed bar numbers
      // cannot shift the requested page range.
      display.EngravingRules.MinMeasureToDrawIndex = first - 1;
      display.EngravingRules.MaxMeasureToDrawIndex = last - 1;
      display.EngravingRules.MaxMeasureToDrawNumber = 0;
      display.render();
      for (const group of display.GraphicSheet.MeasureList.slice(
        first - 1,
        last,
      )) {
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
              }
            }
          }
        }
      }
      setRendered((value) => value + 1);
    })().catch(() => {
      if (!cancelled) {
        cleanup();
        setError(
          "Cannot engrave this page. You can still edit the selected measure below.",
        );
      }
    });
    return () => {
      cancelled = true;
      cleanup();
    };
  }, [xml, first, last, zoom, width]);

  useEffect(() => {
    const discrepancies = new Set(discrepancyNotes.split(" "));
    for (const el of host.current?.querySelectorAll("[data-event-id]") ?? []) {
      const id = el.getAttribute("data-event-id");
      const color =
        selected === id
          ? "#ba3b43"
          : id && discrepancies.has(id)
            ? "#995500"
            : "#20251d";
      for (const shape of [el, ...el.querySelectorAll("path")]) {
        shape.setAttribute("fill", color);
      }
    }
  }, [rendered, selected, discrepancyNotes]);

  function select(target: EventTarget | null) {
    if (!(target instanceof Element)) return;
    const id = target.closest("[data-event-id]")?.getAttribute("data-event-id");
    if (id) onSelect(id);
  }

  return (
    <div ref={panel} tabIndex={0} role="region" aria-label="Digital engraving">
      {first > last && <p>No digital measures were mapped to this page.</p>}
      <div
        ref={host}
        style={{ width: Math.round(width * zoom) }}
        onClick={(event) => select(event.target)}
        onKeyDown={(event) => {
          if (
            (event.key === "Enter" || event.key === " ") &&
            event.target instanceof Element &&
            event.target.hasAttribute("data-event-id")
          ) {
            event.preventDefault();
            select(event.target);
          }
        }}
      />
      {error && first <= last && <p role="alert">{error}</p>}
    </div>
  );
}
