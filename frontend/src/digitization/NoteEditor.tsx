import { useEffect, useState } from "react";

const order =
  "grace cue chord pitch unpitched rest duration tie instrument footnote level voice type dot accidental time-modification stem notehead notehead-text staff beam notations lyric play listen".split(
    " ",
  );
function child(note: Element, name: string, value: string | null) {
  const old = note.querySelector(":scope > " + name);
  if (value === null) {
    old?.remove();
    return;
  }
  const n = old ?? note.ownerDocument.createElement(name);
  n.textContent = value;
  if (!old)
    note.insertBefore(
      n,
      [...note.children].find(
        (e) => order.indexOf(e.tagName) > order.indexOf(name),
      ) ?? null,
    );
}

const pitchAccidentals: Record<number, string> = {
  [-2]: "𝄫",
  [-1]: "♭",
  0: "",
  1: "♯",
  2: "𝄪",
};

function eventPitch(note: Element) {
  const pitch = note.querySelector(":scope > pitch");
  if (!pitch) return note.querySelector(":scope > rest") ? "Rest" : "Unpitched";
  const step = pitch.querySelector("step")?.textContent ?? "";
  const octave = pitch.querySelector("octave")?.textContent ?? "";
  const alter = Number(pitch.querySelector("alter")?.textContent ?? 0);
  const accidental = pitchAccidentals[alter];
  return accidental === undefined
    ? `${step}${octave} (alter ${alter})`
    : `${step}${accidental}${octave}`;
}

export function NoteEditor({
  fragment,
  selected,
  choose,
  preview,
  save,
  disabled,
}: {
  fragment: string;
  selected: string;
  choose: (id: string) => void;
  preview: (fragment: string) => void;
  save: (fragment: string) => void;
  disabled: boolean;
}) {
  const [draft, setDraft] = useState(fragment);
  const [offset, setOffset] = useState(0);
  const [timingError, setTimingError] = useState("");
  useEffect(() => setDraft(fragment), [fragment]);
  const doc = new DOMParser().parseFromString(draft, "text/xml");
  const bar = doc.documentElement;
  const notes = [...bar.querySelectorAll(":scope > note")];
  const note = notes.find((n) => n.id === selected);
  function showDraft() {
    const value = new XMLSerializer().serializeToString(bar);
    setDraft(value);
    preview(value);
  }
  function update(fn: (n: Element) => void) {
    if (note) {
      fn(note);
      showDraft();
    }
  }
  function tie(n: Element, types: string[]) {
    n.querySelectorAll(":scope > tie, :scope > notations > tied").forEach(
      (tag) => tag.remove(),
    );
    if (!types.length) return;
    const notations =
      n.querySelector(":scope > notations") ?? doc.createElement("notations");
    if (!notations.parentNode) n.append(notations);
    for (const type of types) {
      const sound = doc.createElement("tie");
      sound.setAttribute("type", type);
      n.insertBefore(
        sound,
        [...n.children].find(
          (e) => order.indexOf(e.tagName) > order.indexOf("tie"),
        ) ?? null,
      );
      const written = doc.createElement("tied");
      written.setAttribute("type", type);
      notations.append(written);
    }
  }
  function setOrnament(n: Element, name: string) {
    const notations =
      n.querySelector(":scope > notations") ?? doc.createElement("notations");
    let ornaments = notations.querySelector(":scope > ornaments");
    for (const item of ornaments?.querySelectorAll(
      ":scope > trill-mark, :scope > turn, :scope > mordent, :scope > inverted-mordent",
    ) ?? [])
      item.remove();
    if (name) {
      if (!notations.parentNode) n.append(notations);
      if (!ornaments) {
        ornaments = doc.createElement("ornaments");
        notations.append(ornaments);
      }
      ornaments.prepend(doc.createElement(name));
    }
    if (ornaments && !ornaments.children.length) ornaments.remove();
  }
  function moveAttack(n: Element) {
    let cursor = 0;
    for (const event of bar.children) {
      if (event === n) break;
      const duration = Number(
        event.querySelector(":scope > duration")?.textContent ?? 0,
      );
      if (event.tagName === "backup") cursor -= duration;
      if (
        event.tagName === "forward" ||
        (event.tagName === "note" &&
          !event.querySelector(":scope > chord, :scope > grace"))
      ) {
        cursor += duration;
      }
    }
    if (!Number.isSafeInteger(offset) || !offset || cursor + offset < 0) {
      setTimingError("Use a nonzero whole division offset within the measure.");
      return;
    }
    const movement = (distance: number) => {
      const control = doc.createElement(distance > 0 ? "forward" : "backup");
      const duration = doc.createElement("duration");
      duration.textContent = String(Math.abs(distance));
      control.append(duration);
      return control;
    };
    let last = n;
    while (last.nextElementSibling?.matches("note:has(> chord)"))
      last = last.nextElementSibling;
    n.before(movement(offset));
    last.after(movement(-offset));
    setTimingError("");
    setOffset(0);
    showDraft();
  }
  function pitched(n: Element, step: string, alter: number, octave: number) {
    child(n, "rest", null);
    child(n, "pitch", "");
    const p = n.querySelector("pitch")!;
    for (const [key, value] of Object.entries({ step, alter, octave })) {
      const e = doc.createElement(key);
      e.textContent = String(value);
      p.append(e);
    }
    child(
      n,
      "accidental",
      (
        {
          "-2": "flat-flat",
          "-1": "flat",
          "0": "natural",
          "1": "sharp",
          "2": "double-sharp",
        } as Record<string, string>
      )[alter] ?? null,
    );
  }
  const step = note?.querySelector("pitch > step")?.textContent ?? "C";
  const alter = Number(note?.querySelector("pitch > alter")?.textContent ?? 0);
  const octave = Number(
    note?.querySelector("pitch > octave")?.textContent ?? 4,
  );
  function shift(semitones: number) {
    const pitch =
      12 * (octave + 1) + "C D EF G A B".indexOf(step) + alter + semitones;
    if (pitch < 0 || pitch > 127) return;
    const letters = "CCDDEFFGGAAB",
      natural = "C D EF G A B";
    const letter = letters[pitch % 12];
    update((n) =>
      pitched(
        n,
        letter,
        (pitch % 12) - natural.indexOf(letter),
        Math.floor(pitch / 12) - 1,
      ),
    );
  }
  return (
    <section>
      <h3>Correct measure</h3>
      <label>
        Printed measure number
        <input
          value={bar.getAttribute("number") ?? ""}
          onChange={(e) => {
            if (bar.tagName !== "measure") return;
            bar.setAttribute("number", e.target.value);
            showDraft();
          }}
        />
      </label>
      <label>
        Musical event
        <select value={note?.id ?? ""} onChange={(e) => choose(e.target.value)}>
          <option value="">Select a note or rest</option>
          {notes.map((n, i) => (
            <option key={n.id} value={n.id}>
              {i + 1}. {eventPitch(n)} · staff{" "}
              {n.querySelector("staff")?.textContent ?? "1"} · voice{" "}
              {n.querySelector("voice")?.textContent ?? "1"}
            </option>
          ))}
        </select>
      </label>
      {note && (
        <div className="form-grid">
          <label>
            Step
            <select
              value={step}
              onChange={(e) =>
                update((n) => pitched(n, e.target.value, alter, octave))
              }
            >
              {[..."CDEFGAB"].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            Alteration
            <select
              value={alter}
              onChange={(e) =>
                update((n) => pitched(n, step, Number(e.target.value), octave))
              }
            >
              {[-2, -1, 0, 1, 2].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            Octave
            <input
              type="number"
              value={octave}
              min={0}
              max={9}
              onChange={(e) =>
                update((n) => pitched(n, step, alter, Number(e.target.value)))
              }
            />
          </label>
          <button onClick={() => shift(-1)}>Pitch down</button>
          <button onClick={() => shift(1)}>Pitch up</button>
          {["staff", "voice", "duration", "type"].map((k) => (
            <label key={k}>
              {k}
              <input
                value={note.querySelector(k)?.textContent ?? ""}
                onChange={(e) =>
                  update((n) => child(n, k, e.target.value || null))
                }
              />
            </label>
          ))}
          <label>
            Chord tone
            <input
              type="checkbox"
              checked={!!note.querySelector("chord")}
              onChange={(e) =>
                update((n) => child(n, "chord", e.target.checked ? "" : null))
              }
            />
          </label>
          <label>
            Shift attack in MusicXML divisions
            <input
              type="number"
              step={1}
              value={offset}
              onChange={(e) => setOffset(e.target.valueAsNumber || 0)}
            />
          </label>
          <button
            disabled={!offset || !!note.querySelector("chord")}
            onClick={() => moveAttack(note)}
          >
            Move attack
          </button>
          {timingError && <p role="status">{timingError}</p>}
          <label>
            Grace note
            <input
              type="checkbox"
              checked={!!note.querySelector("grace")}
              onChange={(e) =>
                update((n) => {
                  child(n, "grace", e.target.checked ? "" : null);
                  child(n, "duration", e.target.checked ? null : "1");
                })
              }
            />
          </label>
          <label>
            Tie
            <select
              value={[...note.querySelectorAll(":scope > tie")]
                .map((t) => t.getAttribute("type"))
                .sort()
                .join(",")}
              onChange={(e) =>
                update((n) =>
                  tie(n, e.target.value.split(",").filter(Boolean).reverse()),
                )
              }
              disabled={!note.querySelector("pitch")}
            >
              <option value="">None</option>
              <option value="start">Start</option>
              <option value="stop">Stop</option>
              <option value="start,stop">Continue</option>
            </select>
          </label>
          <label>
            Ornament
            <select
              value={
                note.querySelector(
                  "ornaments > :is(trill-mark, turn, mordent, inverted-mordent)",
                )?.tagName ?? ""
              }
              onChange={(e) => update((n) => setOrnament(n, e.target.value))}
              disabled={!note.querySelector("pitch")}
            >
              <option value="">None</option>
              <option value="trill-mark">Trill</option>
              <option value="turn">Turn</option>
              <option value="mordent">Mordent</option>
              <option value="inverted-mordent">Inverted mordent</option>
            </select>
          </label>
          <button
            onClick={() =>
              update((n) => {
                child(n, "pitch", null);
                child(n, "accidental", null);
                child(n, "chord", null);
                tie(n, []);
                child(n, "rest", "");
              })
            }
          >
            Make rest
          </button>
          <button
            onClick={() =>
              update((n) => {
                const copy = n.cloneNode(true) as Element;
                copy.id = "n" + crypto.randomUUID();
                n.after(copy);
                choose(copy.id);
              })
            }
          >
            Add note after
          </button>
          <button
            onClick={() =>
              update((n) => {
                n.remove();
                choose("");
              })
            }
          >
            Delete event
          </button>
        </div>
      )}
      {!notes.length && bar.tagName === "measure" && (
        <button
          onClick={() => {
            const n = doc.createElement("note");
            n.id = "n" + crypto.randomUUID();
            pitched(n, "C", 0, 4);
            child(n, "duration", "1");
            bar.insertBefore(n, bar.querySelector(":scope > barline"));
            choose(n.id);
            showDraft();
          }}
        >
          Add note
        </button>
      )}
      <details>
        <summary>Edit measure notation and timing</summary>
        <label>
          Measure MusicXML
          <textarea
            rows={10}
            value={draft}
            onChange={(e) => {
              setDraft(e.target.value);
              preview(e.target.value);
            }}
          />
        </label>
        <p>
          To split or merge adjacent measures, wrap their replacements in{" "}
          <code>&lt;measures replace="2"&gt;</code> with the number of existing
          measures to consume.
        </p>
      </details>
      <button
        disabled={disabled || fragment === draft}
        onClick={() => save(draft)}
      >
        Save corrected measure
      </button>
    </section>
  );
}
