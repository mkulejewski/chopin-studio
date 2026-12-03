export const UNREVIEWED_SCORE_NOTE =
  "This score has not been checked note by note against your printed edition.";

export function referenceEdition(edition: string) {
  return edition.replace(
    "provisional comparison with Paderewski required",
    "comparison with Paderewski pending",
  );
}

export function referenceLabel(quality?: string, count = 1) {
  const noun = count === 1 ? "score" : "scores";
  switch (quality) {
    case "learning":
      return "Learning-grade digital copy";
    case "provisional":
      return `Unreviewed digital ${noun}`;
    case "verified":
      return `Reviewed digital ${noun}`;
    case "rejected":
      return `Rejected digital ${noun}`;
    case "legacy":
      return count === 1 ? "legacy backup" : "legacy backups";
    default:
      return "Reference unavailable";
  }
}
