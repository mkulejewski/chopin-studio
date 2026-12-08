"""Explicit, resumable preparation of journal time estimates for a stopped Linux studio."""

import argparse
import fcntl
from pathlib import Path

from .practice_time import PracticeTime
from .store import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    args = parser.parse_args()
    root = args.data_dir.resolve()
    if not (root / "studio.sqlite3").is_file():
        parser.error("Choose an existing Chopin Studio data directory")
    with (root / "backend.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Shut down Chopin Studio before running the backfill")
        store = Store(root)
        try:
            time = PracticeTime(store)
            measured = sum(
                time.evidence(sid, persist=True)["focused"] is not None
                for sid in time.sessions
            )
            print(
                f"Journal estimates available for {measured}/{len(time.sessions)} eligible sessions."
            )
            print("Score and recall histories read current saved evidence on demand.")
        finally:
            store.db.close()


if __name__ == "__main__":
    main()
