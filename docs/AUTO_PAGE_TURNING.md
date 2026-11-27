# Automatic page turning: readiness review, 2026-11-03

Linux follows only reviewed references for a piece whenever one is available.
The opt-in for following unreviewed digital scores applies to pieces where
there is no reviewed reference. Automatic turns still require a stable match
and usable page links for the selected reference.

The MIDI-to-page pipeline exists and can be exercised with simulated MIDI. The ordinary library is not yet configured for dependable automatic turns through complete works. A PDF image cannot supply playable note/measure information by itself.

The page-map snapshot below was superseded later on 2026-11-03: the [visual page-link review](REVIEWED_PAGE_LINKS.md) recorded 193 installed links across the 41 available works, including three range corrections. Eleven boundaries were withheld because of incompatible reference structure/numbering. Reference quality and live settings were not changed. The 2026-11-12 documentation review checked the current code and manifest, not the ordinary library or its saved settings.

The later [Schott Raindrop page review](SOURCES.md#schott-raindrop-prelude) maps PDF pages 4–7 to measures 1, 24, 48 and 68 of the existing provisional reference. Automatic turning still uses the standard confidence and provisional-following controls.

## Historical library snapshot before page-link application

Read-only inspection of the ordinary local database on 2026-11-03 found:

- 42 symbolic references, all marked provisional. Every reference contains measure numbers, but agreement with the displayed printed edition has not been established by this review.
- 41 works with page maps, each containing exactly one opening-page link. There are no later-page boundaries to follow.
- Live recognition and automatic turning enabled; provisional following disabled; no piece pinned. Consequently these provisional references cannot currently request automatic turns.
- Waltz B.133 (Sostenuto) and Waltz B.46 have no symbolic reference.

The database, reference quality, page links, and live settings were left unchanged. This is a snapshot of the saved database, not an assertion about every future running session.

## What the implementation does

`LiveFollowing` consumes note-on events from a separate MIDI queue. It keeps up to 32 recent onset groups within a 512-note cap and runs recognition at most twice per second. The recognizer searches the reference's sequence of highest pitches per onset, then combines melody similarity with chord-pitch overlap. Reference notes carry MusicXML measure numbers; the end of the matched reference span supplies the estimated current measure. After a confident current match supplies reliable timing anchors, tempo can carry the estimated measure through recognition gaps. This continuation is labelled estimated and limited to 30 seconds or eight measures; three seconds without note input pauses it until a fresh match.

A match ordinarily needs eight onset groups; distinctive six/seven-onset attempts require at least four distinct top pitches, 95% melodic similarity, 80% chord overlap, complete query coverage and a stronger piece-identity margin. Repeated phrases retain alternative locations and cannot establish stable position. A recent eight-onset suffix can reacquire a mid-piece restart without waiting for old phrase context to leave the rolling window. Stable following requires three consistent same-piece estimates, forward/nondecreasing progression of at most 16 measures, similarity at least 0.75, coverage of at least 80% of the input window, and inclusion of the latest input. A page request additionally needs similarity at least 0.9 and either a verified reference or explicit provisional-navigation opt-in. Similarity is not a calibrated probability of correct position. Estimated continuation uses the last match at similarity 0.9 or above and the same reference-quality/page-map gates; its decaying similarity is not a new recognition result.

The selected PDF page is the most recent mapped boundary whose measure is no greater than the estimate. The browser polls approximately every 1.1 seconds. Manual navigation suppresses automatic movement for ten seconds; calibration also pauses it. Requests for other works do not switch the displayed piece automatically: open the recognised work or select/pin it first.

Two-page view puts the requested page on the left even if it was already visible on the right. Manual buttons, arrow keys, swipe and configured pedal next/previous commands advance one page. Browser voice commands open a matching score; voice next/previous commands are not implemented. The right page previews the next page; there is no predictive early page turn.

## Preparing one work for live following

1. Choose the work, open its actual PDF and check its start/end page range. Pin that work in Live controls to avoid competing work identities during the first trial.
2. Compare the symbolic reference with the printed score: pickup numbering, edition differences, ornaments, repeat endings, and the measure numbering at each page boundary. Keep it provisional unless it has actually been verified. Provisional following is an explicit option for a trial, not reference verification.
3. Use **Calibrate page** to enter the first measure on every PDF page. The link must use the symbolic reference's measure numbering. Where a measure crosses a printed page boundary, the existing integer measure-to-page map cannot represent the exact mid-measure boundary; choose and document a conservative boundary or extend the map to beat/onset positions.
4. Enable recognition and automatic turns, then verify the displayed measure against a known MIDI take, followed by a live MIDI trial. Watch page transitions, rather than just whether a piece is identified. Keep manual navigation available.

## What remains before dependable playing

- Validate references and complete page maps for the works to be played. MusicXML from another edition does not automatically give the scanned PDF's pagination. Neither PDF raster preloading nor tempo inference fills in these links.
- Validate continuous position on real performances: page-boundary measures, slow passages, rubato, grace notes, rolled chords, wrong/missing notes, left/right-hand-only practice, and input latency. Measure false turns, late turns and recovery times.
- Improve continuity and ambiguity handling within a work. Current matching searches a recent phrase globally and reports identical-reference phrase alternatives, including matches with input errors; it does not retain a full multi-hypothesis repeat-aware traversal. A unique recent suffix can reacquire a backward restart, followed by normal stability checks. Note grouping and the highest-note fingerprint are sensitive to asynchronous chords and ornaments.
- Use the latest aligned note/beat as a position anchor, rather than assuming the end of a best matching reference span is always the played position. Evaluate a dedicated online score follower with explicit repeat/restart recovery against this baseline before relying on automatic turns.
- Validate physical AP-470 MIDI input and the actual display over full practice sessions. The implemented follower uses MIDI note events; acoustic audio alone does not provide score following.

Synthetic tests exercise the pipeline and UI; they do not establish accuracy on the imported Chopin catalogue. Check the actual edition and page map before relying on automatic following.

Tempo is always score-relative quarter notes/minute (♩), using score-onset differences divided by elapsed seconds. Bass attack density is not treated as the beat: a bass sounding once per 4/4 bar and twice per bar can produce the same tempo. Compound-time dotted-quarter tempo is a different unit; the display continues to use quarter notes.


## Conservative estimated turns and tempo checks

Unconfirmed tempo-based turns now retain one full measure in single-page view or two measures in two-page view, then require a two-second dwell. They never reverse a page confirmed by notes or advance more than one page beyond that confirmation. Confirmed requests persist through estimate ticks so browser polling cannot miss them. Note-confirmed turns keep their existing confidence/reference gates.

Local tempo slopes outside a factor of 1.75 of the phrase's median are withheld from the prediction curve. If bass and whole-score timing disagree by approximately a factor of two, the estimate is labelled ambiguous and prediction is suspended. These guards reduce repeated-accompaniment alignment errors; they do not certify tempo or the provisional references. Extrapolation uses the lower of the phrase median and the most recent retained local tempo.

## Open-score context

The currently opened score is supplied independently of the manual piece pin. Live recognition still searches the catalogue, so a recognised different work takes precedence. If identity is unknown/ambiguous, the display says “assuming open score (unconfirmed)” with no invented measure or confirmed-match confidence. A trusted prior timing anchor can still continue within its existing limits; an assumed identity by itself cannot request a page turn.

New recordings journal the open-score context at start and when it changes. Offline organisation can assign an otherwise unidentified activity to that score only if its interval has a single consistent context. The assumption is explicit, remains incomplete, and requires review before automatic audio-retention eligibility. Recordings without context markers retain the previous behaviour.


The score toolbar includes **Auto turns: on/off** in both ordinary and score fullscreen views. Turning it on also enables live recognition; reference-quality gates and manual-navigation cooldowns still apply. **App fullscreen** keeps the complete application visible. **Score fullscreen** carries floating live controls inside the fullscreen score layer and opens recognition automatically on each entry. **Hide recognition** collapses it for that visit; expanding recognition does not resize the PDF. **Clear score** clears the selected score and its open-score context while leaving library files intact.

Practice Live controls includes **Automatically open the recognised piece**, off by default. Enabling it enables recognition. Only stable, non-assumed matches with similarity at least 0.8 and no repeated-location ambiguity open a score; this does not enable automatic page turns. Manual piece selection remains available.

### Returning themes and apparent restarts

A later theme can resemble the opening without being a new take. Before accepting a backward live match, following compares the played phrase with references from eight measures before the last stable position through sixteen measures after it. A continuing match with at least 80% query coverage, the latest notes matched, similarity at least 0.75 and within 0.08 of the backward candidate holds the page. The panel reports “Returning theme may resemble the opening; holding the page until position is clear.” It withholds a confirmed measure and tempo extrapolation rather than calling that phrase a restart. Distinguishing notes can restore a stable later position; a distinct genuine restart can still reacquire the opening. Silence/context resets clear the continuity position.

This bounded check is conservative, not a full repeat-navigation model. Exact repeats, distant jumps, edition differences and strongly altered themes can remain uncertain. Use manual page navigation while the position is unclear. This live safeguard does not change saved take segmentation, capture or assessment.

Reviewed Practice counterparts with corrected bar layouts carry edition-specific page boundaries. Live following uses that matched reference map while the stored legacy calibration remains unchanged, and honors subsequent explicit calibration. Invalid review metadata or a different selected PDF withholds those turns. Direct and tempo-estimated following use the same mapping; saved calibration is preserved. See [counterpart audit](LIBRARY_COUNTERPART_AUDIT.md).
