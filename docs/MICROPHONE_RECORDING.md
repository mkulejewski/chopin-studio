# Microphone and MIDI recordings

At the top of Practice, above the score, **Recording sources** has independent **Record cable MIDI** (on by default) and
**Record laptop microphone** (on by default) switches. Choose at least one
before starting a session. **Record microphone** (or **Record microphone + MIDI**) starts microphone capture directly; the regular Record session button uses the switches. Choices are fixed for that session. The microphone
uses the laptop running the backend, including when controlling it from another
browser. Select the built-in microphone in the operating system's input settings;
`default` follows that input. An ALSA device name can select a different input.
Linux `alsa-utils` (`arecord`) is required. No cloud service is used for capture
or acoustic analysis. Browser voice commands remain a separate feature.

Microphone capture is 48 kHz, 16-bit, mono. Raw PCM is written during recording
and converted in blocks to lossless FLAC on stop. Raw PCM is removed only after
the FLAC and metadata are saved. Interrupted raw files are recovered at startup;
recordings with capture faults are marked incomplete. A cable disconnection
retains the existing 15-second stop-and-save behavior for MIDI-only sessions.
Sessions with microphone enabled continue until stopped, including with the
window closed; they keep the backend alive during idle shutdown.

## Piece boundaries and listening

When MIDI is present, its activity boundaries provide the timeline for both
sources. Saved microphone audio can help identify an activity when its MIDI
match is ambiguous or its MIDI input is sparse. In Sessions → selected activity, microphone
playback and Download activity FLAC extract that exact saved interval, using the
estimated audio sample-zero offset. Splitting, merging, relabelling and undoing
use the same timeline. Saving edits generates new analyses. Audio exports are
temporary request-owned files, deleted after the response finishes. No persistent per-piece clips are kept. Retained session audio is also downloadable. A cut may truncate room reverberation; extend its
end in the timeline when a longer release tail is wanted.

With no captured MIDI notes, energy above a room-noise estimate proposes activity
intervals, separated by the configured silence cooldown (default 20 seconds).
The organiser compares estimated pitch attacks with installed symbolic scores.
When the signal supports a distinct candidate, the activity shows a microphone
match for review. Otherwise one consistent open-score context can supply an
explicitly unconfirmed piece assumption. Noise can create false activities,
while quiet playing and short pauses can conceal boundaries. Confirm the piece
or edit, split and merge activities in Sessions. Silence can produce no
activities. [Recognition details](RECOGNITION.md#saved-microphone-recognition)

## Original and enhanced playback

On Linux, **Library → Recordings Library → Listen to recording** and the
saved activity player in Sessions offer **Original** and **Enhanced** once
processing finishes. The download beside the player follows the selected
version. Original is selected when the player opens.

The local background worker processes finished microphone recordings and
recorded piano audio (including attached AP-470 WAVs) one file at a time. It
checks older saved recordings at startup and pauses processing during capture,
saving or hardware playback. Existing recordings can also be processed with
`scripts/enhance-saved-audio` while the app is closed. That command uses the
configured data directory, or accepts `--data-dir` for another existing library.

Enhancement applies a gentle 20 Hz high-pass filter to reduce very low rumble
and DC offset, then adjusts peak level with at most 6 dB of boost and 1 dB of
headroom. Gain stays constant for the recording to preserve musical dynamics.
It keeps the channels, sample rate and frame count and saves a separate 24-bit
FLAC copy. Software-only MIDI renders have their usual player. Restoration of
clipping, strong room echo and broadband noise remains outside this processing.

The original remains the source for analysis, recognition and retention
decisions. Audio deletion also removes its enhanced copy. After removing part
of a session, processing can rebuild enhancement from the retained samples only.

## Evidence and correlation

Every activity analysis includes microphone coverage, RMS and peak dBFS,
near-full-scale sample fraction, quiet fraction and detected acoustic attacks.
MIDI chord/onset groups are compared with rises in the acoustic energy envelope.
A one-to-one match estimates a constant audio-minus-MIDI offset within ±0.5 seconds.
It needs at least five matches, 45% MIDI-group coverage and a distinct best lag;
periodic or weak evidence is reported as uncertain/unavailable. Capture errors
prevent alignment claims. Matched timestamps, MIDI velocity, acoustic attack
level and residual milliseconds are shown together and included in JSON reports.
The UI shows the first 100 events; JSON retains up to 2,000.

This supplements score/MIDI evidence; it does not modify pitch scoring. Attack
residuals include detection and device errors and are not a judgement of the
player's timing. No per-note acoustic pitch, pedalling clarity, voice balance,
calibrated SPL or interpretation accuracy is claimed. Laptop automatic gain,
noise suppression, room sound and reverb affect measurements. Hardware sample
zero and clock drift are not calibrated; long takes need listening review.
For better results select a stable input, disable automatic input processing
where the operating system permits, and avoid clipping. Validate with a real
piano before relying on attack correlation as practice evidence.

## Storage budget

Decimal MB, excluding small headers:

| Length | Mono 48 kHz / 16-bit PCM | Stereo equivalent |
| --- | ---: | ---: |
| 1 minute | 5.76 MB | 11.52 MB |
| 5 minutes | 28.8 MB | 57.6 MB |
| 10 minutes | 57.6 MB | 115.2 MB |
| 1 hour | 345.6 MB | 691.2 MB |

Formula: seconds × sample rate × channels × bits / 8. FLAC size depends on room
noise and signal content; budget the PCM size rather than assuming a compression
ratio. For a five-minute piece, allow **30 MB for its mono audio**, plus MIDI,
the durable MIDI JSON journal and reports. There is **one stored audio copy**;
piece clips and ZIP bundles are temporary and cleaned after downloads. During
conversion or manual compaction, reserve space for both the old and replacement
file (roughly twice the PCM budget). MIDI is normally far smaller but its JSON
journal can be much larger than the `.mid` file.

## Audio retention and removal

**Sessions → Audio cleanup · kept & flagged recordings** applies the two-take
shortlist **only to stored audio** (microphone capture and rendered/attached audio).
MIDI-only takes never appear in this cleanup list or consume audio shortlist slots.
MIDI sessions, event journals, imported MIDI/CSV sources, MIDI exports, analyses
and session history are normally kept indefinitely, including incomplete practice
attempts. The piece library and take comparison show all MIDI performances,
regardless of the corresponding audio's keep/remove flag.

Audio qualifies for automatic shortlisting when its take is labelled complete
(automatically or manually), including a confirmed full-piece exercise. A partial
does not enter the competition merely because its aligned coverage is high.
Identified partial attempts can have their **audio**
flagged; uncertain/unidentified material stays for review unless explicitly
flagged or discarded. Audio-only performances can be manually assigned a piece
and marked complete, but without aligned MIDI evidence they remain for listening
and manual Keep choices rather than an automatic musical ranking. MIDI is retained
regardless of these criteria.

Ranking combines whole-take pitch evidence, timing control within measures and
written dynamic contrasts, with recording clipping and explicit voicing targets
when available. It uses current, sufficiently covered, unambiguous analyses;
provisional references can supply labelled relative evidence without acquiring
a verified grade. Each measure has its own smooth tempo trend, allowing different
bar tempos and gradual local rubato. Written fermata/tempo-change measures are
exempt where present in source notation. Complete takes lacking comparable
evidence stay for review; recency never decides the shortlist. Ties within 0.25
score points at the selection boundary also stay for review. See
[the exact ranking and limitations](AUDIO_QUALITY_RANKING.md).
**Keep this audio** overrides the shortlist and can keep any extra audio, including partial or unidentified material, without changing completeness. Keep protection follows overlapping intervals across timeline edits, rebuilds and undo.
**Flag audio for removal** and **Use automatic choice** change the recommendation.
**Mark complete** corrects false partial classifications; **Mark partial** reverses
that classification (partials remain outside the automatic shortlist).

Surplus eligible audio, identified partial attempts and explicit removal choices
are removed automatically at application shutdown. Flagged audio from sessions
with capture errors is included when explicitly flagged or identified as partial;
capture faults exclude complete takes from automatic musical ranking and retain
them for review. No timer applies the shortlist while the app stays open.
The separate inaudible-piano policy below can discard microphone intervals
immediately after analysis. Open Audio cleanup after stopping to protect takes
with **Keep this audio**. Unknown/uncertain takes remain for manual review. Cleanup
defers while recording, playing through the piano, saving or running background
jobs. Overlapping takes are left intact for correction. Keep flags are rechecked
under the same lock used for deletion.

**Delete audio** confirms an exact interval, removes its microphone samples and
generated/attached audio files, and packs retained audio into one FLAC file. A
span map preserves original timestamps for correlation. Samples are copied as
16-bit integers without resampling or quality loss. The old audio generation is
removed only after a durable metadata swap. Interrupted
cleanup resumes at startup as audio-only cleanup, including pending cleanup from
the earlier whole-recording policy.

Audio cleanup leaves MIDI files, event journals, CSV imports, MIDI exports,
segment labels, analyses and reports intact. MIDI playback/export, timeline edits,
undo and rebuild remain available. Rebuilding a MIDI timeline cannot restore
erased acoustic samples. Historical audio metrics can remain in saved analyses
even when the corresponding source audio has been removed.

**Delete session**, on every saved session row and in session detail, is a separate
explicit action for removing the entire session, including MIDI. Its confirmation
lists MIDI, audio, activities and reports. It also handles empty/no-MIDI sessions.
Recording/playback, saving or queued/running jobs must finish before deletion.
Database errors restore staged files. User notes, piece scores, learned references
and files already downloaded outside the app remain independent.

## FLAC quality

FLAC is lossless compression: decoding reconstructs the exact captured samples.
It reduces how many bytes represent them, not the audio information or quality.
It does not lower sample rate or bit depth. Higher compression effort trades
encoding time for size, without changing the decoded samples. It cannot repair
noise or clipping already present in the recording. See the
[official FLAC FAQ](https://www.xiph.org/flac/faq.html).

## Catalog and naming

Internal storage keeps identity stable:

```text
$CHOPIN_DATA_DIR/                         # default ~/.local/share/chopin-studio
  studio.sqlite3                        # piece labels, takes, boundaries, reports
  sessions/<session UUID>/
    events.jsonl                        # MIDI + session markers
    original.mid
    microphone.json                     # device, format, timing, faults
    microphone.flac                     # one source; before any manual removals
    microphone-retained-<UUID>.flac      # replaces the source after removals
                                        # only one of these generations is retained
    microphone.log
    microphone.pcm                      # only during capture / failed conversion
  exports/<activity UUID>/
    segment.mid
  reports/<analysis UUID>.json
```

Human-facing MIDI and microphone activity downloads share this stem:

```text
20261109T140500Z__n9-2__a1b2c3d4__e5f60718__12.500-312.500s__microphone.flac
20261109T140500Z__n9-2__a1b2c3d4__e5f60718__12.500-312.500s__midi.mid
```

Fields: UTC session start, stable piece ID (or `unidentified`), session ID prefix,
activity/take ID prefix, original-session bounds, source and extension. Timestamp
and IDs distinguish repeated attempts; bounds distinguish edits. The full UUIDs
remain authoritative in the database. Titles and inferred completeness are not
used as filesystem identity, so corrected labels do not move session masters.

For a manually curated archive, use `Recordings/Chopin/n9-2/2026/` and keep each
paired download together. Keep the same stem for a report or personal notes.
Treat different attempts as separate takes; do not overwrite the previous take
with a new “best” performance. Back up the full data directory to preserve the
catalog and all remaining recordings. Permanent deletions cannot be undone by timeline history. Downloaded exports are optional copies outside app-managed storage.


## Activity labels and full-piece practice

**Partial exercise** means work on a section or technical practice. **Full-piece exercise** is a whole-piece lesson/practice run, with mistakes, hesitations or restarts allowed; it sets the coverage flag while keeping an exercise label. **Complete performance** is a whole take and does not certify musical quality. These activity labels remain separate from the technical pitch assessment and capture-health status. Grouping attempts no longer changes their activity type. A user-confirmed full-piece exercise survives an equivalent timeline rebuild.

## Automatic headphone-style audio exclusion

After saving, background analysis compares sustained MIDI playing with the
microphone signal. When there is no discernible piano tone, the microphone
interval is automatically removed and excluded from the two-take audio shortlist.
The analysis and microphone metadata explain the decision. MIDI, its journal,
score analysis, labels and progress remain intact. MIDI-generated renders are
independent of the microphone source and remain usable.

This is an inference of inaudible piano, not a confirmed headphone-jack sensor:
headphones, muted piano output and a muted input can produce similar evidence.
The AP-470's published [MIDI implementation](https://www.casio.com/content/dam/casio/global/support/manuals/electronic-musical-instruments/pdf/008-en/a/AP470_midiimplementation_EN.pdf)
does not document a jack-status message, so the application does not infer a
physical plug from MIDI volume, pedal controllers, or the computer's audio jack.

The detector checks up to 64 MIDI onset groups across a take. It requires at
least eight reasonably played groups spanning four seconds and 95% microphone
coverage. It looks for changing energy at the played pitches and their first
four harmonics across several possible microphone delays. Audible classification
requires evidence for at least two different played pitches across at least 15%
of the sampled groups. The saved assessment records the matched pitches, group
counts and number of windows dominated by low hum.

When low-frequency noise dominates below the lowest played note, the detector
checks the remaining spectrum for quiet piano. Quiet or steady moderate audio
with no remaining tonal evidence can qualify for microphone cleanup. Complete
microphone-only takes with inconclusive tones or variable background noise go
to manual review outside the two-take ranking. Synthetic tests cover these
decisions. Physical piano/microphone acceptance remains open.

**Keep this audio** overrides automatic deletion; a detected inaudible microphone
take still does not consume a shortlist slot. Overlapping intervals are left
intact. Mixed sessions are compacted losslessly so audible neighbouring takes
keep their samples and original timestamps. Cleanup uses a durable deletion
record and can resume after failure. Existing saved microphone recordings are
checked in the background after restart once per audio-file version. Recordings
are never stopped or muted globally based on one take's detection.

### Loading the audio inventory

Audio cleanup reads stored-audio sizes without recursively inventorying MIDI,
reports, exports or other session artifacts. Rendered-file lookups are shared
across the request, and reference group counts and microphone metadata are reused
within each retention calculation. The response's session rows include
`audio_bytes`; the unused total-artifact `bytes` field is no longer returned.
Filesystem size checks run outside the database snapshot lock. Opening a piece's
Saved sessions calculates retention only for that piece, preserving its full
cross-session two-take ranking.

Cleanup refreshes four seconds after the previous request finishes. A slow
request therefore cannot accumulate more inventory requests. Leaving either
list cancels the browser request; load errors in cleanup are displayed with
an automatic retry. These are read-path changes; retention choices and deletion
rules are unchanged.

Audio availability uses the same nearest-sample boundaries as playback/export
and interval deletion. A fractional timestamp can overlap a retained span by
less than half a sample after a cut; that overlap contains no readable audio
and must not keep a deleted take in Audio cleanup. This also applies to recordings
already compacted by older versions, without rewriting their audio or deletion
history. The MIDI activity remains visible in Saved sessions, with no audio
removal flag when no stored audio remains for it.

Timeline edits and undo are atomic SQLite operations: an insertion/storage failure
rolls back boundaries, undo history and Keep protection together. This does not
change the separate recoverable audio-deletion protocol.
