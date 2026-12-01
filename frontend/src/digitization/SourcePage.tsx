import { useEffect, useRef, useState } from "react";
import { retainPdf } from "../pdfCache";
import { PdfRenderer } from "../pdfRenderer";

export function SourcePage({
  url,
  page,
  first,
  last,
  zoom,
}: {
  url: string;
  page: number;
  first: number;
  last: number;
  zoom: number;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [renderer, setRenderer] = useState<PdfRenderer | null>(null);
  const [width, setWidth] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    const pdf = retainPdf(url);
    let active = true;
    let opened: PdfRenderer | undefined;
    void pdf.promise
      .then((doc) => {
        if (active) {
          opened = new PdfRenderer(doc);
          setRenderer(opened);
        }
      })
      .catch(() => {
        if (active) setError("Could not open the saved source PDF.");
      });
    return () => {
      active = false;
      opened?.dispose();
      pdf.release();
    };
  }, [url]);

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const observer = new ResizeObserver(() => setWidth(element.clientWidth));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const container = host.current?.querySelector(".studio-source-paper");
    if (!container || !renderer || !width) return;
    setError("");
    return renderer.request(
      page,
      last,
      false,
      Math.round(width * zoom),
      10000,
      window.devicePixelRatio || 1,
      ({ images }) => {
        images[0].setAttribute("aria-label", `Original PDF page ${page}`);
        container.replaceChildren(images[0]);
      },
      () => setError(`Could not render source page ${page}.`),
      first,
    );
  }, [renderer, page, first, last, width, zoom]);

  return (
    <div ref={host} tabIndex={0} role="region" aria-label="Original score PDF">
      {error && <p role="alert">{error}</p>}
      <div className="studio-source-paper" />
    </div>
  );
}
