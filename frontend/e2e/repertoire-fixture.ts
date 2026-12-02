import type { Page } from "@playwright/test";
import type { Piece } from "../src/api";

/** Give each test its own Learnt repertoire without editing the shared test database. */
export async function setLearntPieces(
  page: Page,
  mastered: string[],
  forgotten: string[] = [],
) {
  await page.route("**/api/library", async (route) => {
    const response = await route.fetch();
    const library = await response.json();
    const pieces = library.pieces.map((piece: Piece) => ({
      ...piece,
      mastery: mastered.includes(piece.id) ? 2 : null,
      forgotten: forgotten.includes(piece.id),
    }));
    await route.fulfill({ response, json: { ...library, pieces } });
  });
}
