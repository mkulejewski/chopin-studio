"""Edition-neutral comparison of written MusicXML events at rational score positions."""

from collections import Counter, defaultdict
from difflib import SequenceMatcher
from fractions import Fraction
from itertools import zip_longest

from defusedxml.ElementTree import fromstring

from ..symbolic import MAX_XML


def notation(node):
    return (
        node.tag,
        tuple(
            sorted(
                (k, v)
                for k, v in node.attrib.items()
                if k not in {"id", "default-x", "default-y", "relative-x", "relative-y"}
            )
        ),
        (node.text or "").strip(),
        tuple(map(notation, node)),
    )


def measures(path):
    if path.stat().st_size > MAX_XML:
        raise ValueError("Oversize MusicXML")
    root = fromstring(path.read_bytes())
    if root.tag != "score-partwise":
        raise ValueError("Score comparison requires partwise MusicXML")
    parts = []
    for part in root.findall("part"):
        result = []
        divisions = 1
        for bar in part.findall("measure"):
            pos = previous = Fraction(0)
            events, signs = [], []
            for node in bar:
                if node.tag == "attributes":
                    divisions = int(node.findtext("divisions", divisions))
                    if divisions < 1:
                        raise ValueError("Invalid MusicXML divisions")
                    signs.extend(
                        (str(pos), notation(x))
                        for x in node
                        if x.tag in ("time", "key", "clef", "transpose")
                    )
                if node.tag == "barline":
                    signs.extend(
                        (str(pos), notation(x))
                        for x in node
                        if x.tag in ("repeat", "ending")
                    )
                if node.tag == "print":
                    signs.extend(
                        (str(pos), (k, v))
                        for k, v in node.attrib.items()
                        if k in ("new-page", "new-system")
                    )
                duration = Fraction(node.findtext("duration", "0")) / divisions
                if node.tag in ("forward", "backup"):
                    pos += duration if node.tag == "forward" else -duration
                if node.tag != "note":
                    continue
                chord = node.find("chord") is not None
                grace = node.find("grace") is not None
                onset = previous if chord else pos
                step = node.findtext("pitch/step")
                octave = node.findtext("pitch/octave")
                alter = Fraction(node.findtext("pitch/alter", "0"))
                pitch = (
                    (12 * (int(octave) + 1) + "C D EF G A B".index(step) + alter)
                    if step and octave
                    else None
                )
                events.append(
                    dict(
                        onset=str(onset),
                        duration=str(duration),
                        pitch=str(pitch) if pitch is not None else None,
                        spelling=(step, str(alter), octave),
                        accidental=node.findtext("accidental"),
                        rest=node.find("rest") is not None,
                        chord=chord,
                        grace=grace,
                        staff=node.findtext("staff", "1"),
                        voice=node.findtext("voice", "1"),
                        ties=tuple(
                            sorted(x.get("type", "") for x in node.findall("tie"))
                        ),
                        ornaments=tuple(
                            map(notation, node.findall("notations/ornaments/*"))
                        ),
                        tuplet=tuple(map(notation, node.findall("time-modification"))),
                        dots=len(node.findall("dot")),
                        beam=tuple(map(notation, node.findall("beam"))),
                    )
                )
                if not chord:
                    previous = onset
                    if not grace:
                        pos += duration
            result.append(
                dict(
                    number=bar.get("number", ""),
                    pickup=bar.get("implicit", "no"),
                    signs=signs,
                    events=events,
                )
            )
        parts.append(result)
    return parts


def signature(bar):
    return tuple(
        sorted((Fraction(e["onset"]), e["pitch"] or "rest") for e in bar["events"])
    )


def aligned_bars(aa, bb):
    """Exact anchors partition the work. Align gaps by musical content, with
    explicit gaps and a minimum similarity for any proposed substitution."""
    ls, rs = list(map(signature, aa)), list(map(signature, bb))
    for tag, i, j, k, l in SequenceMatcher(None, ls, rs, autojunk=False).get_opcodes():
        if tag == "equal":
            yield from ((i + n, k + n, "paired") for n in range(j - i))
            continue
        size_a, size_b = j - i, l - k
        if size_a * size_b > 250000:
            yield (i, k, ("uncertain", j, l))
            continue

        def features(bar):
            events = bar["events"]
            return Counter(e["pitch"] or "rest" for e in events), Counter(
                signature(bar)
            )

        left, right = [features(b) for b in aa[i:j]], [features(b) for b in bb[k:l]]

        def overlap(x, y):
            return 2 * sum((x & y).values()) / max(1, x.total() + y.total())

        previous = [-0.35 * n for n in range(size_b + 1)]
        route = [bytearray([2] * (size_b + 1))]
        for x, (pitches, attacks) in enumerate(left, 1):
            row = [-0.35 * x]
            steps = bytearray([1])
            for y, (other, timed) in enumerate(right, 1):
                sim = 0.55 * overlap(pitches, other) + 0.45 * overlap(attacks, timed)
                match = (
                    previous[y - 1] + 2 * sim - 0.73 if sim >= 0.34 else -float("inf")
                )
                options = (match, previous[y] - 0.35, row[-1] - 0.35)
                best = max(options)
                row.append(best)
                steps.append(options.index(best))
            route.append(steps)
            previous = row
        x, y = size_a, size_b
        pairs = []
        while x or y:
            step = route[x][y]
            if step == 0:
                x -= 1
                y -= 1
                pairs.append((i + x, k + y, "paired"))
            elif step == 1:
                x -= 1
                pairs.append((i + x, None, "missing"))
            else:
                y -= 1
                pairs.append((None, k + y, "extra"))
        # Adjacent unmatched material on both sides has no reliable correspondence.
        pending = []

        def flush():
            if any(a is not None for a, b, t in pending) and any(
                b is not None for a, b, t in pending
            ):
                a = [v for v, _, _ in pending if v is not None]
                b = [v for _, v, _ in pending if v is not None]
                return [(min(a), min(b), ("uncertain", max(a) + 1, max(b) + 1))]
            return pending[:]

        for item in reversed(pairs):
            if item[2] == "paired":
                yield from flush()
                pending.clear()
                yield item
            else:
                pending.append(item)
        yield from flush()


def compare(left, right):
    issues = []

    def issue(reason, severity, part, bar, a, b, **location):
        issues.append(
            dict(
                id=len(issues) + 1,
                reason=reason,
                severity=severity,
                part=part,
                measure=bar,
                audiveris=a,
                homr=b,
                status="unresolved",
                **location,
            )
        )

    def compare_bar(part, number, a, b):
        if (a["number"], a["pickup"]) != (b["number"], b["pickup"]):
            issue("measure label", "important", part, number, a["number"], b["number"])
        if a["signs"] != b["signs"]:
            issue(
                "signature, layout or barline",
                "important",
                part,
                number,
                a["signs"],
                b["signs"],
            )
        attacks = defaultdict(lambda: ([], []))
        for idx, bar in enumerate((a, b)):
            for event in bar["events"]:
                attacks[event["onset"]][idx].append(event)
        for onset, (aa, bb) in attacks.items():
            # Cancel exact matches first, then pair by pitch and staff within one attack.
            pending = list(bb)
            unmatched = []
            for e in aa:
                if e in pending:
                    pending.remove(e)
                else:
                    unmatched.append(e)
            for e in unmatched:
                match = min(
                    pending,
                    key=lambda v: (
                        v["pitch"] != e["pitch"],
                        v["staff"] != e["staff"],
                        v["voice"] != e["voice"],
                    ),
                    default=None,
                )
                where = dict(onset=onset, staff=e["staff"], voice=e["voice"])
                if match is None:
                    issue("missing event", "critical", part, number, e, None, **where)
                    continue
                pending.remove(match)
                for key in e:
                    if e[key] != match[key]:
                        severity = (
                            "critical"
                            if key in ("pitch", "chord", "staff")
                            else "presentation"
                            if key == "beam"
                            else "important"
                        )
                        issue(key, severity, part, number, e[key], match[key], **where)
            for e in pending:
                issue(
                    "extra event",
                    "critical",
                    part,
                    number,
                    None,
                    e,
                    onset=onset,
                    staff=e["staff"],
                    voice=e["voice"],
                )

    for part, (aa, bb) in enumerate(
        zip_longest(measures(left), measures(right), fillvalue=[]), 1
    ):
        for i, k, status in aligned_bars(aa, bb):
            if status == "paired":
                compare_bar(part, i + 1, aa[i], bb[k])
            elif status == "missing" or status == "extra":
                issue(
                    "omitted measures",
                    "critical",
                    part,
                    (i if i is not None else k) + 1,
                    aa[i]["number"] if i is not None else None,
                    bb[k]["number"] if k is not None else None,
                )
            else:
                _, j, l = status
                issue(
                    "uncertain measure alignment",
                    "uncertain",
                    part,
                    i + 1,
                    [b["number"] for b in aa[i:j]],
                    [b["number"] for b in bb[k:l]],
                )
    return issues
