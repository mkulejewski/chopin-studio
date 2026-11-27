# Roadmap and implementation status

Reviewed against the working tree on **2026-11-12**. This file describes the current scope; [TODO](TODO.md) lists deferred work and [the documentation review](IMPLEMENTATION_REVIEW.md) records the evidence and corrections. The [next Learning pieces](TODO.md#next-pieces-to-implement) have a user-requested priority order recorded on **2026-11-14**; no delivery dates are assigned.

## Implemented workflows

| Area | Available now | Current boundary |
| --- | --- | --- |
| Recording | Durable MIDI capture/import/recovery; optional local microphone capture; desktop start/shutdown and disconnect handling | Physical-device, power-loss and long-session acceptance remains open |
| Library and scores | 44-work personal repertoire; PDF import/viewer; explicit acquisition scripts; MusicXML/MXL and labelled MIDI references; quality editor and page calibration | Source files are separate from the app; content/edition verification and catalogue expansion remain incomplete |
| Session organisation | Candidate piece/attempt timeline; editable boundaries, split/merge, groups, undo and MIDI/audio passage exports | Recognition, some aborted-opening splits and completeness labels remain heuristic |
| Analysis and progress | Strict pitch proxy, local tempo/velocity/pedal evidence; conservative musical comparison; staff/PDF exports; history and take comparison | A verified-reference technical level is not a musical-quality grade |
| Audio and reports | FluidSynth rendering; physical-piano playback/capture; WAV attachment; local reports and optional explicit OpenAI reports | sfizz/Pianoteq and local LLM adapters are absent; physical audio and real cloud acceptance remains open |
| Live following | MIDI phrase recognition, manual pin/open-score context, estimated continuation and gated page turns | Custom experimental follower; no repeat-aware Matchmaker integration or predictive early turns |
| Learning | Aeolian Harp, Heroic Polonaise and Nocturne Op. 15 No. 1 visible/hidden chunks, connections, per-hand progress, manual reviews, self-assessment, note rules/corrections, live staves and pedal repeat | Three model-reviewed lessons; pitch recall only; no spaced-review scheduler |
| Voice | Browser score-opening commands and Learning reason dictation | Browser recognition availability/privacy varies; this is separate from local microphone capture |

## Deferred development

The full checklist lives in [TODO](TODO.md). Its main themes are:

1. Extend Learning with reviewed new-piece lessons and authoring tools.
2. Add spaced/delayed review, independent starts and more flexible drill strategies.
3. Improve score-region display, guided acquisition and mistake review beyond the existing live staves.
4. Establish edition-specific references and scan coordinates, with a reviewed OMR workflow rather than unattended conversion.
5. Evaluate specialist repeat/restart following, finer page anchors and more robust ambiguity handling.
6. Add alternative renderer/provider adapters and benchmark offline processing at larger scales.
7. Explore optional piano LED lighting for Practice and Learning.

Missing PDFs/XML and unresolved page boundaries are **content/review work**. AP-470, touchscreen, audio-routing, soak and real-cloud checks are **acceptance work**. They are listed separately from absent software features.

## Optional piano LED lighting

The proposed Linux integration has two modes:

- **Practice (reactive).** Light the corresponding keys as the pianist plays,
  using live MIDI note events. The lighting follows the performance without
  needing a score or sending cues for upcoming notes.
- **Learning (predictive).** Cue upcoming keys for the selected passage and
  hand mode using the reviewed reference. Offer selectable levels such as full
  next-note or chord cues, hints after a hesitation or repeated difficulty, and
  lights off. Within the selected level, adjust the timing and frequency of
  cues as the learner progresses. Keep lights dark during unassisted recall
  and record any take that receives a cue as assisted.

Leave controller selection and the exact assistance settings open for future
design. Keep lighting independent of authoritative MIDI capture so a slow or
disconnected controller cannot interrupt recording. See the [implementation
checklist](TODO.md#piano-led-lighting).

## Historical plan

The original continuation began from `f701e29`, followed by backend commit `6cdef78` and later integrated changes. Its eight steps covered repertoire migration, acquisition, reference ingestion, offline organisation, analysis, optional audio/reports, live following and incremental validation. Those broad paths now exist. Counts such as “32 Python / 3 frontend / 14 browser tests” describe that earlier checkpoint; they are not current suite results. The chronological record remains in [VALIDATION](VALIDATION.md).


## Structural engineering completed (2026-11-16)

Domain/service and scoped-router boundaries, shared current-analysis selection,
atomic timeline edits, catalogue consolidation, workspace/Learning/review panels,
shared response types, score hooks and ordered stylesheet scopes are implemented.
Measured analytics optimizations and incremental Ruff/Prettier/CI configuration
are documented in [Refactoring](REFACTORING.md). This work adds no musical feature
or redesigned workflow; physical/long-duration/cloud acceptance stays separate.


## Optional Home Assistant integration

Consider an opt-in companion service, add-on or database hosted alongside
Home Assistant. A future service could share user-owned Paderewski PDFs,
reviewed digital counterparts, versioned lesson snapshots, manual learnt
flags, compatible stage summaries and review history. It could also share
other Chopin Studio state such as repertoire, objectives, selected reports and
aggregate technical statistics.

A future recording repository would require an explicit upload selection at
the device, including a preview of the data being transferred. The initial
phone design keeps recordings in memory and has no retained recording archive.
Any future opt-in upload feature needs its own consent and retention design.

Design the service for offline-first operation and network outages. Plan
approved local-network discovery, device enrolment and revocation, scoped
authentication and authorization, encrypted transport, data ownership and
repository backups. Use versioned schemas and reference fingerprints. Keep
stable device/change identities, portable import/export and explicit conflict
resolution. The [progress envelope](LEARNING_PROGRESS_FORMAT.md) is reusable
as the manual evidence exchange format. The standalone companion operates
without Home Assistant or any network service.
