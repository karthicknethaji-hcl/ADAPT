// DM Sans is bundled with the app (spec 01 FND-16), so no font is fetched from the internet.
import "@fontsource/dm-sans/400.css";
import "@fontsource/dm-sans/500.css";
import "@fontsource/dm-sans/700.css";
// The italic that "Not recorded" uses. Without it the browser slants the upright font itself.
import "@fontsource/dm-sans/400-italic.css";
import "./ui/tokens/tokens.css";
import "./ui/global.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";

const container = document.getElementById("root");
if (container === null) {
  throw new Error("The page has no #root element.");
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
