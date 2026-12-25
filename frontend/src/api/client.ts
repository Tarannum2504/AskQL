import type { QueryResponse, SampleInfo, SessionResponse } from "./types";

const DEFAULT_API_BASE_URL = "http://localhost:8000";
export const REQUEST_TIMEOUT_MS = 60_000;

export function getApiBaseUrl(): string {
  const raw = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? DEFAULT_API_BASE_URL;
  return raw.replace(/\/+$/, "");
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function extractErrorMessage(payload: unknown, status: number): string {
  if (payload && typeof payload === "object") {
    const obj = payload as Record<string, unknown>;
    if (typeof obj.message === "string" && obj.message.trim()) {
      return obj.message.trim();
    }
    if (typeof obj.detail === "string" && obj.detail.trim()) {
      return obj.detail.trim();
    }
    if (Array.isArray(obj.detail) && obj.detail.length > 0) {
      const first = obj.detail[0] as Record<string, unknown> | undefined;
      if (first && typeof first.msg === "string" && first.msg.trim()) {
        return first.msg.trim();
      }
    }
  }
  return `Request failed (HTTP ${status}).`;
}

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  externalSignal?: AbortSignal
): Promise<T> {
  const controller = new AbortController();
  let timedOut = false;

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      clearTimeout(timer);
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      signal: controller.signal,
    });

    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      throw new ApiError(extractErrorMessage(data, response.status), response.status);
    }

    return data as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (timedOut) {
      throw new ApiError("Request timed out after 60 seconds.", 408);
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError("Unable to reach the AskQL server.", 0);
  } finally {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

export function fetchSamples(signal?: AbortSignal): Promise<SampleInfo[]> {
  return requestJson<SampleInfo[]>("/api/samples", { method: "GET" }, signal);
}

export function checkHealth(signal?: AbortSignal): Promise<{ status: string }> {
  return requestJson<{ status: string }>("/api/health", { method: "GET" }, signal);
}

export function createSampleSession(
  sampleId: string,
  signal?: AbortSignal
): Promise<SessionResponse> {
  return requestJson<SessionResponse>(
    "/api/sessions/sample",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sample_id: sampleId }),
    },
    signal
  );
}

export function createUploadSession(
  files: File[],
  signal?: AbortSignal
): Promise<SessionResponse> {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  return requestJson<SessionResponse>(
    "/api/sessions",
    {
      method: "POST",
      body: formData,
    },
    signal
  );
}

export function deleteSession(
  sessionId: string,
  signal?: AbortSignal
): Promise<{ status: string; session_id: string }> {
  return requestJson<{ status: string; session_id: string }>(
    `/api/sessions/${encodeURIComponent(sessionId)}`,
    { method: "DELETE" },
    signal
  );
}

export function runQuery(
  sessionId: string,
  question: string,
  history: string[],
  signal?: AbortSignal
): Promise<QueryResponse> {
  return requestJson<QueryResponse>(
    "/api/query",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId,
        question,
        history: history.slice(-5),
      }),
    },
    signal
  );
}
