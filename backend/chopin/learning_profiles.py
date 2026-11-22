"""Versioned Learning profile persistence, independent of recorder control."""

import copy
import json
from .learning_definition import DEFAULTS


def inherit_both_hands_progress(profile):
    """Completed both-hands stages also count for either staff alone.

    Keep repetition streaks and self-assessment records specific to their mode;
    inheriting a completed stage does not invent a separate-hand performance.
    """
    selected = profile.get("hand", "both")
    saved = profile.setdefault("hand_progress", {})
    both = profile if selected == "both" else saved.get("both")
    if not both or not both["stage_index"]:
        return profile
    for hand in ("right", "left"):
        progress = profile if selected == hand else saved.setdefault(
            hand, {"stage_index": 0, "streak": 0, "completed": []}
        )
        if progress["stage_index"] < both["stage_index"]:
            progress.update(
                stage_index=both["stage_index"],
                streak=0,
                completed=copy.deepcopy(both["completed"]),
                automatic_completed=copy.deepcopy(both.get("automatic_completed", {})),
                manual_streak=False,
            )
    return profile


def load_profile(store, bundle, *, config_defaults=DEFAULTS):
    rows = store.query(
        "SELECT * FROM learning_profiles WHERE piece_id=?", (bundle["piece_id"],)
    )
    if rows:
        state = json.loads(rows[0]["state"])
        if rows[0]["revision"] == bundle["revision"]:
            state["config"] = {**config_defaults, **state["config"]}
            state.setdefault("corrections", [])
            state.setdefault("hand", "both")
            state.setdefault("hand_progress", {})
            return inherit_both_hands_progress(state)
        # Retain old attempts; a new source requires fresh progress and rules.
    fresh = {
        "config": dict(config_defaults),
        "chunks": bundle["chunks"],
        "variants": [],
        "corrections": [],
        "stage_index": 0,
        "streak": 0,
        "completed": [],
        "generation": 0,
        "hand": "both",
        "hand_progress": {},
    }
    if rows and rows[0]["revision"] == bundle.get("previous_revision"):
        # Scan-study judgements cannot become verified pitch evidence. Keep
        # the entire previous profile as historical data, including custom
        # chunks/rules and every hand's progress; retain routine preferences.
        fresh["previous_profile"] = {
            "revision": rows[0]["revision"],
            "state": copy.deepcopy(state),
        }
        fresh["config"] = {**config_defaults, **state["config"]}
        fresh["hand"] = state.get("hand", "both")
        fresh["generation"] = state.get("generation", 0) + 1
    return fresh


def save_profile(store, bundle, profile):
    inherit_both_hands_progress(profile)
    store.execute(
        "INSERT OR REPLACE INTO learning_profiles VALUES(?,?,?)",
        (bundle["piece_id"], bundle["revision"], json.dumps(profile)),
    )
