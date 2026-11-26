export const PRACTICE_GRADE_NOTE =
  "This copy has not been checked note by note against your printed edition.";

export function referenceEdition(edition: string) {
  return edition.replace(
    "provisional comparison with Paderewski required",
    "comparison with Paderewski pending",
  );
}

export function referenceGrade(quality?: string, count = 1) {
  const noun = count === 1 ? "copy" : "copies";
  switch (quality) {
    case "provisional":
      return `Practice-grade digital ${noun}`;
    case "verified":
      return `Learning-grade digital ${noun}`;
    case "rejected":
      return `Rejected digital ${noun}`;
    default:
      return "Reference unavailable";
  }
}
