import React from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

function render() {
  createRoot(document.getElementById("root")!).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  );
}

if (import.meta.env.MODE === "usage-study") {
  document.title = "Chopin Studio · Usage Study";
  void import("./usage/client")
    .then(({ startUsageStudy }) => startUsageStudy())
    .catch(console.error)
    .then(render);
} else {
  render();
}
