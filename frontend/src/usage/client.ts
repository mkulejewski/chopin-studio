import { api, json } from "../api";
import { touchControl, usageEvent, type Signal } from "./bridge";
import {
  actions,
  UsageWindow,
  type Action,
  type Panel,
  type Preference,
  type Report,
} from "./model";

const endpoint = "/usage-study";
let basePanel: Panel | null = "practice";
let reviewing = false;
let preference: Preference | undefined;
let study: UsageWindow | undefined;
let channel: BroadcastChannel | undefined;
const observers = new Set<() => void>();
const inFlight = new Set<Promise<void>>();
const panel = () =>
  basePanel === "learning" && reviewing ? "learning-review" : basePanel;
const foreground = () => !document.hidden && document.hasFocus();

function show(visible = foreground()) {
  study?.show(panel(), performance.now(), visible);
}

function apply(next: Preference) {
  if (preference && next.generation <= preference.generation) return;
  preference = next;
  study = next.enabled ? new UsageWindow(panel()) : undefined;
  show();
  observers.forEach((notify) => notify());
}

export const subscribe = (notify: () => void) => {
  observers.add(notify);
  return () => {
    observers.delete(notify);
  };
};
export const getPreference = () => preference;
export const loadPreference = async () =>
  apply(await api<Preference>(endpoint));

function flush(visible = foreground()) {
  if (!study || !preference) return;
  const batch = study.drain(panel(), performance.now(), visible);
  if (
    !Object.keys(batch.actions).length &&
    !Object.keys(batch.panels).length &&
    !batch.journeys.length
  )
    return;
  // Each batch is sent once. A failed request cannot block a practice operation.
  const pending = api<Preference>(endpoint + "/batch", {
    ...json("POST", { generation: preference.generation, ...batch }),
    keepalive: true,
  })
    .then(apply)
    .catch(() => undefined)
    .finally(() => inFlight.delete(pending));
  inFlight.add(pending);
}

export async function getReport() {
  flush();
  await Promise.all(inFlight);
  return api<Report>(endpoint + "/report");
}

export async function setEnabled(enabled: boolean) {
  if (!enabled) {
    flush();
    await Promise.all(inFlight);
  }
  const next = await api<Preference>(endpoint, json("PUT", { enabled }));
  apply(next);
  channel?.postMessage(next);
}

export async function clearHistory() {
  const next = await api<Preference>(endpoint + "/history", {
    method: "DELETE",
  });
  apply(next);
  channel?.postMessage(next);
}

function control(element: Element) {
  if (
    !study ||
    !foreground() ||
    element.closest("[data-usage-exclude]") ||
    element.matches(":disabled, [aria-disabled='true']")
  )
    return;
  const id = element.getAttribute("data-usage-action");
  study.press(
    id && Object.hasOwn(actions, id) ? (id as Action) : "other",
    performance.now(),
  );
}

export function startUsageStudy() {
  if (typeof BroadcastChannel !== "undefined") {
    channel = new BroadcastChannel("chopin-usage-study");
    channel.addEventListener("message", (event: MessageEvent<Preference>) =>
      apply(event.data),
    );
  }
  window.addEventListener(usageEvent, (event) => {
    const signal = (event as CustomEvent<Signal>).detail;
    switch (signal.kind) {
      case "panel":
        basePanel = signal.panel;
        show();
        break;
      case "learning-review":
        reviewing = signal.active;
        show();
        break;
      case "learning-start":
        study?.startLearning(signal.task, performance.now());
        break;
      case "finish":
        study?.complete(signal.task, signal.destination);
        break;
      case "record-start":
        study?.startRecording(performance.now());
        break;
      case "record-cancel":
        study?.cancelRecording();
        break;
    }
  });
  document.addEventListener(touchControl, (event) => {
    if (event.target instanceof Element) control(event.target);
  });
  document.addEventListener(
    "click",
    (event) => {
      if (!study || !event.isTrusted || !(event.target instanceof Element))
        return;
      const button = event.target.closest(
        "button, a[href], summary, [role='button'], input[type='button'], input[type='submit']",
      );
      if (button && !button.hasAttribute("data-usage-touch")) control(button);
    },
    true,
  );
  document.addEventListener(
    "change",
    (event) => {
      const field = event.target;
      if (
        event.isTrusted &&
        field instanceof Element &&
        field.matches("select, input[type='checkbox'], input[type='radio']")
      )
        control(field);
    },
    true,
  );
  const wake = () => {
    show();
    void loadPreference().catch(() => {});
  };
  document.addEventListener("visibilitychange", () =>
    document.hidden ? flush(false) : wake(),
  );
  window.addEventListener("blur", () => flush(false));
  window.addEventListener("focus", wake);
  window.addEventListener("pagehide", () => flush(false));
  window.setInterval(() => flush(), 8_000);
  void loadPreference().catch(() => {});
}
