import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { ApiClient } from "../src/api/client";
import { AIStudioView } from "../src/components/ai/AIStudioView";
import { startFakeApi, type FakeApi } from "./helpers/fakeApi";

let api: FakeApi;
const notifications: Array<{ tone: string; message: string }> = [];

beforeAll(async () => {
  api = await startFakeApi();
});

afterAll(async () => {
  await api.close();
});

beforeEach(() => {
  api.calls.length = 0;
  api.ai.consent.length = 0;
  api.ai.ollamaReachable = true;
  api.ai.settings = { ...api.ai.settings, mode: "local_only", local_only_locked: false };
  notifications.length = 0;
});

function renderView(locale: "en" | "ar" = "en") {
  const client = new ApiClient({ baseUrl: api.url, token: "renderer-token" });
  return render(
    <AIStudioView
      client={client}
      locale={locale}
      onNotify={(tone, message) => notifications.push({ tone, message })}
    />,
  );
}

describe("AIStudioView", () => {
  it("lists providers without ever showing a stored key", async () => {
    renderView();

    await screen.findByText("Ollama (local)");
    expect(screen.getByText("Local only")).toBeTruthy();
    expect(screen.getByTestId("usage-summary").textContent).toContain("812");
    expect(screen.queryByText(/sk-/)).toBeNull();
  });

  it("checks the local engine and reports when it is offline", async () => {
    api.ai.ollamaReachable = false;
    renderView();

    await screen.findByText("Ollama (local)");
    fireEvent.click(screen.getByRole("button", { name: "Check Ollama" }));

    await waitFor(() => {
      expect(screen.getByTestId("ollama-state").textContent).toBe("Offline");
    });
    expect(notifications.at(-1)?.message).toBe("Ollama is not reachable.");
  });

  it("reports the local engine when it is online", async () => {
    renderView();

    await screen.findByText("Ollama (local)");
    fireEvent.click(screen.getByRole("button", { name: "Check Ollama" }));

    await waitFor(() => {
      expect(screen.getByTestId("ollama-state").textContent).toContain("Online");
    });
  });

  it("saves a new execution mode", async () => {
    renderView();

    await screen.findByText("Ollama (local)");
    fireEvent.click(screen.getByRole("radio", { name: "Hybrid" }));

    await waitFor(() => {
      expect(api.ai.settings.mode).toBe("hybrid");
    });
    const put = api.calls.find((call) => call.method === "PUT" && call.path === "/api/v1/ai/settings");
    expect(put?.body).toContain('"mode":"hybrid"');
  });

  it("adds a cloud provider with a key and shows it as stored", async () => {
    renderView();

    await screen.findByText("Ollama (local)");
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "OpenAI" } });
    fireEvent.change(screen.getByLabelText("API key"), { target: { value: "sk-test-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Add provider" }));

    await screen.findByText("OpenAI");
    expect(screen.getByText(/key stored/)).toBeTruthy();
    const post = api.calls.find(
      (call) => call.method === "POST" && call.path === "/api/v1/ai/providers",
    );
    expect(post?.body).toContain('"api_key":"sk-test-123"');
  });

  it("revokes a saved cloud consent", async () => {
    api.ai.consent.push({
      id: "consent-9",
      provider_id: "cloud",
      project_id: null,
      scope: "cloud_generation",
      purpose: "Generate content",
      data_summary: "Prompt text only.",
      granted: true,
      granted_at: new Date().toISOString(),
      revoked_at: null,
      expires_at: null,
    });
    renderView();

    await screen.findByText(/Generate content/);
    fireEvent.click(screen.getByRole("button", { name: "Revoke" }));

    await waitFor(() => {
      expect(screen.getByText("No active consent records.")).toBeTruthy();
    });
    expect(
      api.calls.some(
        (call) => call.method === "DELETE" && call.path === "/api/v1/ai/consent/consent-9",
      ),
    ).toBe(true);
  });

  it("renders in Arabic", async () => {
    renderView("ar");

    await screen.findByText("محرك الذكاء الاصطناعي");
    expect(screen.getByRole("button", { name: "فحص Ollama" })).toBeTruthy();
    expect(screen.getByText("محلي فقط")).toBeTruthy();
  });

  it("shows a load failure with a retry action", async () => {
    const client = new ApiClient({ baseUrl: "http://127.0.0.1:1", token: "x", timeoutMs: 500 });
    render(
      <AIStudioView
        client={client}
        locale="en"
        onNotify={(tone, message) => notifications.push({ tone, message })}
      />,
    );

    await screen.findByRole("alert");
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });
});
