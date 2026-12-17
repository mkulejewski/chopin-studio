# Chopin Studio for Android

The standalone phone app runs offline. Its Kotlin host receives MIDI through
Android MidiManager, owns capture in a connected-device foreground service,
and embeds Python 3.12 with Chaquopy. An origin-checked message bridge serves
the bundled React UI from WebView assets. There is no HTTP listener, Android
Internet permission, external page loading or laptop connection. See the
[Chaquopy Gradle documentation](https://chaquo.com/chaquopy/doc/current/android.html)
and the [Android connected-device service contract](https://developer.android.com/develop/background-work/services/fgs/service-types).

## Linux and Android differences

Linux is the base application. Android is a standalone companion with its own
interface, storage and release process. Both use the shared MIDI, recognition,
performance and Learning engines. This comparison covers the capabilities
exposed by each host.

| Area | Base Linux application | Android companion |
| --- | --- | --- |
| Host and installation | Python/FastAPI with a loopback server and a React browser interface. The desktop launcher can open a dedicated app window and select an alternate loopback port if the default is occupied. The Linux installer and Python extras install the desktop host. | Kotlin foreground service, Chaquopy Python and a bundled React WebView. An origin-checked local bridge handles requests. Install or update using a compatible signed APK. The app has no Android Internet permission or HTTP listener. |
| Workspaces and display | Practice, Learning, Score and Recordings Library, Sessions, Analysis, Progress and Settings. Recordings Library ranks recordings by saved pitch score and shows score coverage, digital score review status and source. Desktop and touch controls include App and Score fullscreen, independent score zoom, crop and two-page layouts. | Home, Practice, Learning, Learning Progress and Settings in a phone interface. Landscape Learning shows one digitally engraved chunk at a time, with zoom and manual horizontal scrolling. |
| Startup | Opens in Practice with a random Learnt piece when available. Reopening during a recording keeps its current piece. A queued desktop frontend rebuild runs on the next launch after shutdown. | Opens on the phone Home screen. |
| Interface usage study | The normal Linux app has an [opt-in Settings switch](USAGE_STUDY.md) for locally measuring control use, panel time and completed paths. | The companion has no interface usage study. |
| Score catalogue and references | Composer-aware filters, local Audiveris and homr transcription, visual revision editing and Practice promotion. Personal repertoire catalogue with notes, levels, intentions and favourites in the piece editor. Score cards show a Learnt bookmark and the date, pitch score, coverage and inferred tempo of the best eligible complete take. The Library saves a pointer to that analysis. The Library opens in Score Library with Learnt selected, including largely forgotten pieces. Planned includes Next priorities, with separate Next and Unplanned filters. Import local PDFs and MusicXML, manage editions and page maps, and review references. Practice selects reviewed digital scores first and retains older unreviewed scores as legacy backups. | Installed lessons and their immutable pitch/attack counterparts. The default debug APK includes Aeolian Harp, Heroic Polonaise and Nocturne Op. 15 No. 1 as provisional studies. It displays their provenance and supports a personal objective per piece. |
| Score following | PDF display, optional live recognition with automatic piece opening and page following where evidence supports it, and automatic page turns during visible study and peeks in reviewed Learning lessons. The Schott Raindrop PDF and its four Practice page links use this Linux score viewer. | Live Practice MIDI recognition and manual score navigation in Learning. Digital study spacing represents pitch/attack order. The phone has no private PDF or crop viewer, measured score display, live score following or page turning. |
| Microphone recognition | Saved-session organisation can suggest piece identity from microphone audio alone or use it when MIDI evidence is ambiguous or sparse. | Practice recognition uses MIDI input. |
| MIDI and lifecycle | Mido/RtMidi input and output, preferred-port selection, device capability profiles and optional release calibration. Practice keeps recording when its window closes, allows a reconnect grace period, and saves when the backend shuts down. | USB MIDI via Android MidiManager with permission and observed capability display. A connected-device foreground service owns capture across Activity recreation and screen lock, with a notification Stop action. Temporary capture is bounded and disconnects or overflow can produce incomplete takes. |
| Recording and audio | Saves original MIDI and journals with crash recovery. Supports MIDI import and export, optional microphone capture, retained audio playback, MIDI output and optional FluidSynth rendering or hardware audio capture. Saved microphone and recorded piano audio receive automatic offline enhancement, with Original/Enhanced playback. Microphone cleanup checks tones against played MIDI pitches and holds ambiguous complete takes outside the two-take ranking. Audio retention supports Keep and cleanup. | MIDI capture and current analysis live in process memory. No saved MIDI library, recovery journal, recording export, microphone capture, MIDI playback, rendering or audio retention workflow. Exit and discard clears temporary takes. |
| Practice and take analysis | Identifies attributed passages and attempts in saved sessions. Timeline edits, grouping, undo and take comparison are available alongside score-aligned Analysis, whole-piece charts, staff comparisons, piano roll, technical evidence and saved reports. Saved-take analysis and Audio Cleanup account for tiny onset offsets in older score imports. | Practice displays current recognition, note and pedal diagnostics, technical summaries and a comparison of the latest two takes in the current process. It has no historical timeline, saved Analysis workspace or archived comparison. |
| Learning and review | Verified local sources can enable automatic progression. Supports editable routines and chunks in Learning settings, hand selection, reference omission and replacement, personal note rules, range reviews, Aeolian Harp backward builds with automatic continuation after correct unassisted full takes and measure retries, automatic fresh recall after finished score-assisted Learning and review takes, manual measure retries and an opt-in routine setting for automatic measure retries with a browser tone, with saved take history. Multi-passage reviews offer each take's staff comparison in the final result. A completed selected-chunk review can be repeated from the first checked range. The compact chunk map uses bookmark icons for manual learnt flags. | Shared hand selection, staged and hidden recall, assistance, manual learnt flags, chunk/range review and Aeolian Harp expanding-prefix review. The phone exposes continuation, pause and whole-attempt restart. It uses bundled chunks and read-only corrections. Automatic credit requires an approved installed snapshot. |
| Live staves | Linux Learning keeps the live staff above the scrolling options while recording, including in Score fullscreen. Learning and Score Certification advance to the next measure as soon as the current measure's required notes are matched. Hidden recall shows played pitches only. | Learning uses the chunk viewer with manual scrolling. |
| Learnt chunk status | Bookmarks and manual hidden-recall completion share a learnt status for the selected hand. Clearing a completed chunk sends it back through visible and hidden practice in teaching order and preserves take evidence. | Shows manual chunk flags separately from automatic progress. |
| Score certification and publication | Dedicated MIDI read-through, score-aligned live beaming, certification undo and measure discrepancy review. Explicitly approve verified full-score content and export a manifest for an Android build. Undoing the take used for approval withdraws it for future Linux exports. | Shows the approved snapshot's edition, coverage and fingerprint. Certification and reference editing occur on Linux. Content changes ship in a new APK. |
| Digital score review | **Digitize/Review score** compares the preferred digital copy, including reviewed Learning studies, with its source scan. **Score Review** lists digitization jobs and reviews in progress and can remove idle jobs from the list. Corrections have revision history, undo, redo and MusicXML export. | The companion reads approved score content and shows its source metadata. |
| Progress and sharing | Tracks journal-derived playing and focused time, per-piece analysis history, occurrence-specific problem passages, adaptive recall due dates, cross-piece objectives and Practice Suggestions. Saves the [repertoire summary](PROGRESS.md#my-repertoire-export) at shutdown. Also exports recordings, comparisons, reports and manual Learning progress. | Persists Learning profiles, manual flags, device preferences and a short per-piece objective in app-private storage. Compatible manual learnt flags can be imported or exported through Android's document picker and share sheet. It has no shutdown repertoire summary or Practice history export. |
| Optional integrations and backup | Core workflows are local. Optional browser speech and user-requested cloud reports have separate disclosures. The local data directory can be backed up. | The app runs offline and excludes its app data from Android system backup and device transfer. Use the manual Learning progress exchange to move compatible flags. |

The Linux Nocturne Op. 15 No. 1 course uses four-measure chunks in its opening
and return. Android uses its bundled 37-chunk plan. Manual flags transfer only
between matching ranges. The Nocturne follows its planned chunk progression
after hidden recall. Finished Linux Learning results show the aligned measure
for extra notes. The Linux middle-pedal control offers whole-review
restart (the default) or current-measure retake. Opening Linux Learning prepares
the score-order review that skips unlearnt gaps. The visible range buttons offer
the Nocturne's complete learned ending from measure 49. Expand **Review selected
chunks** to build a review from checked chunks. See the [Linux Nocturne plan](nocturne_op15_no1_learning.md#reviewing-learned-chunks).

The [Learning progress format](LEARNING_PROGRESS_FORMAT.md) describes what the
two platforms can exchange today. It does not synchronize recordings, automatic
stages, notes or technical objectives. See [remaining acceptance](#packaging-scope-and-remaining-acceptance)
for device checks and deferred Android work.

## Build, install and update

Use a JDK 17, Android SDK Platform 35 and Build Tools 35.0.0, host Python 3.12,
Node and pnpm. The Gradle wrapper pins Gradle 8.11.1 and its distribution hash.
Set `ANDROID_HOME` and ensure `java`, `python3.12`, `node` and `pnpm` are on
your path. `CHOPIN_BUILD_PYTHON` can select a different Python 3.12 executable.
The first build needs dependency download access. Normal app operation is offline.

On the shared laptop, launch local builds or tests through
`../scripts/test-capped` from the Android directory. Run the build separately
from the emulator. Use a single-core headless emulator in a capped scope with
a dedicated ADB port, and avoid leaving it running after testing.

```sh
pnpm --dir frontend install --frozen-lockfile
cd android
./gradlew :app:assembleDebug :app:testDebugUnitTest
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

The default APK targets Android 15 and requires Android 7.0/API 24 or later, a
64-bit `arm64-v8a` or `x86_64` device and an Android System WebView that supports
the AndroidX Web Message Listener. USB host support and an Android MIDI
service are needed for the piano. For a single ABI use
`-PchopinAbis=arm64-v8a` or `-PchopinAbis=x86_64`.

To sideload, copy the APK to the phone, open it in Files, then allow that app
to install unknown apps if Android prompts. For an update install over the
current app. Keep application ID `org.chopinstudio.mobile`, use the same
signing key and keep the version code at least as high as the installed one.
An APK signed with a different key cannot replace it. Export progress before
switching from a debug signature to a separately signed release. Keep the
keystore and passwords outside Git. For a signed release, provision values
for `CHOPIN_KEYSTORE`, `CHOPIN_STORE_PASSWORD`, `CHOPIN_KEY_ALIAS` and
`CHOPIN_KEY_PASSWORD`, then run the following with reviewed manifest paths.

```sh
./gradlew :app:assembleRelease -PcontentManifests=/absolute/path/chopin-mobile-content-e25-1.json
adb install -r app/build/outputs/apk/release/app-release.apk
```

For instrumented verification on a dedicated emulator or test phone, use
`./gradlew :app:connectedDebugAndroidTest`. For the isolated headless phone
layout suite, from `frontend` run
`pnpm exec vite build --config vite.mobile.config.ts --outDir ../dist-mobile` and
`PYTHONPATH=../backend pnpm exec playwright test --config=playwright.mobile.config.ts`.

## Approve and prepare a fixed musical snapshot

A default debug build displays the existing model-reviewed Aeolian Harp
(`e25-1`), Heroic Polonaise (`p53`) and Nocturne Op. 15 No. 1 (`n15-1`) studies.
These are provisional for Android until each is explicitly approved for that
snapshot. Manual flags, chunk study and Practice remain available in the
debug build. Provisional takes cannot award automatic progress.

1. In Linux Score Library, import the exact reviewed Paderewski volume.
   Open **Score certification** on the piece. The edition is checked against
   the SHA-256 in the lesson bundle.
2. Record the whole piece, including the pickup where present, as an unpaused
   full-score read-through. Include saved reference corrections if the current
   counterpart uses them. Review the results against the source. Resolve pitch
   discrepancies and record a new full read-through when corrections change.
3. On an intact, fully matched review, choose **Approve full score for Android**.
   Approval records the take identifier, date, revision, source hash, corrected
   reference fingerprint, measure coverage and matched pitch count. A saved
   comparison alone leaves the approval empty.
4. Choose **Export approved Android content**. Export rechecks the installed
   edition and current corrections. Supply one or more comma-separated
   `-PcontentManifests` paths to Gradle. The packager validates the inputs
   against the exact repository bundles and includes the selected lessons in a
   versioned manifest. Rebuild when any approved content changes.

The manifest contains no PDF, recording, personal note rules or free-text
correction reasons. Android verifies the installed manifest against the
bundled musical content and uses that edition-bound approval as its source
gate. The packaged counterpart and corrections are read-only. The APK build
and signing environment is trusted to take manifests from the desktop export
workflow. Each included study lists the source and licence in Settings.

## Connect a piano and use Learning

Connect the Casio AP-470 USB Type-B MIDI socket to a USB-C host/OTG adapter on
the phone with a data-capable cable. In **Settings**, select the enumerated MIDI
output and allow Android's USB permission. The status should show the connected
port. Allow recording notifications to see the foreground Stop action. The
same path is intended for other class-compliant MIDI 1.0 keyboards.

Open **Learning** and turn the phone sideways. **Lesson controls** opens piece,
hand and chunk selection. The score pane engraves one selected chunk at a time
with zoom buttons and manual horizontal scrolling. For a multi-chunk assignment
use the measure range menu. Measure labels identify the portion on screen.
The notation is an unmeasured pitch/attack study. Spacing represents the digital
attack layout. Use the printed edition for rhythm, duration and expression.

Start, finish, restart or pause the current attempt. An approved lesson uses
the shared complete-capture matcher and existing hand and stage strategies.
Hidden recall removes the expected score. **Reveal score · assisted** records
assistance before the view is shown. A reviewed-range pass or a manually
marked learnt chunk can be revisited without moving the ordered lesson position.
Aeolian Harp offers the existing expanding learned-prefix review. Optional
middle-pedal repeat is available while the foreground capture service is armed.
Practice displays local recognition similarity estimates, note and pedal
diagnostics, technical summaries and two current-run take summaries. A personal
practice objective can be stored for each piece.

## Temporary capture policy

Active acquisition uses a bounded native FIFO and a bounded Python recording
buffer. A take can hold up to 50,000 MIDI messages, up to 50,000 accumulated
SysEx payload bytes, and last up to one hour. The Android MIDI adapter frames
fragmented MIDI 1.0 messages, keeps event order and tests timestamps against the
Python monotonic clock. Overflow, malformed streams and disconnects report an
incomplete take and prevent automatic advancement.

The authoritative take, finished attempt result and temporary session tables
live in process memory. Practice drops its raw buffer after analysis; Learning
keeps at most the latest completed take for immediate review. Useful analysis
and comparisons remain available in the current app process. There is no device
journal, MIDI file, history screen or recording backup. The persistent SQLite
store in Android's no-backup directory holds only profiles, manual evidence and
personal settings. Android's manifest also disables app backup and excludes
app data from device transfer.

Activity recreation and locking the display do not own or discard a take.
The recording service owns capture, holds a bounded wake lock while recording
and offers **Stop** in its notification.
**Exit and discard** closes the service and current process-owned analysis. If
Android force-stops or kills the process, no previous take is recoverable on
launch. Learning progress persists across relaunches and compatible updates.
Changing a content fingerprint archives its earlier phone profile and starts
a fresh automatic progression. Old overlapping manual flags need review.

## Offline progress exchange

Use **Progress → Transfer progress** on Android to save or share a
`chopin-learning-progress-v1.json` through the system picker or share sheet.
On Linux, use **Learning → Your chunk map → Learning progress import and export**.
Either device can import the other's file. Review incompatible passages and
choose a learnt state for each conflict before merging. See the
[format and merge contract](LEARNING_PROGRESS_FORMAT.md).

## Packaging scope and remaining acceptance

The APK includes the existing Python Learning matcher, certification comparison
helpers, MIDI codecs, performance evidence and recognition. RapidFuzz has no
upstream Android Python 3.12 wheel for these ABIs. The build stages its pinned,
checksum-checked upstream Python implementation. NumPy, SciPy, Partitura,
pypdf and SoundFile are used by desktop score/audio workflows outside this
phone host and do not run in the mobile dependency graph.

The phone viewer currently uses manual scrolling. Live score-position
following, a faithful measured counterpart, private PDF/crop viewing, tablet
layout, two-page presentation, audio work and optional local synchronization
are deferred. Physical AP-470 and generic-instrument USB permission, detach,
reconnect, CC88/release velocities, active capture under device lock, long
takes and power handling need physical verification. Emulator evidence is
recorded in [Validation](VALIDATION.md). The
[Home Assistant roadmap](ROADMAP.md#optional-home-assistant-integration) covers
potential later integrations.

The expandable Score Library filters, Library digitization job list, PDF digitization engines, side-by-side page review and visual revision editor, and Practice promotion workflow are Linux Library features. Android continues to consume approved portable content.

Linux Progress can accept manually logged Android practice. The companion retains its existing temporary-recording policy and manual Learning transfer format. Compact Android Progress summaries and optional Home Assistant synchronization are future work.
