import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// jsdom provides its own AbortController/AbortSignal, but the fetch injected by
// Node rejects signals from another realm ("Expected signal to be an instance of
// AbortSignal"). Bridge the contract so the production timeout path is still
// exercised: aborting the controller still rejects the request with AbortError.
const nodeFetch = globalThis.fetch;
globalThis.fetch = ((input: RequestInfo | URL, init: RequestInit = {}) => {
  const { signal, ...rest } = init;
  const request = nodeFetch(input, rest);
  if (!signal) {
    return request;
  }
  return new Promise<Response>((resolve, reject) => {
    const onAbort = () => reject(new DOMException("The operation was aborted.", "AbortError"));
    if (signal.aborted) {
      onAbort();
      return;
    }
    signal.addEventListener("abort", onAbort, { once: true });
    request
      .then(resolve, reject)
      .finally(() => signal.removeEventListener("abort", onAbort));
  });
}) as typeof fetch;

afterEach(() => {
  cleanup();
  if (typeof document !== "undefined") {
    document.documentElement.dir = "ltr";
    document.documentElement.lang = "en";
  }
});
