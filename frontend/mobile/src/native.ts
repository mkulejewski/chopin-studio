type Reply = { id: number; data?: unknown; error?: string };
type NativeBridge = {
  postMessage(message: string): void;
  onmessage: ((event: { data: string }) => void) | null;
};

declare global {
  interface Window {
    chopinNative?: NativeBridge;
  }
}

let sequence = 0;

export async function phone<T>(
  operation: string,
  args: object = {},
): Promise<T> {
  const bridge = window.chopinNative;
  if (!bridge)
    throw new Error("Open this workspace in the Chopin Studio Android app.");
  const id = ++sequence;
  const previous = bridge.onmessage;
  return new Promise<T>((resolve, reject) => {
    const timeout = window.setTimeout(
      () => {
        pending.delete(id);
        reject(new Error("The phone did not respond."));
      },
      ["pick_progress", "save_progress", "share_progress"].includes(operation)
        ? 180_000
        : 20_000,
    );
    pending.set(id, (reply) => {
      clearTimeout(timeout);
      if (reply.error) reject(new Error(reply.error));
      else resolve(reply.data as T);
    });
    if (previous !== handleMessage) bridge.onmessage = handleMessage;
    bridge.postMessage(JSON.stringify({ id, operation, args }));
  });
}

const pending = new Map<number, (reply: Reply) => void>();
function handleMessage(event: { data: string }) {
  const reply: Reply = JSON.parse(event.data);
  const callback = pending.get(reply.id);
  pending.delete(reply.id);
  callback?.(reply);
}
