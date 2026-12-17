# Scores, repertoire and digital references

The starter catalogue contains **44 Chopin works**. Add any composer, genre or collection. You can link a movement to its parent work while keeping its own recordings, score and Learning progress.

## Learnt repertoire

On Linux, a **Learnt** bookmark appears on cards with a saved personal learning level or the **Largely forgotten** flag. You can edit either in the piece editor. Learning lesson progress is tracked separately.

Score Library initially selects **Chopin** and **Learnt**. Composer choice persists. Choose **All** in the status row to see every status for the selected composer or **Clear all** for the whole catalogue. Search, composer, genre, status and score tags work together. Multiple tags match any selected tag.

Choose **Show more filters** to see all repertoire statuses. **Planned** shows the full plan, including works marked **Next**, while **Next** shows just the immediate priorities. **Unplanned** is the default for new works and includes entries previously labelled **To explore**. Set a work's priority or return it to **Unplanned** in **Edit**.

## Performance summary

Linux score cards show the recording date, strict pitch score, reference coverage, reference quality and inferred quarter-note tempo for the **Best complete take**. The highest pitch score wins, with ties going to the most recent performance. The pitch score combines pitch precision and recall. Tempo is a separate estimate in BPM and may be unavailable.

Eligible takes must meet Analysis’s whole-piece pitch assessment requirements, including healthy capture, reliable alignment from the start to the end of a verified reference and at least 95% score coverage. When the Library loads its performance summaries, it saves the winning analysis ID in the local database for future comparisons. Timeline edits, recording deletion and reference revisions can invalidate a benchmark. The next summary refresh selects the best remaining take or shows **No scored complete take yet**. Open **Edit** on the card for personal notes, levels, intentions, liking, forgotten status and favourites.

In **Recordings Library**, open a piece to see saved pitch scores for recordings with retained audio, including passages and scores based on unreviewed digital scores. Scores are ordered highest first, with the existing recording order preserved for ties. Check the score coverage to see how much of the digital copy aligned, and expand **Source used for this score** for the exact stored provenance. A pitch score based on an unreviewed reference carries a caveat about edition and note review. **Refresh recordings** rechecks audio and saved analyses. A score shown for personal review does not award an automatic piece level. Open **Listen to recording** to choose **Original** or **Enhanced** for retained microphone and recorded piano audio once local processing finishes. The download uses the selected version.

## PDF scores

The library has slots for ten Paderewski volumes and a separate Schott edition for the Raindrop Prelude. The [Schott installation](SOURCES.md#schott-raindrop-prelude) opens directly to the music and supplies four page links. Score files are not bundled or downloaded on ordinary startup. The explicit acquisition scripts and the dated local collection inventory are documented in [Sources](SOURCES.md).

Obtain a PDF through permitted access or use your own copy. Library → the relevant volume → Import PDF opens a file chooser. Files are checked for PDF format, encryption and pages, assigned generated storage names and stored outside Git. The upload limit is 50 MiB. PDF.js and its workers are bundled locally. Imported PDFs must still be trusted documents; this is not a malware scanner.

For each piece, use its edit button to set the first and last **PDF page, counted from 1**, inclusive. Include covers in this count. The printed first-page label is separate text and is never a PDF index. Both range endpoints must be supplied together. Without a range, the viewer exposes the whole volume. Replacing a PDF may change pagination: recheck linked pieces and page maps.

Title, composer, genre, opus, key, collection, parent work, linked volume, notes, favourite, learning status, personal mastery, liking, forgotten flag, intention and preferred-edition text are editable. Use Score editions & volumes to add a named source with provenance. Practice opens at the piece's first configured PDF page or page 1 without a range. Zoom, crop and page layout are saved per piece. Learning uses lesson-controlled navigation.

At startup, Linux Practice picks a random piece from the Learnt repertoire. If there are no Learnt pieces, it restores the last selected piece if it is still in the Library. When reconnecting to a recording, Practice opens with the recording’s current piece.

## Digital references

Linux Practice selects one MusicXML score per piece for recognition, following,
digital score reading and new analysis. A reviewed score takes precedence. An
active Studio approval, matching edition and creation date break ties. Uncertain
matches can leave passages unidentified or unscored. Automatic turns on an
unreviewed score require the Live controls opt-in.

The score card and **Digitize/Review score** show the preferred copy for visual
review. A reviewed Learning pitch and attack study takes precedence over an
unreviewed full score there. Practice continues to use its timed MusicXML where
available. Superseded files are archived, and saved analyses retain their
original provenance. [Digital Score Studio](DIGITAL_SCORE_STUDIO.md)

A PDF scan does not provide symbolic notes. Library → **Machine references** already supports MusicXML/XML/MXL import, source/edition/quality review, symbolic preview and corrections to the analysis-note representation. Imports begin as **Unreviewed digital scores**. Mark a score **Reviewed** after checking the full musical content against the intended printed edition. Previous analysis-note snapshots are retained when editing notes, while the source MusicXML download and preview retain the imported source representation.

Confirmed session passages can also be saved as reusable labelled MIDI references. They can help identify a piece, but do not establish score measures or qualify as a verified score. [Implementation scope](LIMITATIONS.md)

The recorded 2026-10-30 acquisition supplied unreviewed MusicXML for 42 of the 44 works; B.46 and Sostenuto B.133 were missing. It also left three exact requested printed-score gaps: Schott Raindrop, B.150 and B.133. This is a dated acquisition result, not a check of today's installation. [Sources and provenance](SOURCES.md)

## Page links and Learning

Pieces with a registered Learning lesson show **Open in Learning** on their cards.
This selects that piece's saved lesson without starting an attempt. Availability
comes from the Learning catalogue, independently of the Library's editable learning
status or personal mastery. Every new Learning piece must use its Library piece ID
so this link appears automatically; see [Adding another piece](LEARNING.md#adding-another-piece).

Eligible cards also offer **MIDI read-through**. It opens a separate
MIDI read-through and note review to check the digital counterpart against a
verbatim reading from your Paderewski copy. Opening it leaves the selected
Learning lesson in place. [Score certification guide](LEARNING.md#score-certification)

Measure-to-PDF-page links support experimental automatic turning. Use **Calibrate page** beside the PDF or the page-map editor under Machine references. The reviewed link manifest covers exact source fingerprints and deliberately withholds incompatible boundaries. [Following guide](AUTO_PAGE_TURNING.md) · [Reviewed links](REVIEWED_PAGE_LINKS.md)

Learning uses separately reviewed lesson plans and edition-bound pitch/attack counterparts. The packaged Aeolian Harp, Heroic and Nocturne plans remain available. [Learning guide](LEARNING.md)

## Digitize and review a score

Choose composer, repertoire status and genre independently. Multiple selected score tags match any selected tag. Clear all restores the whole catalogue. Add a piece before acquiring its PDF, or create a named edition and link the work to its volume. [Digital Score Studio](DIGITAL_SCORE_STUDIO.md)
