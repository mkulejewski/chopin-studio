"""Isolated browser fixture that analyses synthetic MIDI against a reviewed test score."""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from chopin.store import Store
from test_practice import reference
from test_progress_workspace import SCORE, analysed_take


def main():
    if os.environ.get("CHOPIN_NO_HARDWARE") != "1":
        raise RuntimeError(
            "The Progress browser fixture requires isolated no-hardware mode"
        )
    root = Path(os.environ["CHOPIN_DATA_DIR"]).resolve()
    if root.parent.parent != Path("/tmp") or not root.parent.name.startswith(
        "chopin-progress-browser-"
    ):
        raise RuntimeError("Create the generated Progress browser directory first")
    store = Store(root)
    reference(store, pitches=SCORE)
    now = datetime.now(timezone.utc)
    for index in range(3):
        analysed_take(
            store,
            index,
            changes=[(8, 54)] if index < 2 else [],
            date=now - timedelta(days=4 - index),
        )
    store.db.close()


if __name__ == "__main__":
    main()
