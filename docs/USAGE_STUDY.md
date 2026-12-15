# Linux interface usage study

The analytical build measures the steps you take to finish common tasks in
Chopin Studio. It stores measurements and displays the report on your device.

## Build and launch

From the installed checkout, build with the usual resource cap:

```sh
scripts/test-capped pnpm --dir frontend build:usage-study
```

This produces `frontend/dist-usage-study`. Use **Save & shut down** to close
any running Studio instance before changing builds. Run `./start.sh
--usage-study` to open the analytical build with your usual repertoire and
recordings. The window title is **Chopin Studio · Usage Study**. The regular
launcher and desktop menu open the standard build.

Open **Settings & devices → Local usage study**. Use **Enable collection** to
opt in, **Pause collection** to stop measurement, and **Refresh report** to
see recent counts. **Clear history** asks for confirmation and removes all
collected measurements. If collection is enabled, it starts again with an
empty history. The preference persists across launches. A fresh data directory
starts with collection off. To opt in for a device without opening its app
window, run `.venv/bin/python -m chopin.platform.linux.usage_study enable` from
the checkout in the same environment you normally use to launch Studio.

## Read the report

- **Control activations** counts accepted mouse, touch and keyboard activations
  of app controls. Common controls have fixed names. Unlabelled controls are
  counted together as **Other controls**. Options for the study itself are
  excluded from the counts.
- **Foreground time by panel** counts time while the window is visible and
  focused, including time spent playing or reading with that panel in front.
  Hidden and unfocused time is excluded. Learning lessons and reviews have
  separate rows. This is separate from the played-time estimates in Progress.
- **Completed tasks** shows the median number of control activations and screen
  changes, and up to three frequent paths per task. The study covers opening a
  Practice score, opening Learning, opening a saved take in Analysis, recording
  and saving a Practice session, opening a review, starting a review take and
  returning to the lesson. Recording paths start with the record action. Review
  paths start at the review control or review setup, so a selected-chunk review
  can include opening the picker and choosing chunks. Entering or leaving
  review counts as a change between Learning panels even if the sidebar stays
  on Learning. Other navigation paths start with the first control activation
  after the preceding completed task or a gap of at least two minutes.

The report keeps the most recent 500 completed paths, with up to 12 control IDs
and 12 panel IDs per path. The full press and screen-change counts are included
in the medians. Control counts and foreground totals accumulate until cleared.
Automatic starts, pedal input and voice commands do not count as control
activations. Screen time and screen changes reflect displayed panels. A window
reload, interrupted write or abrupt exit can lose buffered observations.

The `usage-study.sqlite3` file lives in the active Chopin Studio data directory
alongside `studio.sqlite3`. It stores predefined control IDs, panel IDs, task
IDs and aggregate measurements. It contains no recording, score content,
free-form text, piece names or recording identifiers. Clearing the history
affects this file only. Backups made before clearing can still contain it.
