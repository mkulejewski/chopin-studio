import { useState } from "react";

export type ChunkIdentity = {
  piece: string;
  revision: string;
  reference: string;
  start: number;
  end: number;
  hand: string;
};

export type TransferPreview = {
  token: string;
  compatible: number;
  incompatible: ChunkIdentity[];
  conflicts: {
    key: string;
    target: ChunkIdentity;
    choices: { learnt: boolean; device: string; at: string }[];
  }[];
};

export const progressFilename = "chopin-learning-progress-v1.json";

export function downloadJson(name: string, value: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function describe(target: ChunkIdentity) {
  return `${target.piece} · measures ${target.start}–${target.end} · ${target.hand}`;
}

export function ProgressTransfer({
  load,
  save,
  share,
  preview,
  apply,
  lastStatus,
}: {
  load?: () => Promise<string | null>;
  save: () => Promise<string | null>;
  share?: () => Promise<string | null>;
  preview: (document: unknown) => Promise<TransferPreview>;
  apply: (
    document: unknown,
    token: string,
    decisions: Record<string, boolean>,
  ) => Promise<TransferPreview>;
  lastStatus?: string | null;
}) {
  const [pending, setPending] = useState<{
    document: unknown;
    preview: TransferPreview;
  }>();
  const [decisions, setDecisions] = useState<Record<string, boolean>>({});
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(operation: () => Promise<void>) {
    setBusy(true);
    try {
      await operation();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  }

  async function inspect(text: string | null) {
    if (text === null) return;
    setPending(undefined);
    setDecisions({});
    const document: unknown = JSON.parse(text);
    const result = await preview(document);
    setPending({ document, preview: result });
    setStatus("");
  }

  return (
    <div className="progress-transfer">
      <p>Transfer manual chunk flags and their reversals between devices.</p>
      <div className="button-row">
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            void run(async () => {
              const result = await save();
              if (result) setStatus(result);
            })
          }
        >
          Export Learning progress
        </button>
        {share && (
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void run(async () => {
                const result = await share();
                if (result) setStatus(result);
              })
            }
          >
            Share progress file
          </button>
        )}
        {load ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => void run(async () => inspect(await load()))}
          >
            Import Learning progress
          </button>
        ) : (
          <label>
            Import Learning progress
            <input
              type="file"
              accept="application/json,.json"
              disabled={busy}
              onChange={(event) => {
                const file = event.currentTarget.files?.[0];
                event.currentTarget.value = "";
                if (file)
                  void run(async () => {
                    if (file.size > 4 * 1024 * 1024)
                      throw new Error("Learning progress file is too large.");
                    await inspect(await file.text());
                  });
              }}
            />
          </label>
        )}
      </div>
      {(status || lastStatus) && <p role="status">{status || lastStatus}</p>}
      {pending && (
        <div className="progress-preview">
          <p>
            {pending.preview.compatible} compatible changes ·{" "}
            {pending.preview.incompatible.length} passages require review
          </p>
          {pending.preview.incompatible.length > 0 && (
            <details>
              <summary>
                Passages with different content or chunk boundaries
              </summary>
              <ul>
                {pending.preview.incompatible.map((target) => (
                  <li key={JSON.stringify(target)}>
                    {describe(target)} · {target.revision}
                  </li>
                ))}
              </ul>
              <p>
                Check these measures against the destination chunk map before
                marking them there.
              </p>
            </details>
          )}
          {pending.preview.conflicts.map(({ key, target, choices }) => (
            <fieldset key={key}>
              <legend>{describe(target)}</legend>
              <p>
                {choices
                  .map(
                    (choice) =>
                      `${choice.learnt ? "Learnt" : "Unlearnt"} on device ${choice.device.slice(0, 8)}`,
                  )
                  .join(" · ")}
              </p>
              <label>
                Resolve change
                <select
                  value={key in decisions ? String(decisions[key]) : ""}
                  onChange={(event) => {
                    const value = event.currentTarget.value;
                    if (value !== "")
                      setDecisions((previous) => ({
                        ...previous,
                        [key]: value === "true",
                      }));
                    else
                      setDecisions((previous) =>
                        Object.fromEntries(
                          Object.entries(previous).filter(([id]) => id !== key),
                        ),
                      );
                  }}
                >
                  <option value="">Choose…</option>
                  <option value="true">Mark learnt</option>
                  <option value="false">Mark unlearnt</option>
                </select>
              </label>
            </fieldset>
          ))}
          <div className="button-row">
            <button
              type="button"
              disabled={
                busy ||
                pending.preview.conflicts.some(({ key }) => !(key in decisions))
              }
              onClick={() =>
                void run(async () => {
                  const result = await apply(
                    pending.document,
                    pending.preview.token,
                    decisions,
                  );
                  setStatus(
                    `Imported ${result.compatible} compatible changes.`,
                  );
                  setPending(undefined);
                })
              }
            >
              Merge compatible progress
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => setPending(undefined)}
            >
              Cancel import
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
