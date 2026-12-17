import type { Piece, Volume } from "./api";

export const chopin = "Frédéric Chopin";
export const knownComposers = [
  chopin,
  "Franz Liszt",
  "Sergei Rachmaninoff",
  "Ludwig van Beethoven",
];
export const tags = [
  "Favourites",
  "Score available",
  "No PDF",
  "Digital reference available",
  "Practice-ready",
  "Needs score review",
  "OMR discrepancies",
  "Learning-ready",
  "Recordings available",
] as const;
export type Tag = (typeof tags)[number];
export const learnt = (p: Piece) => p.mastery != null || Boolean(p.forgotten);
const unplannedStatus = "To explore";

export function repertoireStatusLabel(status: string) {
  return status === unplannedStatus ? "Unplanned" : status;
}

function matchesRepertoireScope(piece: Piece, scope: string) {
  switch (scope) {
    case "All":
      return true;
    case "Learnt":
      return learnt(piece);
    case "Planned":
      return (
        piece.practice_status === "Planned" || piece.practice_status === "Next"
      );
    default:
      return repertoireStatusLabel(piece.practice_status) === scope;
  }
}

export function libraryMatches(
  p: Piece,
  composer: string,
  genre: string,
  status: string,
  search: string,
  selected: Tag[],
  pdf: Volume | undefined,
  lessons: string[],
  recordings: Set<string>,
) {
  const matches: Record<Tag, boolean> = {
    Favourites: Boolean(p.favourite),
    "Score available": Boolean(pdf?.filename),
    "No PDF": !pdf?.filename,
    "Digital reference available": Boolean(
      p.digital_copy_quality === undefined
        ? p.reference_count
        : p.digital_copy_quality,
    ),
    "Practice-ready": Boolean(p.verified_reference_count),
    "Needs score review": Boolean(
      p.omr_pending ||
      (p.provisional_reference_count && !p.verified_reference_count),
    ),
    "OMR discrepancies": Boolean(p.omr_issues),
    "Learning-ready": lessons.includes(p.id),
    "Recordings available": recordings.has(p.id),
  };
  return (
    (!composer || p.composer === composer) &&
    (!genre || p.genre === genre) &&
    matchesRepertoireScope(p, status) &&
    (!selected.length || selected.some((tag) => matches[tag])) &&
    [
      p.title,
      p.composer,
      p.opus,
      p.genre,
      p.musical_key,
      p.collection,
      p.catalogue_path,
    ]
      .join(" ")
      .toLocaleLowerCase()
      .includes(search.trim().toLocaleLowerCase())
  );
}

export function newPiece(composer: string): Piece {
  return {
    id: "",
    title: "",
    composer: composer || chopin,
    genre: "",
    opus: "",
    musical_key: "",
    volume_id: null,
    start_page: null,
    end_page: null,
    printed_page: "",
    favourite: 0,
    practice_status: unplannedStatus,
    notes: "",
    view: "{}",
    catalogue_path: "",
    mastery: null,
    liking: 0,
    forgotten: false,
    intent: unplannedStatus,
    preferred_edition: "",
    reference_count: 0,
  };
}
