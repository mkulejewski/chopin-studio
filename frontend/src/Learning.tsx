import { useEffect, useState } from "react";
import { api, json } from "./api";
import { TouchButton } from "./TouchButton";
import { duration } from "./progress/shared";
import type { PieceTime } from "./types/progress";

import { LearningWorkspace } from "./learning/LearningWorkspace";
import type { LearningProps, LessonChoice } from "./learning/types";

export function Learning(props: LearningProps) {
  const [choices, setChoices] = useState<LessonChoice[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [switching, setSwitching] = useState(false);
  const [time, setTime] = useState<PieceTime>();
  useEffect(() => {
    if (!selected || !props.onProgress) return;
    const controller = new AbortController();
    setTime(undefined);
    void api<PieceTime>(`/progress/pieces/${selected}/time`, {
      signal: controller.signal,
    })
      .then(setTime)
      .catch(() => {});
    return () => controller.abort();
  }, [selected]);
  const remember = (pieceId: string) => {
    try {
      localStorage.setItem("chopin-learning-piece", pieceId);
    } catch {
      /* Server also remembers the choice. */
    }
    props.onPieceChange(pieceId);
    setSelected(pieceId);
  };
  useEffect(() => {
    let live = true;
    void api<{ selected_piece: string; pieces: LessonChoice[] }>("/learning")
      .then((value) => {
        if (live) {
          setChoices(value.pieces);
          remember(value.selected_piece);
        }
      })
      .catch(props.onError);
    return () => {
      live = false;
    };
  }, []);
  async function select(pieceId: string) {
    if (switching || pieceId === selected) return;
    setSwitching(true);
    try {
      const value = await api<{ selected_piece: string }>(
        "/learning/selection",
        json("POST", { piece_id: pieceId }),
      );
      remember(value.selected_piece);
    } catch (error) {
      props.onError(error);
    } finally {
      setSwitching(false);
    }
  }
  return selected ? (
    <>
      <LearningWorkspace
        key={selected}
        {...props}
        pieceId={selected}
        choices={choices}
        switching={switching}
        onSelect={select}
      />
      {props.onProgress && (
        <section className="content">
          {time && (
            <p>
              {duration(time.recorded_seconds)} recorded ·{" "}
              {duration(time.focused_seconds)} estimated focused practice for
              this piece
            </p>
          )}
          <TouchButton onClick={() => props.onProgress?.(selected)}>
            View piece Progress
          </TouchButton>
        </section>
      )}
    </>
  ) : (
    <section className="content">
      <p>Loading Learning…</p>
    </section>
  );
}
