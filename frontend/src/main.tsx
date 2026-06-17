import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import { initSentry } from "./lib/sentry";
import { initWebVitals } from "./lib/web-vitals";
import { initStructuredLogger } from "./lib/structured-logger";
import { ErrorBoundary } from "./components/error-boundary";
import App from "./App";

initSentry();
initWebVitals();
initStructuredLogger();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
