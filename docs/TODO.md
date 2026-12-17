# Future work and acceptance checklist

Reviewed against the working tree on **2026-11-20**. Unchecked items below are documented plans, incomplete extensions or unverified acceptance work, not scheduled commitments. See [Roadmap](ROADMAP.md) for available workflows and [the earlier documentation review](IMPLEMENTATION_REVIEW.md) for historical context.

## Repository licensing

- [x] Add the [MIT License](../LICENSE) for original project software and
  documentation and document third-party terms in the [README](../README.md#license).

## Shared laptop validation

- [x] Put local validation in a single resource-capped systemd scope with CPU,
  memory, swap and process limits and lower scheduling priority.

## Linux Practice startup

- [x] Open in Practice with a random Learnt piece. Keep the current piece when reopening during a recording.

## Optional Linux interface usage study

- [x] Include the opt-in Linux [usage study](USAGE_STUDY.md) in the normal desktop
  launch. Persist the on/off switch in Settings and keep the report and clear
  controls backed by a separate local database.
- [x] Report control activations, foreground time by panel and completed paths,
  including starting a review and returning to the lesson inside Learning.
- [ ] Use frequent completed paths to identify and verify layout changes that
  reduce presses and screen changes.

## Piano LED lighting

- [ ] Add optional reactive lighting in Linux Practice so key LEDs follow the
  pianist's live MIDI performance.
- [ ] Add optional predictive lighting in Linux Learning using the reviewed
  passage and selected hand mode. Support different levels of adaptive help,
  keep unassisted recall cue-free and record cued attempts as assisted.

See the [LED lighting roadmap](ROADMAP.md#optional-piano-led-lighting).

## Multiplatform and standalone Android

- [x] Keep the musical engine and SQLite services shared. Inject device,
  rendering and durability contracts and compose the Linux implementation
  through its desktop runtime.
- [x] Retain preferred-device configuration and add generic input fallback,
  conservative device evidence and persistable user-confirmed profiles.
- [ ] Validate the Linux phase with real AP-470 USB reconnect, CC88 and release
  velocity, pedal commands, hardware playback and capture, long sessions and
  touchscreen interaction.

- [x] Build the standalone offline Kotlin/Chaquopy phone APK with an embedded
  React interface, bounded memory-only capture, landscape chunk notation,
  shared Learning and local Practice feedback.
- [x] Add explicit full-score Android content approval/export, independent
  manual learnt flags, and conflict-aware offline progress exchange with Linux.
- [ ] Complete the user's full-score Aeolian Harp approval and build with that
  production manifest. Repeat for each additional certified piece.
- [ ] Validate AP-470 and generic physical USB devices, cable/permission
  recovery, screen-lock recording, long sessions and the signed release path.
- [ ] Evaluate live position indication in phone scores, faithful measured
  transcriptions, private PDF/crop viewing, tablet/two-page layouts and
  Android audio enhancements.
- [ ] Consider optional local sync through the
  [Home Assistant roadmap](ROADMAP.md#optional-home-assistant-integration).

- [x] Document [Linux and Android capability differences](ANDROID_PORT.md#linux-and-android-differences)
  and require the comparison to be updated when platform capabilities diverge.

See [Android build, operation and acceptance](ANDROID_PORT.md).

## Completed Linux chunk map update

- [x] Compact the chunk map with responsive tiles, labelled bookmark icons for manual learnt flags and a shared action legend.
- [x] Use the same learnt status for the Linux bookmark and manual hidden recall. Let the bookmark clear learnt-review eligibility while preserving stage and take evidence.
- [x] Reopen completed chunks marked Unlearnt in teaching order, then resume the saved Linux Learning assignment.

## Completed saved-take alignment correction

- [x] Group tiny offsets between written chord notes in offline Linux Analysis so score-import rounding does not break full-take alignment or Audio Cleanup ranking. Existing analyses remain in history. Reanalyse older takes to use the corrected grouping.

## Saved microphone recognition

- [x] Suggest saved-take piece identity offline from microphone audio alone, or use it when MIDI gives an ambiguous match or sparse evidence. Apply to older takes with an undoable Sessions timeline rebuild.
- [ ] Validate piece suggestions on physical-piano and room recordings, including dense chords, heavy pedalling, noise and pieces outside the library. Evaluate live microphone recognition after saved-take validation.

## Completed Linux repertoire export

- [x] Refresh `exports/my-repertoire.md` on orderly shutdown with personal notes,
  practice time, current Analysis evidence and saved per-hand Learning progress.
  See the [repertoire export guide](PROGRESS.md#my-repertoire-export).

## Completed Score certification

- [x] Add independent, edition-bound MIDI read-through with live registration staves, inclusive measure ranges, a learned-range shortcut and review through a pause point.
- [x] Save measure-by-measure pitch comparisons, tentative score edit proposals and optional snapshots of Learning score corrections with the certification take.
- [x] Align live certification staves to the selected score range and provide note-level undo during capture and take-level undo after saving.
- [x] Show all hand-entered corrections together on both staves and navigate by changed measure. Cross out the original pitch and show the correction as a red notehead.
- [ ] Verify the workflow on a physical piano and touchscreen, including a slow two-staff read-through and a pause inside a chord or measure.

## Completed Practice restart correction (2026-11-19)

- [x] Replace the rigid twelve-onset opening-signature gate with chord-supported phrase evidence and anchored boundary checks, including rolled chords and earlier abandoned attempts.
- [x] Compare plausible forward score passages before splitting written theme returns; keep independent repeated edge evidence from mislabelling a partial take's endpoint.
- [x] Cover exact retake timestamps, early/full preceding takes, bass-first/treble-first rolled attacks, written returns, capture preservation, undo history and inherited Keep protection with synthetic regressions.
- [x] Correct the reported latest saved timeline with a revision-checked undoable edit and fresh per-take analyses; verify original capture files and historical analyses remain unchanged.
- [ ] Extend real-player acceptance across other pieces, ornaments, severe opening mistakes and repeat routes; estimates and reference-quality gates remain explicit.

## Completed Analysis chart readability update (2026-11-19)

- [x] Increase whole-piece chart lane height and add multiple aligned y-axis values/gridlines, with explicit BPM labels for local tempo and readable numeric scales for other measurements.
- [ ] Validate chart readability with physical touchscreen use; automated layout checks do not establish that acceptance.

## Completed connected Learning reviews (2026-12-14)

- [x] Offer each connected learned range and a score-order review of all learned ranges for the selected hand on Linux. Keep unlearnt gaps out of the recordings.
- [x] Show preset review ranges directly in the main Learning controls. Keep the **Review selected chunks** checklist collapsed until opened. Review only checked learned chunks, merging adjacent choices and skipping unchecked ranges.
- [x] Save each passage's MIDI and evaluation separately, and continue according to the routine's automatic continuation setting.
- [x] Let the final multi-passage result reopen every passage's staff comparison, note differences and MIDI in score order.
- [x] Add **Repeat selected review** after completion to record the same checked chunks again in score order.
- [ ] Check the passage selector and the transition between separated ranges with a physical touchscreen and piano.

## Completed review measure retries (2026-11-19)

- [x] Offer an opt-in browser-local mistake cue and retry of the affected review measure after key release. Retain saved preferences and keep the ordinary Learning auto-restart option separate.
- [x] Make review retake controls rewind to the affected measure and record continuously through the original end, without a separate Finish/Start step at the repaired bar; retain explicit whole-review restart and interrupted MIDI.
- [x] Keep retry/tail assessments separate from full-range build-backward passes, with explicit manual acceptance of a finished review sequence; preserve saved learning position, streaks, note rules and hand selection.
- [ ] Verify notification audibility, retry timing and measure location with the physical piano and speakers/headphones; automated fixtures do not establish device acceptance.

## Completed whole-piece overview (2026-11-18)

- [x] Add a full-width Analysis overview independent of the 24-group detail pages, with whole/half/quarter-piece scales, range navigation, selectable tempo/dynamics/duration/pedal/release lanes, measure means and ranges, and measure selection for detailed review.
- [ ] Validate overview readability and measure selection with physical touchscreen use and personal long performances; automated synthetic browser checks do not establish that acceptance.

## Completed startup updates

- [x] Queue a capped Linux frontend rebuild during use and apply it on the next launch after shutdown. Keep a working installed bundle and retry the queue after a failed rebuild.
- [x] Reuse the development terminal's Node.js and package manager paths for queued builds launched from the desktop menu.
- [x] Add executable `start.sh` in the project root, forwarding options to the existing launcher and resolving the project directory when started from elsewhere.
- [x] Recover Linux desktop launch when the default loopback port is occupied. Reuse the running instance or reserve an alternate port and open its address.

## Completed interface and following updates (2026-11-17)

- [x] Pre-render Learning PDF pages into the bounded cache during hidden recall so peeking and returning to visible study reuse warm pages without exposing the score.

- [x] Open Sessions with Audio cleanup collapsed, including after saving; retain explicit access to cleanup.
- [x] Automatically expand recognition on each entry to Practice Score fullscreen, with manual collapse available during the visit.
- [x] Label the panel **Live recognition** and hold automatic page movement when a backward opening match also fits a nearby returning theme. Distinguishing later notes can restore following; a genuine distinct restart still reacquires the opening.
- [ ] Validate recurring-theme holds and genuine restarts with physical piano performances; synthetic tests do not establish accuracy for every return, ornament or edition.

## Completed Practice and documentation updates (2026-11-15)

- [x] Add synchronized passage measurements and take comparison, explicit voice-role dynamics targets, ordered CC88 reconstruction and separate release-velocity evidence. See [Comparison](MUSICAL_COMPARISON.md).
- [x] Add measure history, recurring discrepancy review, recall retention evidence, separate technical objectives and attributed problem time. See [Progress](PROGRESS.md).
- [x] Add opt-in automatic opening of stable recognized pieces, distinctive short-attempt recognition, conservative mid-piece retry splits and repeated-location uncertainty.
- [ ] Validate the AP-470's actual CC88/note ordering, release range/calibration and voice-balance targets with controlled physical playing; synthetic regression tests do not establish device calibration.

- [x] Open Practice scores at the piece’s first configured PDF page instead of restoring the last viewed page; preserve saved zoom, crop and one/two-page preferences and Learning navigation. See [Library](LIBRARY.md).
- [x] Require updates to README, this checklist and relevant documentation for every project change in [agent instructions](../AGENTS.md).
- [x] Require automatic local commits for completed agent changes in [agent instructions](../AGENTS.md).

## Learning: additional content and authoring

### Next pieces to implement

User-requested priority order, recorded **2026-11-14**:

1. [ ] Mazurka, Op. 24 No. 2 in C major.
2. [ ] “Minute” Waltz, Op. 64 No. 1 in D-flat major.
3. [ ] Waltz No. 14 in E minor, Op. posth.

These are queued for implementation, not available Learning lessons. Each needs
the exact-edition musical-content and lesson-plan reviews described in
[Adding another piece](LEARNING.md#adding-another-piece), plus its Library
**Open in Learning** button.

Additional future Learning implementation, requested **2026-11-16** (the priority
order above is unchanged):

- [ ] Chopin: Nocturne in C minor, Op. 48 No. 1. Complete the exact-edition transcription audit, lesson-plan review and Learning integration checks before enabling automatic assessment.

### Other content and authoring work

- [x] Review and change file names for pieces in Learning, updating affected references while preserving piece IDs and saved progress. Implemented in `b8c0edd`; see [Learning file conventions](LEARNING.md).
- [x] Complete the Heroic Op. 53 Paderewski pitch/attack counterpart and occurrence-level model review: 181 measures, required graces, local ornament policies, automatic checks and downloadable attack study. See [Heroic review](heroic_polonaise_op53_learning.md). Independent musician and real-player acceptance remain outstanding.
- [x] Add Nocturne Op. 15 No. 1 with separate exact-edition musical-content and lesson-plan review, Library selection and authoritative-capture assessment. See [Nocturne review](nocturne_op15_no1_learning.md).
- [x] Continue the Linux Nocturne plan directly after hidden recall, with section connections, on-demand review across section changes and a review of learned passages at startup.
- [x] Use four-measure default chunks in the opening and return of Nocturne Op. 15 No. 1 on Linux, with a short cadence at 69–70 and a single 71–74 ending chunk. The routine editor shows the default-ranges button even when those ranges are already loaded.
- [ ] Add further lessons beyond the three registered pieces, with separate musical-content and lesson-plan review for each exact edition; the requested queue above remains open.
- [x] Create and review a Linux teaching plan from supported, visually approved single-part piano scores in the Library.
- [x] Confirm written grace attacks and explicit local ornament allowances in new lesson plans.
- [ ] Author special hand mappings, printed repeat traversal and other evaluation exceptions.
- [ ] Generate explicitly provisional algorithmic lesson/chunk proposals, with trusted advancement withheld until edition review.

## Learning: display and acquisition

- [x] Keep the active Learning staff and take controls above the scrolling options, including in Score fullscreen. Group preset reviews, practice settings and lesson tools into disclosures.

- [x] Advance the Linux Learning and Score Certification live staves at the last required note of each measure, including rolled chords. Keep upcoming pitches hidden during recall.

- [x] Show the aligned measure or barline for extra notes in finished Linux Learning results.

- [x] Let Linux Learning choose whether CC66 restarts a review from its beginning or retakes the current measure. Restart from the beginning is the default.

- [x] Put **Learning settings** by the main controls and allow **Omit note** in local reference corrections.

- [ ] Show only the assigned region of the original PDF, using chunk masks/crops; provide faithful digital excerpts and overlays on the scan. Full-page reading and passage-scoped live comparison staves already exist.
- [ ] Allow within-measure/note-level chunk boundaries and overlapping boundary drills. Current editable chunks use whole measures within the six reviewed sections.
- [ ] Add dedicated guided note-by-note acquisition with prompts, separate from complete-passage recall tests.
- [ ] Select individual voices within a staff. Right-hand, left-hand and both-hands modes already exist.
- [ ] Add harmonic annotations, fingering notes and silent-study tasks beyond the current textual chunk guidance.
- [ ] Offer an optional MIDI demonstration, excluded from evaluated input. Physical-piano playback in Practice is already available; Learning demonstration is not.

## Learning: practice strategies and feedback

- [x] Aeolian Harp: automatically continue backward review of the learned prefix from the last 2 to 4, 6 and up to the full learned span when continuation is enabled.
- [x] Linux build-backward review advances after a correct unassisted measure retry and offers manual sequence acceptance after a finished retry with note differences.
- [x] Start fresh unassisted recall after a finished score-assisted take in Linux Learning and Review when continuation is enabled.
- [ ] Extend expanding backward review to other Learning pieces, respecting their section order and connection strategies.

- [ ] Add random-start scheduling and generally editable connection strategies. Heroic already uses independent sections, backward coda acquisition and explicit transition drills.
- [ ] Extend the adaptive recall queue to randomized entry points, learned connections and independently reviewed digital scores outside authored lessons. Linux Progress already shows evidence-based due dates and separate self-assessed recall.
- [x] Prepare all learned passages in score order on opening or reopening Linux Learning. Offer the Nocturne ending as its full connected learned range, including measure 49.
- [ ] Suggest review after time away and offer configurable gap-based review startup. Opening Learning prepares the review without starting capture.
- [ ] Suggest adaptive chunk splits and workloads rather than relying on manual chunk editing.
- [ ] Automatically segment failed repetitions. Manual Finish, Restart take and middle-pedal repeat already exist.
- [ ] Add richer substitution explanations and evidence playback directly from each Learning discrepancy. Live alignment, final error lists, local reference corrections and reasoned personal note rules already exist.
- [ ] Add optional elementary rhythmic-order checks. Current Learning evaluates pitch attack order within staves; it does not grade elapsed rhythm, tempo, duration, dynamics or pedal.

Detailed scope and lesson prerequisites: [LEARNING](LEARNING.md), [Aeolian review](aeolian_harp_etude_op25_no1_learning.md), [Heroic plan](heroic_polonaise_op53_learning.md).

## Repertoire beyond Chopin

The first works were requested on **2026-11-16**. Each work is planned for
future introduction in **Practice only, or both Practice and Learning**.

- [ ] J. S. Bach: *The Well-Tempered Clavier*.
- [ ] Sergei Rachmaninoff: Prelude in G minor, Op. 23 No. 5.
- [ ] Franz Liszt: *Liebestraum* No. 3 in A-flat major.
- [ ] Franz Liszt: “Un Sospiro” Étude in D-flat major, S. 144 No. 3.
- [ ] Franz Liszt: “La Campanella” Étude in G-sharp minor, S. 141 No. 3.
- [ ] Franz Liszt: Hungarian Rhapsody No. 2 in C-sharp minor, S. 244 No. 2.
- [ ] Ludwig van Beethoven: “Moonlight” Sonata — all three movements.
- [ ] Wolfgang Amadeus Mozart: Piano Sonata No. 16 in C major, K. 545 (“Sonata facile”).

These are future repertoire tasks, not implemented catalogue entries or lessons.
Preserve score/reference source, licence and edition provenance. Any Learning
addition requires the full transcription audit and integration checks described
in [Adding another piece](LEARNING.md#adding-another-piece). The ordered Chopin
Learning queue above remains unchanged.

## Scores, editions and comparison

- [x] Open the Linux Library in **Score Library** with **Learnt** selected by default. Include largely forgotten pieces, show **Learnt** bookmarks and offer **All** for the full catalogue.
- [x] Show the best eligible complete take’s recording date, pitch score, reference coverage and inferred tempo on Linux Score Library cards. Save its analysis ID for future comparison. Keep personal notes, tags and self-assessment in the piece editor.
- [x] Automatically enhance saved Linux microphone and recorded piano audio, including older takes. Offer Original and Enhanced playback and downloads while keeping analysis on the source audio.
- [x] Show saved pitch scores in the Linux Recordings Library for both kinds of digital score, with coverage, source and an edition-review caveat for unreviewed scores. Rank audio recordings by descending score within each piece.
- [x] Select one preferred MusicXML score for Linux Practice and keep superseded files as historical evidence.
- [x] Include **Next** priorities in the **Planned** Score Library filter and offer a separate **Next** filter. Add **Unplanned** for new catalogue entries and existing works marked **To explore**.
- [ ] Add a **Whitelisted** view for the personal learning wishlist, initially populated with the original 44-work repertoire. Expand **All** to cover the full Chopin catalogue alongside works by other composers.
- [ ] Integrate a reviewed local OMR/scan-to-MusicXML workflow, retaining sources, corrections and unresolved notation. Importing externally prepared MusicXML already works.
- [x] Export standalone MusicXML for Nocturnes Op. 9 Nos. 1–2 and Op. 72 No. 1 with selected Paderewski corrections and a measure-specific change manifest.
- [ ] Complete the both-staff Paderewski audits for Op. 9 Nos. 1–2 and Op. 72 No. 1 before marking the revised scores as Reviewed. The scope is digital score references.
- [ ] Support faithful source-notation comparison/annotation, including exceptional tuplets, voices and expressive/editorial detail. Current comparison notation regenerates voices/durations and is not a facsimile edition.
- [ ] Map page/system/measure/note coordinates for highlights on the original scan; provide finer than integer-measure page anchors where a measure crosses a page.
- [ ] Expand catalogue coverage beyond the 44-work repertoire, complete volume/supplement indexing and provide a full bibliographic/edition editor. Preferred-edition text and reference-edition text are already editable.
- [ ] Consider confirmed per-piece/per-measure personal variants in general Practice comparison. Conservative adaptation labels exist; Learning has its own occurrence-specific personal rules, but Practice does not create an approved personal edition.

Sources: [Library](LIBRARY.md), [Comparison](MUSICAL_COMPARISON.md), [Nocturne pilot](NOCTURNE_EDITION_PILOT.md), [Following readiness](AUTO_PAGE_TURNING.md).

## Recognition, following and analysis

- [x] Rank complete audio takes by combined note, within-measure timing and written-dynamics evidence, adding available clipping/voicing evidence. Preserve incomplete comparisons and shortlist ties for listening rather than choosing newest audio; expose component scores. See [audio ranking](AUDIO_QUALITY_RANKING.md).
- [x] Recover missing written dynamic levels for Op. 9 Nos. 1–2 and Op. 72 No. 1 from fingerprinted native sources without rewriting installed references or promoting their quality.
- [ ] Calibrate musical-evidence ranking against pianist listening choices and real AP-470 velocity response; extend hairpin, articulation and pedal-intent evidence before treating those as graded criteria.
- [x] Recognize repeated full takes and later opening returns, assess each take independently, rank provisional candidates without capped-score ties, broaden error-tolerant retrieval and discard stale live restart context. See [recognition findings](RECOGNITION.md).
- [x] Rebuild complete source-derived digital scores and MIDI for Nocturnes Op. 9 Nos. 1–2 and Op. 72 No. 1, with both-staff inventories, tie handling and explicit first-edition/source-warning provenance. These remain provisional; full Paderewski pitch/notation audits and Learning integrations are not supplied by this export.
- [ ] Evaluate/integrate a specialist online follower such as Matchmaker against the existing custom baseline, with repeat/restart traversal and multiple-position hypotheses.
- [ ] Extend restart and repeated-theme handling to fuzzy multi-location tracking through ornaments, long attempts and explicit repeat structures. Unique exact six-chord contexts now support short mid-piece retries; repeated phrase locations remain explicitly uncertain. This is not a general repeat/ornament evaluator.
- [ ] Anchor following to the latest aligned note/beat rather than only the end of a matched reference span; use finer score positions for page boundaries.
- [ ] Benchmark large reference libraries and bound multi-hour offline-analysis memory. Capture and the live input queue are bounded; offline note extraction currently materializes a session's notes.

Sources: [Limitations](LIMITATIONS.md), [Following readiness](AUTO_PAGE_TURNING.md). Recognition similarity and technical pitch F1 already exist; neither establishes calibrated musical accuracy or interpretation quality.

## Audio and report integrations

- [ ] Implement sfizz and Pianoteq rendering adapters with supported vendor/version command contracts. Executable detection alone is implemented.
- [ ] Add arbitrary local LLM/provider adapters. Existing local reports are deterministic; OpenAI is the implemented optional cloud provider.

Sources: [Limitations](LIMITATIONS.md), [Architecture](ARCHITECTURE.md). FluidSynth rendering, microphone recording, physical-piano playback/audio-interface capture, WAV attachment and local/OpenAI report paths already exist.

## Content and musical review still needed

These are missing or unresolved assets/reviews from the recorded acquisition inventory, not absent import software. Recheck the target installation before acquiring or changing anything.

- [ ] Find suitable symbolic references for Waltz B.46 and Sostenuto B.133.
- [x] Add the Schott Raindrop score and link all four music pages to the existing provisional Practice reference. [Schott page map](SOURCES.md#schott-raindrop-prelude)
- [ ] Locate the exact requested printed scores for B.150 and B.133.
- [x] Repair/review the later part-numbering mismatch in Étude Op. 10 No. 12 through a separate scan-reviewed 84-measure counterpart and reference-specific page map; preserve the acquired original. See [counterpart audit](LIBRARY_COUNTERPART_AUDIT.md).
- [ ] Repair/review the conflicting references and eleven withheld page boundaries for Ballade Op. 23, Étude Op. 25 No. 10, Nocturne Op. 62 No. 1 and Waltzes Op. 69 No. 2 / Op. 70 No. 3. Recheck B.46's printed-only links when importing its reference. The Revolutionary Étude repair above does not resolve these other works.
- [x] Finish the user-narrowed nine-piece measured Practice batch: the four started audits plus Nocturne B.49, Polonaises Op.40 Nos.1–2, Waltz Op.64 No.2 and Revolutionary Étude Op.10 No.12. Every measure/both staves checked against pinned Paderewski scans; additive installation and edition-aware following completed. See [piece status and review limits](LIBRARY_COUNTERPART_AUDIT.md). The other 31 original candidates are deferred by the user; B.46/B.133 remain excluded. Full reference audits for Op.28 No.15 and B.150 remain deferred. Real-performance threshold calibration remains separate.
- [x] Preserve written grace attacks and grace chords during MusicXML ingestion; retain ornament metadata and withhold strict technical levels when ornament realization requires review.
- [x] Add additive, fingerprinted installation of completed scan audits and show the preferred digital copy on Library cards.

Sources: [Sources](SOURCES.md), [Reviewed page links](REVIEWED_PAGE_LINKS.md).

## Acceptance of implemented features

- [ ] Validate AP-470 connection/reconnection, all three physical pedals and actual repertoire following/page maps.
- [ ] Validate Linux Mint/Cinnamon touchscreen, on-screen keyboard, scaling and fullscreen on the real display, including Full HD.
- [ ] Validate physical-piano MIDI playback, USB-flash recording, microphone/audio-interface capture, cancellation, levels and routing. Compare original and enhanced playback by ear on piano recordings with different room noise and capture levels.
- [ ] Validate real beginner Learning performances, repeated figures, rolled chords, hand spans, selected-hand behavior and error localization; seek independent musical review.
- [ ] Run multi-hour wall-clock capture/CPU/disk-pressure checks and actual interruption/backup-restore acceptance. Accelerated timestamps do not establish a soak result.
- [ ] Validate the optional OpenAI adapter with an explicitly authorized real request; existing mocked contracts do not prove real-cloud success.

Use [ACCEPTANCE](ACCEPTANCE.md) for manual procedures. Do not mark these complete from source inspection or simulated tests.

## Already implemented: do not keep on the future list

- [x] 44-work repertoire, PDF import/viewer, explicit acquisition scripts, MusicXML/MXL ingestion, reference editing/quality labels, page calibration and reusable labelled MIDI references.
- [x] Candidate organisation, reversible timeline, grouped attempts, completeness labels, some aborted-opening splits, per-piece Saved sessions and progress history.
- [x] Strict pitch proxy and eligible technical levels/production suggestions, local tempo, conservative musical comparison, comparison PDF/MusicXML/JSON and session bundles.
- [x] Distinguish low hum and unrelated tonal noise from audible MIDI-matched piano before ranking complete microphone takes. Physical headphone/microphone verification remains open.
- [x] Optional microphone capture, audio-only cleanup at shutdown, manual Keep/Delete audio, separate Delete session and MIDI-guided inaudible-microphone exclusion after analysis.
- [x] Requested FluidSynth audio, physical-piano playback/optional interface capture, WAV attachment and local/explicit OpenAI reports.
- [x] Experimental live recognition/estimated following, provisional opt-in, page-turn blockers, manual override, configurable pedal controller, PDF caching and distinct app/score fullscreen.
- [x] Aeolian Learning chunks, full-passage pitch evaluation, automatic finish/continuation, saved progress, self-assessment, restart/pedal repeat, learned-prefix/selected-chunk review and startup review selection.
- [x] Per-hand Learning progress, live/hidden-recall staves, reference spelling/key signature, local reference corrections, personal note rules and daily Learning session groups.
- [x] Use completed both-hands Learning stages as a minimum for each separate hand, including existing profiles; preserve higher separate-hand progress and mode-specific repetition streaks/history.
- [x] Keep Peek at score visible across immediate Learning retakes, including pedal/automatic retries, while retaining assisted status and resetting visibility on fresh attempts or assignment changes.
- [x] Browser score-opening voice commands and Learning reason dictation.

## Architecture refactoring (2026-11-16)

- [x] Inventory the current source/imports/API entry points and establish a dedicated branch.
- [x] Complete domain, router and workspace extractions with compatibility checks.
- [x] Record synthetic performance measurements and add isolated browser validation and incremental CI.

See [Refactoring](REFACTORING.md) for current evidence and remaining work.
- [x] Consolidate analysis freshness across assessment, progress and audio review;
  cover reference changes, source status, discarded takes and whole-recording deletion.
- [x] Extract pure Learning and Practice domains with compatibility imports;
  retain distinct matching rules and controller safety boundaries.
- [x] Extract scoped HTTP routers without changing OpenAPI; centralize lookups/uploads.
- [x] Consolidate catalogue initialization and test fresh/schema-001/edited databases.
- [x] Fix failed timeline writes with tested atomic rollback of history and Keep flags.

- [x] Extract workspace/dialog/Learning/review components, shared response types,
  score gesture/fullscreen/following hooks and ordered styles without a redesign.
- [x] Profile 528 synthetic takes and 2,000-note comparisons; reduce duplicate
  progress reads, timing-neighbor work and response copying.
- [ ] Verify the authored GitHub Actions workflow in a hosted run after publication.
- [x] Add `.github/workflows/checks.yml` with backend Ruff/tests, frontend
  formatting/types/build and isolated browser jobs; hosted execution remains open above.

- [x] Allow explicit manual correctness for finished build-backward review takes, including score peeks, while preserving assistance and original pitch evidence.

- [x] Add default-on, browser-persisted automatic Learning page turns during visible study and active score peeks, using reviewed lesson alignment and preserving manual navigation.

Digital Score Studio supports versioned measure edits, adjacent measure splits and merges, Practice approval and explicit same-edition Learning migration for supported notation. Open work includes printed repeat traversal for new lessons and exact PDF region mappings where engine coordinates are available. [Implementation](DIGITAL_SCORE_STUDIO.md)

- [x] Start OMR or a versioned MusicXML review from **Digitize/Review score** on each Score Library card. Track digitization jobs and resume current reviews in **Score Review**.
- [x] Review the best copy per piece, including the Nocturne's Learning study, and allow removal of idle digitization jobs from the working list.
- [x] Require a capped Linux frontend rebuild after application changes and verify the desktop assets when installing them.
- [x] Let the Score Library filters collapse to **All** and **Learnt**.

- [x] Engrave full pages in Digital Score Studio, preserve note selection across measures, and handle the nearly zero layout spacing that blocked the Nocturne Op. 15 No. 1 candidate.

- [x] Discover user-local OCR installations and document a separate private audit workspace. [Engine setup](OMR_ENGINE_SETUP.md) · [Audit workspace](DIGITAL_SCORE_STUDIO.md#resuming-the-isolated-catalogue-audit)

## Linux Progress workspace

- [x] Add journal-derived time estimates, manual time, local date ranges and dated exports.
- [x] Add per-piece development, occurrence-specific problem exposure, context-sensitive resolution, score review links, and targeted Practice entry.
- [x] Record personal assessment edits, objective observations and cross-piece links, adaptive recall due dates, and configurable Practice Suggestions.
- [ ] Extend automatic problem detection to reliable articulation, pedal and written dynamic targets, and improve ornaments and alternate repeat paths.
- [x] Save user-defined multi-problem passage groups. Link uniquely matching local occurrences across compatible reference revisions.
- [ ] Add richer automatic passage grouping, broader reference-revision reconciliation and explicit manual attempt markers.
- [ ] Extend compact Android Progress summaries and consider a user-controlled Home Assistant integration.
