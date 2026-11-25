"""Offline piece identity suggestions from retained microphone audio."""

from collections import defaultdict

import numpy as np
from scipy.fft import rfft, rfftfreq
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks

from .microphone import audio_blocks
from .performance import groups

VERSION = "acoustic-pitch-attacks-v1"
LOW_PITCH, HIGH_PITCH = 33, 96
MIN_ATTACKS = 12
MAX_WINDOW_SECONDS = 18


def _pitch_frames(blocks):
    """Extract narrow-band fundamentals on a 20 ms grid in session time."""
    carry = np.empty(0)
    expected = None
    for timestamp, block, rate in blocks:
        if rate < 8000:
            return
        hop = round(rate * .020)
        size = round(rate * .090)
        if expected is None or abs(expected - timestamp) > 1 / rate:
            carry = np.empty(0)
        samples = np.concatenate((carry, block.mean(axis=1)))
        origin = timestamp - len(carry) / rate
        expected = timestamp + len(block) / rate
        if len(samples) < size:
            carry = samples
            continue
        frames = np.lib.stride_tricks.sliding_window_view(samples, size)[::hop]
        fft_size = 1 << (4 * size - 1).bit_length()
        spectrum = np.abs(rfft(frames * np.hanning(size), n=fft_size)) / size
        frequencies = rfftfreq(fft_size, 1 / rate)
        band = (frequencies >= 50) & (frequencies <= 2400)
        pitches = np.zeros((len(frames), HIGH_PITCH - LOW_PITCH + 1))
        for index, amplitude in enumerate(spectrum):
            band_amplitude = amplitude[band]
            floor = max(.00012, .14 * band_amplitude.max(), 12 * np.median(band_amplitude))
            peaks, _ = find_peaks(amplitude, height=floor)
            peaks = peaks[band[peaks]]
            if not len(peaks):
                continue
            # Parabolic interpolation lets us use the actual spectral peak
            # frequency instead of rounding each FFT bin to its nearest key.
            left, center, right = np.log(amplitude[peaks[:, None] + [-1, 0, 1]] + 1e-12).T
            shift = .5 * (left - right) / (left - 2 * center + right)
            fractional = 69 + 12 * np.log2((peaks + shift) * rate / fft_size / 440)
            keys = np.rint(fractional).astype(int)
            accepted = (np.abs(fractional - keys) <= .43) & (keys >= LOW_PITCH) & (keys <= HIGH_PITCH)
            np.maximum.at(pitches[index], keys[accepted] - LOW_PITCH, amplitude[peaks[accepted]])
        # Discount common overtones of louder fundamentals. Keep a stronger
        # independent attack at that key, including many played octaves.
        fundamentals = pitches.copy()
        for interval, weight in ((12, .65), (19, .35), (24, .25), (28, .17), (31, .12)):
            pitches[:, interval:] -= weight * fundamentals[:, :-interval]
        times = origin + (np.arange(len(frames)) * hop + size / 2) / rate
        yield times, np.maximum(pitches, 0)
        carry = samples[len(frames) * hop:]


def _attacks(folder, start, end):
    batches = list(_pitch_frames(audio_blocks(folder, start, end)))
    if not batches:
        return []
    times = np.concatenate([batch[0] for batch in batches])
    pitches = np.concatenate([batch[1] for batch in batches])
    # A short rise distinguishes the start of a tone from its decay. Restart
    # the comparison at gaps in the saved audio instead of joining the spans.
    attacks = []
    for indices in np.split(np.arange(len(times)), np.flatnonzero(np.diff(times) > .035) + 1):
        levels = pitches[indices]
        baseline = np.pad(levels, ((3, 0), (0, 0)))[:-3]
        rises = np.maximum(levels - baseline, 0)
        floor = np.maximum(.0003, .23 * maximum_filter1d(rises.max(axis=1), size=7))
        for key, strength in enumerate(rises.T):
            peaks, _ = find_peaks(np.pad(strength, 1), distance=5)
            for peak in peaks - 1:
                threshold = max(floor[peak], .16 * levels[:, key].max())
                stable = np.count_nonzero(levels[peak:peak + 4, key] >= threshold)
                if strength[peak] >= threshold and stable >= 3:
                    attacks.append({"onset": float(times[indices[peak]]), "pitch": key + LOW_PITCH})
    return sorted(attacks, key=lambda note: note["onset"])


def acoustic_candidates(folder, start, end, recognizer, check_cancel):
    """Return independent candidate lists from a bounded sample of the activity."""
    length = end - start
    offsets = [0] if length <= MAX_WINDOW_SECONDS else np.linspace(
        0, length - MAX_WINDOW_SECONDS, min(3, int(np.ceil(length / MAX_WINDOW_SECONDS)))
    )
    windows = []
    last_end = start
    for offset in offsets:
        check_cancel()
        left = max(last_end, start + offset)
        last_end = min(end, start + offset + MAX_WINDOW_SECONDS)
        if last_end <= left:
            continue
        notes = _attacks(folder, left, last_end)
        grouped = groups(notes)
        for subset in np.array_split(np.arange(len(grouped)), max(1, round(len(grouped) / 32))):
            if len(subset) < MIN_ATTACKS or len({max(grouped[i]["pitches"]) for i in subset}) < 6:
                continue
            excerpt = [notes[i] for group in subset for i in grouped[group]["indices"]]
            result = recognizer.match(excerpt, edges=False)
            windows.append(result.get("candidates", []))
    return windows


def _acoustic_support(windows, eligible=None):
    decisive = defaultdict(list)
    partial = defaultdict(list)
    for candidates in windows:
        ranked = [row for row in candidates if eligible is None or row["piece_id"] in eligible]
        if not ranked:
            continue
        best = ranked[0]
        if candidates[0]["identity_similarity"] - best["identity_similarity"] > .05:
            continue
        runner_up = ranked[1]["identity_similarity"] if len(ranked) > 1 else 0
        similarity = best["identity_similarity"]
        margin = similarity - runner_up
        overlap = best["polyphonic_overlap"]
        if best["query_coverage"] < .75:
            continue
        if similarity >= .82 and overlap >= .60 and margin >= .09:
            decisive[best["piece_id"]].append(best)
        elif similarity >= .54 and overlap >= .65 and margin >= .22:
            partial[best["piece_id"]].append(best)
    # Complex passages can drop several inner notes from each window. Require
    # two independent matches to distinct parts of the same score. Written
    # recurrences and restarts can place those windows out of score order.
    for piece, matches in partial.items():
        if any(
            first["reference_id"] == later["reference_id"]
            and min(first["reference_end"], later["reference_end"])
            <= max(first["reference_start"], later["reference_start"]) + 4
            for index, first in enumerate(matches)
            for later in matches[index + 1:]
        ):
            decisive[piece].extend(matches)
    return {
        piece: max(rows, key=lambda row: row["identity_similarity"])
        for piece, rows in decisive.items()
    }


def suggest_identity(windows, midi_match, midi_groups):
    """Use microphone evidence for identity only. Keep reliable MIDI decisions."""
    if midi_match.get("piece_id"):
        return None
    support = _acoustic_support(windows)
    audio = next(iter(support.values())) if len(support) == 1 else None
    if not midi_groups:
        return _suggestion(audio, "microphone", "Microphone match · review suggested")
    candidates = midi_match.get("candidates", [])
    plausible = {
        row["piece_id"] for row in candidates
        if row["identity_similarity"] >= .65 and row["query_coverage"] >= .65
        and candidates[0]["identity_similarity"] - row["identity_similarity"] <= .12
    }
    if plausible:
        # Listen only for plausible MIDI alternatives. Strong disagreement
        # from the full catalogue means the signals are inconclusive.
        corroborated = _acoustic_support(windows, plausible)
        if len(corroborated) == 1 and support.keys() <= corroborated.keys():
            agreed = next(iter(corroborated.values()))
            return _suggestion(agreed, "midi-and-microphone", "MIDI and microphone match · review suggested")
    elif midi_groups < MIN_ATTACKS:
        return _suggestion(audio, "microphone-fallback", "Microphone match · sparse MIDI · review suggested")
    return None


def _suggestion(candidate, source, label):
    if not candidate:
        return None
    return {
        "piece_id": candidate["piece_id"],
        "confidence": candidate["confidence"],
        "label": label,
        "source": source,
        "audio_evidence": {
            key: candidate[key] for key in (
                "reference_id", "identity_similarity", "query_coverage", "polyphonic_overlap",
            )
        },
        "version": VERSION,
    }
