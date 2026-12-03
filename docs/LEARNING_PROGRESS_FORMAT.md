# Portable Learning progress v1

Use UTF-8 JSON with the schema identifier `chopin-learning-progress-v1`.
Current applications export manual chunk confirmations and reversals. On
Linux, manually completing hidden recall records the same confirmation as
marking the chunk learnt with the bookmark.
Automatically assessed stages and their reference/hand provenance are kept
locally. Linux also keeps its existing attempts and history.

The top-level fields are `schema`, `exported_at`, `application`, `device`
and `changes`. `application` is currently `chopin-studio-linux` or
`chopin-studio-android`. Installs generate a 32-character random lowercase
hexadecimal device ID. Times are recorded in UTC for display and audit.

Each entry in `changes` contains:

| Field | Meaning |
| --- | --- |
| `id` | Unique 32-character random lowercase hexadecimal change ID |
| `device`, `at` | Origin install and confirmation time |
| `learnt` | Boolean marking the chunk learnt or reversing that flag |
| `target` | `piece`, `revision`, SHA-256 `reference` fingerprint, SHA-256 stable `chunk`, inclusive `start`/`end`, inclusive `section.start`/`section.end` and `hand` (`both`, `right` or `left`) |
| `parents` | Change IDs for the same target that the confirmation supersedes |

The document lists parent entries before descendants and includes their full
ancestry. Each target binds the reference edition and corrections as well as
the exact measure range and section. Cosmetic labels, titles and display order
are outside chunk identity. Either device can preview a file without writing
changes. Imports join compatible entries by ID in a single transaction and
retain the original destination profile. Unfamiliar revisions, content and
boundaries are shown for review. Read the listed measures and hand, then mark
the compatible destination chunks independently after checking the music.
Malformed input and reused IDs with different contents fail the import.

A descendant supersedes its parents, including an explicit reversal.
Independent flags for different hands do not compete. Independent confirmations
with the same value agree. Concurrent learnt and unlearnt heads require an
explicit choice. That choice is a new entry superseding all competing heads.
Reimport detects already present IDs. Device timestamps play no role in
precedence. A local change between preview and merge requires a new preview.

Files are limited to 4 MiB and 16,000 changes. The format carries no MIDI,
attempt journal, raw note sequence, playback/analysis timeline, credential,
score scan or personal notes. Future transports can carry the same envelope
without changing its identity or conflict semantics.
