# Chopin Studio

Chopin Studio is a piano practice companion that runs on your own computer. Read sheet music, record a practice session, revisit individual attempts and work on memorizing a piece in one place. You can start recording without choosing a piece or naming a file.

The application is designed for Linux Mint, a touchscreen and a Casio AP-470 connected by USB MIDI. Its library focuses on Chopin. Other MIDI devices can be selected in Settings, though compatibility needs checking on the actual instrument.

Future repertoire expansion includes Bach's *Well-Tempered Clavier*, Rachmaninoff's Prelude Op. 23 No. 5, selected Liszt works, all three movements of Beethoven's “Moonlight” Sonata, and Mozart's Piano Sonata in C major, K. 545 (“Sonata facile”). Each may be introduced in Practice only or in both Practice and Learning. See the [repertoire to-do list](docs/TODO.md#repertoire-beyond-chopin) for the requested works and review requirements.

Chopin's Nocturne in C minor, Op. 48 No. 1 is also planned for future Learning implementation; see the [Learning content to-do list](docs/TODO.md#next-pieces-to-implement).

Deferred Linux work includes optional LED key lighting that reacts to played notes in Practice and cues upcoming notes in Learning with adjustable, adaptive assistance. [LED lighting roadmap](docs/ROADMAP.md#optional-piano-led-lighting)

Recording, score reading, session review, progress tracking and a dedicated Learning workspace are implemented. Project progress is measured by implemented features and their validation. Live recognition and score following provide similarity and position estimates; performance analysis remains experimental. Physical piano, microphone and touchscreen acceptance is still incomplete; see [current limitations](docs/LIMITATIONS.md).

## What you can do

### Record your practice

On Linux, Chopin Studio opens in **Practice** with a random piece from the Score Library’s **Learnt** list, including pieces marked largely forgotten. If that list is empty, Practice uses the last selected piece when available. Reopening during a recording keeps the recording’s current piece.

- Capture **MIDI**, **microphone audio**, or both. MIDI records the keys, their timing, strike velocities and pedal messages; the microphone records the sound in the room.
- Keep playing across multiple pieces or attempts in one session. Recording runs independently of the browser window.
- Listen to saved microphone recordings and download a whole session or an individual passage as lossless FLAC audio. Linux automatically prepares an **Enhanced** listening copy of saved microphone, piano-interface and attached AP-470 recordings. Choose **Original** or **Enhanced** in the Recordings Library or when reviewing a saved activity.
- Import existing MIDI files for review. Imported originals are preserved unchanged.
- Try the recorder without a piano using the synthetic scale in Settings.

Practice enables MIDI and microphone recording by default in the interface. Choose your sources before starting. Microphone capture uses the input on the computer running Chopin Studio and requires Linux's `arecord` utility. After saving, the app can suggest a piece from microphone audio alone or use it to help resolve ambiguous or sparse MIDI. Review suggestions in **Sessions**. For an older take with retained microphone audio, use **Rebuild candidate timeline (undo available)**. [Recording details](docs/MICROPHONE_RECORDING.md)

### Read and organize scores

- Browse a curated catalogue of **44 Chopin works**, grouped by genre and opus or catalogue number.
- Keep personal notes, favourites, learning status, priorities and your own assessment of how well you know each piece.
- Import PDF scores and assign each piece its page range within a volume.
- Read one or two pages, swipe between pages, pinch to zoom, drag to pan and return to the opening score page. Reading settings are saved per piece.
- Use **App fullscreen** for the whole workspace or **Score fullscreen** for a larger score with practice controls available. Practice Score fullscreen opens the recognition panel automatically; **Hide recognition** collapses it for that visit. Optional pedal controls can turn pages.
- Import MusicXML files—a digital representation of the notes—for recognition and comparison. Preview them and review or correct the analysis reference separately from the source file. Library cards distinguish reviewed and unreviewed digital scores. Individually scan-reviewed Practice counterparts are installed alongside their originals, with edition, measure coverage and review limits recorded. The narrowed nine-piece batch is complete, including both Op.40 Polonaises, Nocturne B.49, Waltz Op.64 No.2 and the Revolutionary Étude; every measure and both staves were model-reviewed against Paderewski scans. See the [counterpart audit and edition limits](docs/LIBRARY_COUNTERPART_AUDIT.md).
- On Linux, Practice selects one preferred MusicXML score per piece for recognition, live following and fresh analysis. Superseded scores are archived with their provenance. Saved analyses retain the score and edition they used. [Digital score selection](docs/LIBRARY.md#digital-references)
- A standalone builder exports complete MusicXML for Nocturnes Op. 9 Nos. 1–2 and Op. 72 No. 1 with selected Paderewski corrections to the first-edition conversions. The exports are unreviewed digital scores pending a measure-by-measure audit. [Nocturne score revisions](docs/NOCTURNE_EDITION_PILOT.md#full-score-revisions)

PDF score collections, imported MusicXML references and sound libraries are **not bundled with the source code**. Add copies you are entitled to use. Optional acquisition scripts and their source coverage are documented in [score sources and gaps](docs/SOURCES.md). A PDF scan alone does not provide the digital notes needed for matching or pitch analysis.

### Learn notes from memory

**Learning** offers three separate piece profiles. **Étude Op. 25 No. 1, “Aeolian Harp”** has a reviewed Paderewski note counterpart, from the pickup through measure 49. **“Heroic” Polonaise Op. 53** has a complete model-reviewed pitch/attack counterpart for all 181 measures, an 82-chunk section-based plan, backward coda acquisition and transition drills. **Nocturne Op. 15 No. 1** has a [model-reviewed counterpart and 25-chunk Linux plan](docs/nocturne_op15_no1_learning.md), with four-measure units in the opening and return and two-measure units in the Con fuoco. All three support automatic note-recall checks and explicit self-assessment with the exact reviewed PDF.

- Work through 35 editable chunks, alternating score-visible study and hidden recall, then connect sections and the whole piece.
- Practise both hands, the right hand or the left hand. Completed both-hands stages also count for each separate hand, including previously saved progress; higher separate-hand progress is preserved. Streaks and take histories stay specific to each mode. Hand selection follows the score's upper and lower staves.
- Find **Middle pedal during reviews** under **Practice options**. The default restarts the review from the beginning. Choose **Retake the current measure** to rewind to the bar reached in the current take.
- **Peek at score** stays open during an immediate retake, including pedal and automatic retries. Retakes after peeking remain assisted; finish or pause and start a fresh attempt for unassisted recall.
- Set repetition counts, automatically finish correct passages and continue to the next attempt, or finish, pause and restart manually.
- Opening Learning prepares **Start review** for all learned passages in score order, skipping gaps. Individual learned ranges are shown directly. **Return to learning** resumes your saved assignment.
- After the final **Finish & evaluate** in a multi-passage review, choose any recorded passage under **Review passage** to see its **Played versus expected notes** and note differences.
- Expand **Review selected chunks** below the range buttons, tick the learned ranges you want, then press **Start selected review**. After finishing, press **Repeat selected review** to start a fresh take from the first checked range.
- During a take, the live staff and attempt controls stay in view when you scroll other Learning options, including in score fullscreen. The staff advances after you play the current measure's required notes. Hidden recall shows the pitches you play, and a peek reveals the score.
- Save personal note adaptations, correct individual local reference notes, or explicitly count a take or stage by your own assessment. Automatic results and past attempts remain in history.
- Use the middle pedal to repeat an attempt and keep the score beside an adjustable controls panel, including in fullscreen. Learning preloads and renders the assigned PDF pages during hidden recall, keeping them concealed until you peek or return to visible study.

Finished Learning reviews list the measure of an extra note when the MIDI can be aligned to the score.

Learning records **MIDI only**. It checks note recall across the assigned passage; it does not grade tempo, rhythm, expression or performance readiness. Starting requires the exact reviewed PDF, which is not included in the repository. The lessons' musical review was performed by a model and still needs real-player acceptance. Opening **Learning** restores the last-viewed lesson. Use **Learning piece** to switch lessons. Each piece and hand keeps its own progress. Heroic's JSON reference and unmeasured MusicXML attack study are downloadable in the lesson. [Learning guide](docs/LEARNING.md) · [Aeolian review](docs/aeolian_harp_etude_op25_no1_learning.md) · [Heroic plan and transcription review](docs/heroic_polonaise_op53_learning.md)

### Digitize and review a score

In **Score Library**, choose **Digitize/Review score** on a piece, then **Review against Library scan** beside its preferred copy. If the best reviewed copy is a Learning pitch and attack study, the editor opens it against the reviewed Paderewski scan. Tap a note in the engraving to select it in the measure editor. Corrections are saved as separate revisions with undo, redo and MusicXML export. Open **Score Review** to resume a review or use **Remove job** to clear an idle digitization job from the list. During a **MIDI read-through**, the live staff also moves to the next measure when you complete the current one.

Score Library starts with **All** and **Learnt** visible. **Show more filters** reveals the composer, repertoire, genre and score-tag controls. **Planned** includes pieces marked **Next**. **Unplanned** is the default for newly added works.

Choose **Generate digital score** in the piece's studio to run Audiveris and homr locally. Review their disagreements alongside the imported PDF, correct the engraved notes, and save a versioned MusicXML reference. Explicit visual review and approval make the reference available to Practice. Learning requires a separately reviewed teaching plan that accounts for written grace notes and ornament allowances. Eligible Library cards still offer **MIDI read-through**, with previous captures and reviews available as supplementary evidence. [Digital Score Studio](docs/DIGITAL_SCORE_STUDIO.md)

The Linux app discovers user-local OCR engines under `~/.local/opt/chopin-studio/`. Private catalogue audit results can live outside the checkout alongside other local project data. [Engine setup](docs/OMR_ENGINE_SETUP.md) · [Audit workspace](docs/DIGITAL_SCORE_STUDIO.md#resuming-the-isolated-catalogue-audit)

### Review sessions and follow progress

After recording or importing MIDI, Chopin Studio proposes a timeline of pieces and attempts. Recognition supports distinctive six-onset short attempts and conservative mid-piece retry splits. Repeated themes can identify the piece while keeping the score location uncertain. In Practice **Live controls**, enable **Automatically open the recognised piece** to open a stable, unambiguous match; the option defaults off and enables recognition when selected. You can correct labels and passage boundaries, split or merge activities, group attempts and undo timeline edits. Unknown or ambiguous material stays available for manual review.

Repeated full performances of the same piece and later returns to its opening can now form separate takes without a long silence. Each take gets its own completeness check; an opening return no longer automatically makes the preceding take partial. Recognition uses broader error-tolerant retrieval, underlying similarity for candidate ranking and independent passage evidence for long alignments. Rolled chords and extra opening attacks now use chord-supported phrase evidence for restart detection, with a forward-passage check to keep plausible written returns intact. Disjoint repeated motifs cannot extend a partial take’s displayed measure range. Live restarts discard stale note/tempo context. Existing saved timelines remain unchanged until explicitly rebuilt. See [recognition and Nocturne counterpart findings](docs/RECOGNITION.md).

**Sessions** is for organising recordings, editing the activity timeline, exporting originals and cleaning up audio. Choose a piece or passage in the timeline and tap **Analyse activity** to run analysis and open that same activity in **Analysis**. Save timeline edits before analysing.

**Library** has two views: **Score Library** for the score catalogue, and **Recordings Library** for saved performances organised by piece. Recordings lists only takes with available microphone audio or saved rendered MIDI audio, grouped into piece cards like the Score Library. MIDI-only takes and takes whose audio was removed remain accessible in Sessions. Unidentified audio has its own group. Saved-take views suppress the obsolete ALSA clean-stop “Interrupted system call” notice; original metadata and genuine capture/storage warnings are preserved. Open a piece to review a passage, download MIDI, listen to retained microphone audio or open a Practice recording in Analysis.

Within a piece in **Recordings Library**, saved pitch scores appear highest first with score coverage and the digital copy used. A pitch score based on an unreviewed reference includes a note-by-note review caveat. Recordings without a saved score remain available below them. [Performance scores](docs/LIBRARY.md#performance-summary)

On Linux, **Library** opens to **Score Library** with **Learnt** selected by default and remembers your composer choice. Filter by genre, repertoire status and score tags, or clear all filters to browse the full catalogue. Add a work by any composer before acquiring its score, and link movements to a parent work if needed. [Score Library guide](docs/LIBRARY.md#learnt-repertoire)

Score cards show the highest-scoring eligible complete take’s recording date, strict pitch score, reference coverage and inferred tempo. Chopin Studio saves a link to that analysis for later comparison. Use the card’s **Edit** button for personal levels, notes, intentions, liking, forgotten status and favourites. [Performance summary](docs/LIBRARY.md#performance-summary)

**Analysis** is for Practice sessions and imported performances; Learning takes are excluded from its picker and entry points. It has session and activity pickers. Switch between passages to view their latest saved analysis, rerun analysis, listen to retained microphone audio, or generate local and optional cloud reports. **Edit session timeline** returns to the selected activity in Sessions. The former session-wide velocity/pedal charts have been replaced by this activity-based workspace, which brings together:

- Original MIDI, microphone playback and passage downloads.
- Pitch differences against a digital reference, staff comparisons and a piano-roll view.
- A full-width **Whole-piece overview** across all saved measures, with whole/half/quarter-piece scales, a range slider, selectable measurement lanes and tap-to-review measures. Taller chart lanes and labelled y-axis gridlines (including local tempo in BPM) make values easier to read. Measure means and minimum–maximum strokes reveal broad tempo/dynamics shapes independently of the detailed note pagination; partial takes cover only their analysed region.
- Synchronized score-beat curves for local tempo, velocity, voice dynamics, key duration, pedal and release velocity, with per-passage discrepancies and configurable bass/inner-voice/melody balance targets. CC88 fourteen-bit reconstruction preserves original seven-bit values; release interpretation requires device calibration.
- **Compare different takes of a piece** overlays shared score positions from two attempts. Microphone level and MIDI/audio timing evidence remain available separately.
- Strict pitch comparison or a conservative musical-context view that highlights possible adaptations and uncertainty.
- Downloadable comparison PDFs, MusicXML passages, structured JSON, reports and complete-session bundles.

**Progress** on Linux shows recorded and estimated practice time, piece development, problem passages, recall, and technical objectives. Open a recurring problem to compare assessed attempts, inspect the digital score, or go straight to the passage in Practice. Use **Practice Suggestions** for evidence-based ideas, or log time spent away from the recorder. See the [Progress guide](docs/PROGRESS.md) and [targeted practice workflow](docs/PROBLEM_PASSAGES.md). A piece's **Saved sessions** lists its attributed passages. Learning takes are grouped by piece and local calendar day in Sessions.

Measurements depend on the reference edition and the quality of the alignment. Eligible automatic levels and audio-production suggestions require verified references; your personal assessment stays separate. These tools support review and do not provide a definitive musical-quality grade. [Comparison guide](docs/MUSICAL_COMPARISON.md) · [Measurement definitions and validation](docs/VALIDATION.md)

In Aeolian Harp Learning, **Review all learned · build backward** starts with the final two learned chunks. Each unassisted pass or **Mark review take correct** adds up to two earlier chunks. With automatic continuation enabled, the longer review starts after two seconds. Full-span and single-chunk reviews are also available.

On Linux, Nocturne Op. 15 No. 1 follows its chunk progression after hidden recall. Connection stages play from the start of the current section through the new chunk. **Review 49–74** covers the complete learned ending, including the first measure of the return on the preceding score page.

Open **Learning settings** at the top of the Learning controls to turn off **Automatically restart takes on mistakes**, then select **Save routine**. Use **Fix reference note → Omit note** for an extra note in the local Learning reference.

In Nocturne Op. 15 No. 1 Learning, **Learning settings** shows **Load default chunk ranges**. The button is enabled when the editor ranges differ from the defaults.

With automatic continuation enabled, finishing a score-assisted take in Learning or Review starts a fresh take with the score hidden. Use **Pause learning** during the countdown to keep the result open. After an assisted take of the entire assigned build-backward range, you can mark the take correct to move on to the longer range. The assisted result stays in history, and ordinary Learning credit requires unassisted recall.

In Learning, open **Learning settings**, check **Sound and retake the measure on review mistakes**, and select **Save routine**. The option starts off for pieces without a saved preference. When enabled, a definite pitch or note-order mistake sounds a local tone. Release all keys to resume recording from the start of the affected bar, then play through the original end. **Retake last measure** and **Restart whole review** are also available as manual actions. A correct unassisted retry advances build-backward review. If a finished retry has note differences, **Mark review sequence correct** lets you advance by your own judgement. Each retry keeps its own MIDI and result. See [Learning review retries](docs/LEARNING.md#measure-retries-in-review).

In Learning, **Practice options → Turn visible score pages automatically** is on by default and remembered in this browser. In a reviewed lesson, the PDF follows visible study and score peeks. In visible study it advances when you finish the last measure on the page. Uncertain or unmatched notes hold the page, and manual navigation pauses automatic turns for ten seconds. Hidden recall keeps the score concealed.

### Try live recognition and page following

Enable **Live controls** in Practice to try recognizing the piece and estimating your position while you play. You can also select a piece manually. Recognition uses MIDI, not microphone transcription.

Automatic page turns are **off by default**. They require stable matches and links between score measures and PDF pages. Unreviewed digital scores need an additional explicit opt-in; **Calibrate page** lets you add page links. Manual page navigation temporarily suspends automatic turns. Repeated passages, edition differences and uncertain matches can still cause mistakes. [Following and page-map readiness](docs/AUTO_PAGE_TURNING.md)

The Linux Score Library supports the Schott edition of Chopin’s Raindrop Prelude with all four music pages mapped to the existing unreviewed digital score. [Score source and installation](docs/SOURCES.md#schott-raindrop-prelude)

### Use optional audio, reports and voice controls

- **Rendered audio:** turn saved MIDI into WAV or FLAC using FluidSynth and an installed soundfont. This is generated sound; microphone capture records the actual instrument and room. For recording the AP-470's own sound directly, see [piano audio options](docs/AP470_AUDIO.md).
- **Reports:** generate local reports from saved analysis, or explicitly request an optional OpenAI report after configuring access.
- **Voice:** tap the floating Voice button and say “Open Nocturne Opus Nine Number One” to open a matching score. Learning note-rule and reference-correction forms also offer reason dictation.

## Install and start

The intended platform is **Linux Mint 22.x**, with **Python 3.12+**, **Node.js 20.19+** (22 recommended), npm or pnpm, and a current Chromium or Firefox browser. Voice recognition support varies by browser.

From a checkout of this repository:

```sh
sudo apt install python3-venv python3-pip libasound2-dev build-essential pkg-config alsa-utils
./scripts/install.sh
```

The installer downloads dependencies, creates a Python environment, builds the interface and adds **Chopin Studio** to the applications menu. The installer itself runs without root privileges. Launch from that menu or use the executable startup file in the project folder:

```sh
./start.sh
```

The startup file works from any working directory and forwards launcher options,
for example `./start.sh --fullscreen`. `make launch` remains available.

The desktop launcher normally starts the local service at [127.0.0.1:8765](http://127.0.0.1:8765). If another service occupies that port, it tries ports 8780–8783 and opens the address it chose. Launching again reuses the running service. Set `CHOPIN_PORT` to use a specific port. Browser preferences saved on one port remain associated with that port. Recordings, scores and progress are stored in the application data directory.

The launcher opens a dedicated Chromium/Chrome app window when available, falling back to the default browser. Rerun the installer after moving the repository.

Run `./start.sh --queue-frontend-rebuild` from your development terminal to defer a desktop update while Studio is in use. The command records the request and the paths to Node.js and pnpm or npm when available. After **Save & shut down**, the next normal launch uses those tools to rebuild the frontend under the resource cap, installs it, and starts the backend from the current checkout. This also works when the desktop menu has a shorter `PATH` than the terminal. If the rebuild fails, the last usable interface opens and the rebuild stays queued for a later startup. Details go into `launcher.log` in the Chopin Studio state directory. Use `./start.sh --skip-frontend-rebuild` to skip the queued rebuild for one launch.

Optional MIDI-to-audio rendering needs FluidSynth and an SF2/SF3 soundfont. Optional OpenAI reports need `.venv/bin/python -m pip install -e '.[ai]'` and an API key configured in the AI panel or through `OPENAI_API_KEY`.

## Your first session

1. Connect the piano's USB Type-B port to the computer and switch on the piano.
2. Open **Settings & devices**, select the MIDI input if needed and check the note, velocity and pedal readouts.
3. In **Practice**, choose MIDI, microphone or both under **Recording sources**. Check the computer's sound-input settings when using its microphone.
4. Tap **Record session**, practise, then choose **Stop session → Stop & save session**. No piece selection is required.
5. Open **Sessions** to listen, review suggested passages, correct labels and export a take. Audio cleanup starts collapsed, including after saving a recording; open it with **Audio cleanup · kept & flagged recordings**. Check **Audio cleanup** and protect audio you want to keep before shutting down.

To read a score, import its PDF in **Library** and set the piece's first and last PDF pages, counting from 1 including covers. Opening a score in **Practice**, returning to Practice or reloading starts at the piece’s first configured PDF page (page 1 if no range is set), rather than the last page viewed. Zoom, crop and one/two-page preferences remain saved per piece. Use **Learning** separately for the Aeolian Harp memory lesson or the Heroic Polonaise section plan.

## Privacy, storage and audio cleanup

Core recording, score viewing, analysis and local reports work offline after installation and importing your material. The service listens only on the local computer; interface assets are bundled locally. There is no telemetry or required cloud account.

Linux Studio offers optional [local usage analytics](docs/USAGE_STUDY.md) in
**Settings & devices → Local usage study**. The **Collect usage analytics**
switch is off on a fresh install and saves immediately. The local report shows
control activations, foreground time by panel and completed workflow paths.
Turn collection off at any time to pause it or clear the history from the report.

Two optional features can use online services:

- **OpenAI reports** send structured analysis and your question only when you explicitly request a cloud report. The adapter does not upload raw MIDI files, PDFs or recorded audio.
- **Browser speech recognition**, used for commands and dictation, may send microphone audio to the browser's recognition provider and require internet access. It needs microphone permission; manual controls and typing remain available.

Data is stored in `$XDG_DATA_HOME/chopin-studio`, normally `~/.local/share/chopin-studio`. Set `CHOPIN_DATA_DIR` to choose another location. Back up the **entire data directory with the app shut down** to preserve the database, scores, recordings and history together. Do not run two services against the same directory.

**Audio cleanup can permanently remove audio.** By default, it shortlists the two best complete takes per piece using a transparent musical-evidence score: whole-take note alignment, timing control within measures and written dynamic contrasts, plus recording quality and chosen voicing targets where available. Smooth tempo changes and inter-measure rubato are not treated as metronomic errors. Recency does not select winners; missing evidence, incompatible references and boundary ties retain audio for review. Surplus ranked audio and identified partial attempts can be flagged for removal at shutdown. Use **Keep this audio** to protect any take. MIDI, analysis and session history remain available. See [ranking details and limitations](docs/AUDIO_QUALITY_RANKING.md).

Saved-take analysis groups score notes separated by up to one thousandth of a quarter-note beat, correcting tiny offsets in older score imports. Use **Reanalyse activity** on a previously analysed take to refresh its alignment and Audio Cleanup score.

Microphone takes with reliable MIDI evidence but no discernible piano sound—such as playing with headphones or muted speakers—can be discarded automatically after analysis and do not use the two-take allowance. For complete microphone takes, tones that fail to track the MIDI pitches go to manual review outside the two-take ranking. A low hum below the played notes can qualify for headphone cleanup. This detects absent audible piano; it cannot read the physical headphone-jack state.

**Delete audio** removes audio for a take. **Delete session** is a separate action that removes the whole session, including MIDI. Timeline undo cannot restore deleted sound. See [recording, retention and storage details](docs/MICROPHONE_RECORDING.md).

## Closing and recovery

Closing the Practice window leaves recording running. To stop the app, use the top-bar power button and **Save & shut down**; it saves an active recording before exiting and applies pending audio cleanup.

On orderly Linux shutdown, Chopin Studio replaces `exports/my-repertoire.md` in its data directory (normally `~/.local/share/chopin-studio`). Copy or share that Markdown file for a snapshot of your piece notes, self-assessment, recorded practice time, current Analysis evidence and saved Learning progress. It contains personal notes, so review it before sharing. See the [repertoire summary guide](docs/PROGRESS.md#my-repertoire-export).

For MIDI-only recording, disconnecting the piano starts a 15-second grace period. Reconnect within that time to continue the same session; otherwise it is stopped and saved. Microphone-enabled sessions continue until stopped and keep the service running even with no open window. With no connected piano or open interface, the service otherwise shuts down after five minutes.

The recorder keeps a recovery journal and attempts to recover interrupted recordings on startup. Power loss or storage failure can still lose recent unsaved events; capture faults are reported. Avoid unplugging storage while recording. [Recovery architecture](docs/ARCHITECTURE.md)

## Platform support

The Linux desktop application uses the shared recording, analysis, Learning and
SQLite services with Linux adapters for USB MIDI, ALSA and FluidSynth. Existing
device preferences still apply. With an empty preferred-device setting, the
Casio AP-470 has priority and generic keyboards can connect automatically.
Per-port observations, confirmed capabilities and optional release calibration
are available through the local device capability API. See the
[architecture and API contract](docs/ARCHITECTURE.md#device-capability-profiles).

The base Python package is for engine and service use. For a manual Linux
application install, use `.venv/bin/python -m pip install -e '.[linux,web]'`. The standard installer
already installs those extras.

The [standalone Android companion](docs/ANDROID_PORT.md) includes landscape
Learning chunks, USB MIDI capture, temporary local feedback and hand-specific
learnt flags. The debug APK includes provisional studies for Aeolian Harp,
Heroic Polonaise and Nocturne Op. 15 No. 1. Enable trusted automatic
advancement by approving the exact full-score counterpart on Linux and
building an APK with that approved manifest.

Use the bookmark plus and minus buttons in the compact Linux chunk map to
mark or unmark a chunk for the selected hand. Manually completing hidden recall
sets the same learnt status. Clearing a completed chunk sends it back through
Learning in teaching order and keeps the original takes. Android exposes
**Mark as learnt** and **Reverse learnt flag**. Transfer those changes
offline using the [Learning progress file](docs/LEARNING_PROGRESS_FORMAT.md).
Android retains progress across compatible updates and discards temporary
takes when you exit. Linux continues to retain its existing recording library.
See the [Linux and Android capability comparison](docs/ANDROID_PORT.md#linux-and-android-differences).

## Development and further reading

Completed agent changes are validated and committed locally by default. See the [agent instructions](AGENTS.md).

On the shared laptop, run local validation through `scripts/test-capped`.
It runs one job at a time and limits the whole process tree to one logical CPU,
a 3 GiB memory ceiling with reclaim pressure from 2 GiB, zero swap and 256
processes or threads. It lowers CPU and I/O priority. For example, run
`scripts/test-capped .venv/bin/python -m pytest -q` from the repository root,
or `scripts/test-capped pnpm --dir frontend test` for frontend tests.
After implementing an application change, rebuild the Linux frontend under the
same cap. The desktop launcher serves `frontend/dist`. Install the validated
build there when Chopin Studio is stopped. If the desktop is running when the
change is ready, queue the rebuild for its next launch after shutdown.

The backend is Python/FastAPI; the interface is React/TypeScript. These commands assume installation has completed; development commands use pnpm:

```sh
.venv/bin/python -m pytest -q
.venv/bin/ruff check backend/chopin  # install the optional [quality] extra
cd frontend
pnpm format:check                 # incremental frontend style checks
pnpm test
pnpm build                        # strict TypeScript + production assets
pnpm exec playwright install chromium
PLAYWRIGHT_CHANNEL=chromium pnpm test:e2e
PLAYWRIGHT_CHANNEL=chromium pnpm exec playwright test --config=playwright.learning.config.ts
PLAYWRIGHT_CHANNEL=chromium pnpm exec playwright test --config=playwright.sessions.config.ts
```

Browser tests use a separate loopback port, temporary application data and simulated input with `CHOPIN_NO_HARDWARE=1`. They must not attach to an existing browser or access the physical piano or microphone. Automated checks do not establish real-device acceptance.

- [Implemented scope and limitations](docs/LIMITATIONS.md)
- [Documentation review against the implementation](docs/IMPLEMENTATION_REVIEW.md)
- [Learning workflow](docs/LEARNING.md)
- [Microphone recording and retention](docs/MICROPHONE_RECORDING.md)
- [Score sources and missing references](docs/SOURCES.md)
- [Hardware and touch acceptance](docs/ACCEPTANCE.md)
- [Architecture](docs/ARCHITECTURE.md) and [validation](docs/VALIDATION.md)
- [Roadmap](docs/ROADMAP.md) and [future work](docs/TODO.md)

Structural engineering work and compatibility boundaries are tracked in
[Refactoring](docs/REFACTORING.md), with a complete starting
[source inventory](docs/REFACTORING_INVENTORY.md).

Current Practice evidence uses shared timeline, source/deletion and reference
revision checks; historical analyses remain available when current eligibility
changes. Audio review retains its separate manual-retention policy.

Backend domain boundaries now separate Learning definitions/matching/profiles and
Practice projection/recognition/segmentation/analysis from stateful controllers.
Existing public imports remain available; see the refactoring guide for owners.

HTTP handlers live in scoped `backend/chopin/api/` routers; `create_app()` owns
service composition and shutdown. Atomic timeline edits/undo live in `timeline.py`.
Catalogue initialization uses the single repertoire definition and preserves
existing seed markers, personal fields and legacy startup repair behavior.

The architecture refactor separates workspace pages, Learning editors, review
panels, score interaction hooks and shared response types. Scoped styles preserve
the original cascade. Each Playwright invocation creates fresh data/state and
checks Full HD plus smaller viewports. CI runs backend correctness lint/tests and
frontend format/types/build/browser checks using synthetic fixtures. See
[Refactoring and developer guide](docs/REFACTORING.md) for ownership, compatibility,
measurements and acceptance limits.

[GitHub Actions checks](.github/workflows/checks.yml) run independent backend,
frontend and browser jobs. Browser jobs use fresh temporary data and synthetic
fixtures; hosted CI execution is still pending publication of this branch.

## License

Chopin Studio’s original software and documentation are available under the
[MIT License](LICENSE). Third-party materials retain their own terms, including
score-derived data described in [Sources](docs/SOURCES.md) and the Android
[Gradle wrapper](android/gradlew), which is licensed under Apache 2.0.
