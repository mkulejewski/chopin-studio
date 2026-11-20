# Chopin Studio for Android

The standalone phone app runs offline. Its Kotlin host receives MIDI through
Android MidiManager, owns capture in a connected-device foreground service,
and embeds Python 3.12 with Chaquopy. An origin-checked message bridge serves
the bundled React UI from WebView assets. There is no HTTP listener, Android
Internet permission, external page loading or laptop connection. See the
[Chaquopy Gradle documentation](https://chaquo.com/chaquopy/doc/current/android.html)
and the [Android connected-device service contract](https://developer.android.com/develop/background-work/services/fgs/service-types).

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
