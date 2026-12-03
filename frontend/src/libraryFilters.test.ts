import { describe, expect, it } from "vitest";
import { chopin, libraryMatches, newPiece } from "./libraryFilters";

describe("Score Library filters", () => {
  const piece = {
    ...newPiece("Ludwig van Beethoven"),
    id: "moonlight",
    title: "Piano Sonata",
    genre: "Sonatas",
    opus: "27/2",
    collection: "Moonlight",
    practice_status: "Learning",
    favourite: 1,
  };
  const lessonIds = [piece.id];

  it("combines composer, genre, status and search with any selected tag", () => {
    expect(
      libraryMatches(
        piece,
        piece.composer,
        "Sonatas",
        "Learning",
        "moonlight",
        ["Score available", "Favourites"],
        undefined,
        lessonIds,
        new Set(),
      ),
    ).toBe(true);
    expect(
      libraryMatches(
        piece,
        chopin,
        "Sonatas",
        "Learning",
        "moonlight",
        ["No PDF"],
        undefined,
        lessonIds,
        new Set(),
      ),
    ).toBe(false);
    expect(
      libraryMatches(
        piece,
        piece.composer,
        "Études",
        "Learning",
        "",
        [],
        undefined,
        lessonIds,
        new Set(),
      ),
    ).toBe(false);
  });

  it("keeps a registered lesson separate from personal mastery", () => {
    expect(
      libraryMatches(
        piece,
        "",
        "",
        "All",
        "",
        ["Learning-ready"],
        undefined,
        lessonIds,
        new Set(),
      ),
    ).toBe(true);
    expect(
      libraryMatches(
        piece,
        "",
        "",
        "Learnt",
        "",
        [],
        undefined,
        lessonIds,
        new Set(),
      ),
    ).toBe(false);
  });

  it("finds a reviewed Learning study without an imported MusicXML file", () => {
    expect(
      libraryMatches(
        { ...piece, digital_copy_quality: "learning" },
        "",
        "",
        "All",
        "",
        ["Digital reference available"],
        undefined,
        lessonIds,
        new Set(),
      ),
    ).toBe(true);
  });
});
