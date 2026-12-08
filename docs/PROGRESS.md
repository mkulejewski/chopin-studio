# Practice progress

Use **Progress** on Linux to review practice time, the development of an individual piece, recurring musical difficulties, recall, and objectives. **Practice Suggestions** offers flexible work based on saved evidence and repertoire priorities. You choose the passage, pace, and amount of practice.

## Overview and practice time

Choose **7 days**, **30 days**, **90 days**, **Year**, **All time**, or **Custom**. The calendar uses the browser's local timezone and includes days without recorded or manually logged practice. A recording that crosses midnight is split by its elapsed time across the local dates, including daylight-saving changes.

- **Recorded** is elapsed time in eligible saved recordings or activities. Time within an identified piece is based on its unioned timeline intervals and its saved Learning attempts. The diary can also include unassigned playing.
- **Active playing** estimates time supported by MIDI attacks and key releases, bridging nearby events by up to three seconds by default.
- **Estimated focused** includes active playing and bridges gaps of up to 30 seconds between nearby playing intervals. MIDI timestamps provide an estimate of study time.
- **Estimated idle** is time outside those focused intervals within recordings with MIDI evidence. Active time is already included in focused time.
- **Manually logged** is a separate total. Use **Log practice** for acoustic piano, score study, Android or other activity. Give the entry its actual date and optionally select a piece.

Thresholds live under **Evidence settings**. Key holds are capped at ten seconds by default. Application-control and sustain pedal events contribute no time by themselves. Capture-loss and disconnect markers break runs. Where the retained journal provides no MIDI evidence, the active, focused and idle measurements are unavailable. Audio-only recordings contribute recorded time. Headphone or audio cleanup with the MIDI journal retained preserves eligible MIDI estimates.

Imported performances, simulation and Score Certification are excluded from personal time and problem frequency. Imported performances remain accessible in Analysis. Discarded and deleted activity is excluded according to the current timeline and deletion spans. Split, merge, reassignment and undo use current activity boundaries. Time assigned to several pieces or objectives may overlap. Add the separate categories only when the time intervals are disjoint.

## Repertoire development

Choose a piece from **Repertoire**, or use **View Progress** on its Library card. A piece has its own time and first and latest recorded practice dates, personal assessment history, measure map, comparable saved attempts, recall, and objectives. A note or personal mastery edit made after the history migration is dated when saved. Existing personal fields remain the starting state.

Choose the reference revision, type of take, aligned range, and technical metric before interpreting a trend. Choose calendar time, cumulative estimated focused hours, comparable attempt number or independent practice day for the chart. The horizontal focused-time scale uses observed time up to an attempt. Missing journal time leaves gaps in this accounting. Only comparable saved analyses appear together. The chart treats pitch, tempo, key holds, velocity, voicing and pedal as separate quantities. Local timing flags can reflect deliberate interpretation. Consult the saved performance before drawing a conclusion.

The measure map uses the active digital reference's measure labels. Each button describes the evidence, including unanalysed and provisional states. Select a measure and optionally extend the range. Open it in Practice, start a self-assessed recall, inspect the reference, or create an objective. Older references remain available through saved Analysis and historical problem evidence.

## Problem passages and targeted practice

See the [problem workflow](PROBLEM_PASSAGES.md) for what counts as an assessed opportunity, how resolution is evaluated, how to check the reference, and how to practise from a problem card.

## Learning and recall

Progress groups Learning recall by measure range, hand, type, lesson revision and note-rule snapshot. It displays assisted and self-assessed recall separately from automatically assessed passes. A manual learnt flag describes your assessment. Review intervals initially use 1, 3, 7, 14, 30 and 60 days and can be changed in **Evidence settings**. An assessed pass at or after the interval increases it. A failure on a later day shortens it. Immediate repetitions remain visible without moving the review interval forward. Dates are heuristic review prompts.

**Review from memory** can also conceal a piece in Practice and record a self-assessed passage, connection, random-start or whole-piece test, with optional notes and hand selection. Learning supplies reviewed-reference grading for supported authored lessons. Self-assessment leaves automatic Learning stages and scores unchanged.

## Objectives and Practice Suggestions

An objective can describe your goal in words, associate other pieces, include an optional target and baseline, and keep dated observations, milestones and status changes. Explicit interval attribution remains available for earlier recordings. Targeted Practice captures the selected problem range and clips its estimate to aligned playing within that range. The same practice may address multiple problems.

Suggestions explain their evidence and link to a problem, piece, Learning or objective. Pin suggestions, postpone them for a week, dismiss individual suggestions, or disable categories. Dismissing a suggestion leaves its recordings, analyses and problem history available. See [problem workflow](PROBLEM_PASSAGES.md) for score-review and resolution safeguards.

## Historical reconstruction

Existing analyses with score-comparison groups can supply occurrences, opportunities and technical evidence immediately. Aggregate-only results retain their original history and may need reanalysis through **Analyse activity** to supply details. Original journals, recordings, source scores and analyses are preserved. Missing journals produce unavailable time estimates. Existing mastery and manually learnt milestones keep their original provenance.

Linux can precompute journal time estimates for an existing data directory. Shut down the service for that directory, then run from the repository root with its absolute path.

```sh
scripts/test-capped .venv/bin/python -m chopin.progress_backfill --data-dir /absolute/path/to/chopin-studio
```

The command acquires the Linux service lock and saves one versioned result per journal. Restart with the same arguments after interruption. Matching records are reused. Journal metadata, duration and thresholds form the cache signature. The timeline and reference eligibility are checked at read time. Restore a backup before experimenting with migrations. No historical processing of a personal data directory is required to use the workspace.

## My repertoire export

Linux replaces `exports/my-repertoire.md` under the app data directory on orderly shutdown, after saving active capture and draining pending analysis. **Save & shut down** refreshes it. Closing the Practice window leaves the backend running. A forced termination can leave the last successful snapshot in place.

The summary includes personal repertoire notes and mastery, current eligible technical assessments, Learning stages and manual learnt ranges, recorded and estimated focused time, recall, recurring or resolved problems, and open objectives when evidence is available. The **Progress** workspace also downloads dated local JSON summaries and piece reports, plus a CSV problem report. Open the dated downloads to retain successive snapshots. Review exported content before sharing it.

The Android companion keeps its separate offline manual Learning progress format. Linux can include imported manual learnt flags in the repertoire summary. See [platform differences](ANDROID_PORT.md#linux-and-android-differences).
