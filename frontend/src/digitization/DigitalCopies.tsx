import { useState } from "react";
import { api } from "../api";
import { referenceEdition, referenceLabel } from "../referenceLabels";
import { TouchButton } from "../TouchButton";

export type CopyReview = {
  id: string;
  first: number;
  last: number;
  edition: string;
  copy_edition: string;
  learning_study?: boolean;
};

export type Copy = {
  id: string;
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
  copies,
  open,
  fail,
}: {
  copies: Copy[];
  open: (review: CopyReview) => void;
  fail: (error: unknown) => void;
}) {
  const [opening, setOpening] = useState("");

  async function openCopy(copy: Copy) {
    setOpening(copy.id);
    try {
      const review = await api<CopyReview>(
        "/digital-studio/copies/" + encodeURIComponent(copy.id),
        { method: "POST" },
      );
      open(review);
    } catch (error) {
      fail(error);
    } finally {
      setOpening("");
    }
  }

  return (
    <section aria-label="Installed digital copies">
      <h2>Installed digital copies</h2>
      {copies.map((copy) => (
        <article className="studio-job" key={copy.id}>
          <h3>
            {referenceLabel(copy.quality)} · {referenceEdition(copy.edition)}
          </h3>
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
                onClick={() => void openCopy(copy)}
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
                    onClick={() => open(review)}
                  >
                    {review.learning_study
                      ? "Learning study"
                      : referenceEdition(review.copy_edition)}
                    {" · "}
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
