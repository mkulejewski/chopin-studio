"""Linux course defaults layered over the shared, edition-bound reference."""

from functools import lru_cache


@lru_cache(maxsize=4)
def nocturne_four_measure_plan(load_reference):
    bundle = load_reference("n15-1")
    sections = list(bundle["sections"])
    ending_focus = (
        "Study 71–74 early. Isolate the cross-staff arpeggios in 73–74, "
        "then recall the four-bar ending in printed order."
    )
    sections[-1] = {**sections[-1], "focus": ending_focus}
    chunks = []
    for index, section in enumerate(sections):
        start, end = section["start"], section["end"]
        if 25 <= start <= 48:
            chunks.extend(chunk for chunk in bundle["chunks"] if chunk["section"] == index)
            continue
        for first in range(max(1, start), end + 1, 4):
            last = min(first + 3, end)
            includes_pickup = start == 0 and first == 1
            label = f"{first}–{last}"
            chunks.append({
                "start": 0 if includes_pickup else first,
                "end": last,
                "section": index,
                "label": f"pickup + {label}" if includes_pickup else label,
                "focus": section["focus"],
            })
    return {
        **bundle,
        "sections": sections,
        "chunks": chunks,
        "plan_summary": (
            "Study the quiet opening in four-bar chunks and learn the four-bar ending early. "
            "Study the varied return separately and give the short cadence at 69–70 its own practice. "
            "Learn the Con fuoco in two-bar chunks, mapping bass and melody before figuration. "
            "Practise the transitions, then assemble the opening, middle, return and whole piece."
        ),
    }
