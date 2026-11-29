import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./app/App";
import "./app/index.css";

const container = document.getElementById("root");
if (container === null) {
  throw new Error("the application has no #root element to mount in");
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
