import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import Root from "./Root.jsx";
import "./colors.css";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);
