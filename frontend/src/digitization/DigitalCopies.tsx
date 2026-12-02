import { useEffect, useState } from "react";
import { api, type Piece } from "../api";
import { referenceEdition, referenceLabel } from "../referenceLabels";
import { TouchButton } from "../TouchButton";

export type CopyReview = {
  id: string;
  first: number;
  last: number;
  edition: string;
  copy_edition: string;
};

type Copy = {
  id: string;
  piece_id: string;
  edition: string;
  source: string;
  quality: string;
  scan_edition: string | null;
  first: number | null;
  last: number | null;
  unavailable: string | null;
  reviews: CopyReview[];
};

export function DigitalCopies({
  pieces,
  open,
  fail,
}: {
  pieces: Piece[];
  open: (piece: Piece, review: CopyReview) => void;
  fail: (error: unknown) => void;
}) {
  const [copies, setCopies] = useState<Copy[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [search, setSearch] = useState("");
  const [opening, setOpening] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void api<Copy[]>("/digital-studio/copies", { signal: controller.signal })
      .then(setCopies)
      .catch(() => {
        if (!controller.signal.aborted) setLoadError(true);
      });
    return () => controller.abort();
  }, []);

  async function openCopy(copy: Copy, piece: Piece) {
    setOpening(copy.id);
    try {
      const review = await api<CopyReview>(
        "/digital-studio/copies/" + encodeURIComponent(copy.id),
        { method: "POST" },
      );
      open(piece, review);
    } catch (error) {
      fail(error);
    } finally {
      setOpening("");
    }
  }

  const catalogue = new Map(pieces.map((piece) => [piece.id, piece]));
  const entries = (copies ?? []).flatMap((copy) => {
    const piece = catalogue.get(copy.piece_id);
    if (!piece) return [];
    const title = `${piece.title} ${piece.opus}`.trim();
    const searchable =
      `${title} ${piece.composer} ${copy.edition}`.toLowerCase();
    return searchable.includes(search.trim().toLowerCase())
      ? [{ copy, piece, title }]
      : [];
  });
  entries.sort((a, b) => a.title.localeCompare(b.title));
  return (
    <section aria-label="Installed digital copies">
      {copies !== null && copies.length > 0 && (
        <label>
          Search digital copies
          <input value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
      )}
      {loadError && (
        <p role="alert">Could not load installed digital copies.</p>
      )}
      {!loadError && copies === null && (
        <p role="status">Loading digital copies…</p>
      )}
      {copies?.length === 0 && <p>No MusicXML copies are installed.</p>}
      {!!copies?.length && !entries.length && <p>No digital copies match.</p>}
      {entries.map(({ copy, piece, title }) => (
        <article className="studio-job" key={copy.id} aria-label={title}>
          <h2>{title}</h2>
          <p>
            {referenceLabel(copy.quality)} · {referenceEdition(copy.edition)}
          </p>
          <p>{copy.source}</p>
          {copy.unavailable ? (
            <p>{copy.unavailable}</p>
          ) : (
            <>
              <p>
                Library scan · {copy.scan_edition} · pages {copy.first}–
                {copy.last}
              </p>
              <TouchButton
                className="secondary"
                disabled={!!opening}
                onClick={() => void openCopy(copy, piece)}
              >
                {opening === copy.id
                  ? "Opening review…"
                  : "Review against Library scan"}
              </TouchButton>
            </>
          )}
          {copy.reviews.length > 0 && (
            <details>
              <summary>Saved reviews</summary>
              {copy.reviews.map((review) => (
                <p key={review.id}>
                  <TouchButton
                    className="secondary"
                    disabled={!!opening}
                    onClick={() => open(piece, review)}
                  >
                    {review.edition} · pages {review.first}–{review.last}
                  </TouchButton>
                </p>
              ))}
            </details>
          )}
        </article>
      ))}
    </section>
  );
}
