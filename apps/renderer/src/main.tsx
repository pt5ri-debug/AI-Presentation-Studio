import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { ApiClient } from "./api/client";
import { loadRuntimeConfig } from "./runtime";
import "./styles/global.css";

async function bootstrap(): Promise<void> {
  const runtime = await loadRuntimeConfig();
  document.documentElement.dataset.platform = runtime.platform;

  const client = new ApiClient({
    baseUrl: runtime.apiBaseUrl,
    token: runtime.appToken,
  });

  const container = document.getElementById("root");
  if (!container) {
    throw new Error("Root container is missing from index.html");
  }

  createRoot(container).render(
    <StrictMode>
      <App client={client} platform={runtime.platform} appVersion={runtime.appVersion} />
    </StrictMode>,
  );
}

void bootstrap();
