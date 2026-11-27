# Scores, repertoire and digital references

Reviewed against the working tree on 2026-11-12. The catalogue contains **44 Chopin works**, grouped by composer, genre and opus/catalogue number. It is a personal starter repertoire, not a complete catalogue of Chopin or of every work in the source volumes.

## Learnt repertoire

On Linux, a **Learnt** bookmark appears on cards with a saved personal learning level or the **Largely forgotten** flag. You can edit either in the piece editor. Learning lesson progress is tracked separately.

The Library starts in **Score Library** with **Learnt** selected. Choose **All** to show the current catalogue. Both views also apply the search and the selected Library filter. A complete Chopin catalogue and a separate **Whitelisted** view are [planned](TODO.md#scores-editions-and-comparison).

## Performance summary

Linux score cards show the recording date, strict pitch score, reference coverage, reference quality and inferred quarter-note tempo for the **Best complete take**. The highest pitch score wins, with ties going to the most recent performance. The pitch score combines pitch precision and recall. Tempo is a separate estimate in BPM and may be unavailable.

Eligible takes must meet Analysis’s whole-piece pitch assessment requirements, including healthy capture, reliable alignment from the start to the end of a verified reference and at least 95% score coverage. When the Library loads its performance summaries, it saves the winning analysis ID in the local database for future comparisons. Timeline edits, recording deletion and reference revisions can invalidate a benchmark. The next summary refresh selects the best remaining take or shows **No scored complete take yet**. Open **Edit** on the card for personal notes, levels, intentions, liking, forgotten status and favourites.

In **Recordings Library**, open a piece to see saved pitch scores for recordings with retained audio, including passages and scores based on unreviewed digital scores. Scores are ordered highest first, with the existing recording order preserved for ties. Check the score coverage to see how much of the digital copy aligned, and expand **Source used for this score** for the exact stored provenance. A pitch score based on an unreviewed reference carries a caveat about edition and note review. **Refresh recordings** rechecks audio and saved analyses. A score shown for personal review does not award an automatic piece level. Open **Listen to recording** to choose **Original** or **Enhanced** for retained microphone and recorded piano audio once local processing finishes. The download uses the selected version.

## PDF scores

The library has slots for ten Paderewski volumes and a separate Schott edition for the Raindrop Prelude. The [Schott installation](SOURCES.md#schott-raindrop-prelude) opens directly to the music and supplies four page links. Score files are not bundled or downloaded on ordinary startup. The explicit acquisition scripts and the dated local collection inventory are documented in [Sources](SOURCES.md).

Obtain a PDF through permitted access or use your own copy. Library → the relevant volume → Import PDF opens a file chooser. Files are checked for PDF format, encryption and pages, assigned generated storage names and stored outside Git. The upload limit is 50 MiB. PDF.js and its workers are bundled locally. Imported PDFs must still be trusted documents; this is not a malware scanner.

For each piece, use its edit button to set the first and last **PDF page, counted from 1**, inclusive. Include covers in this count. The printed first-page label is separate text and is never a PDF index. Both range endpoints must be supplied together. Without a range, the viewer exposes the whole volume. Replacing a PDF may change pagination: recheck linked pieces and page maps.

Title, genre, opus, key, linked volume, notes, favourite, learning status, personal mastery, liking, forgotten flag, intention and preferred-edition text are editable. Preferred-edition text does not edit a volume's bibliographic metadata or establish edition equivalence. Practice opens at the piece’s first configured PDF page, or page 1 without a range, whenever the score is opened, Practice is re-entered or the browser is reloaded. The last viewed page does not choose the opening page. Zoom, crop and one/two-page reading preferences remain saved independently per piece. Learning retains its lesson-controlled navigation. A full bibliographic/edition editor and comprehensive volume indexing remain future work.

## Digital references

**Reviewed digital scores** have been checked against their stated edition.
When at least one is available, Linux Practice uses only the reviewed scores
for piece recognition, following, digital score reading, fresh activity
analysis and take comparisons.
An uncertain match can still leave the passage unidentified or unscored.
Unreviewed scores for that piece remain in **Machine references & page maps**
as **legacy backups**. They can be opened directly from the reference manager.
Saved analyses retain their original provenance. Where no reviewed score is
available, unreviewed scores can still support recognition and personal review.
Automatic turns on those scores require the Live controls opt-in.

A PDF scan does not provide symbolic notes. Library → **Machine references** already supports MusicXML/XML/MXL import, source/edition/quality review, symbolic preview and corrections to the analysis-note representation. Imports begin as **Unreviewed digital scores**. Mark a score **Reviewed** after checking the full musical content against the intended printed edition. Previous analysis-note snapshots are retained when editing notes, while the source MusicXML download and preview retain the imported source representation.

Confirmed session passages can also be saved as reusable labelled MIDI references. They can help identify a piece, but do not establish score measures or qualify as a verified score. [Implementation scope](LIMITATIONS.md)

The recorded 2026-10-30 acquisition supplied unreviewed MusicXML for 42 of the 44 works; B.46 and Sostenuto B.133 were missing. It also left three exact requested printed-score gaps: Schott Raindrop, B.150 and B.133. This is a dated acquisition result, not a check of today's installation. [Sources and provenance](SOURCES.md)

## Page links and Learning

Pieces with a registered Learning lesson show **Open in Learning** on their cards.
This selects that piece's saved lesson without starting an attempt. Availability
comes from the Learning catalogue, independently of the Library's editable learning
status or personal mastery. Every new Learning piece must use its Library piece ID
so this link appears automatically; see [Adding another piece](LEARNING.md#adding-another-piece).

Eligible cards also offer **Score certification**. It opens a separate
MIDI read-through and note review to check the digital counterpart against a
verbatim reading from your Paderewski copy. Opening it leaves the selected
Learning lesson in place. [Score certification guide](LEARNING.md#score-certification)

Measure-to-PDF-page links support experimental automatic turning. Use **Calibrate page** beside the PDF or the page-map editor under Machine references. The reviewed link manifest covers exact source fingerprints and deliberately withholds incompatible boundaries. [Following guide](AUTO_PAGE_TURNING.md) · [Reviewed links](REVIEWED_PAGE_LINKS.md)

Learning uses a separate packaged, model-reviewed Aeolian Harp pitch/attack counterpart and requires the exact reviewed Paderewski PDF. It does not verify or replace the unreviewed reference used for general Practice. [Learning guide](LEARNING.md)

## Future score work

Automatic scan-to-MusicXML/OMR integration, complete edition-faithful transcription, coordinates for overlays on the original scan, missing-source acquisition and broader catalogue/bibliographic coverage remain deferred. Existing MusicXML import, reference-quality editing, page calibration and labelled MIDI references are implemented. See the consolidated [future-work checklist](TODO.md).
