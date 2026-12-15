import React from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { startUsageStudy } from "./usage/client";
import "./style.css";

startUsageStudy();
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
