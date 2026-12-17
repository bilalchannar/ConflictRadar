const configuredBackendUrl = (
  import.meta.env?.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const apiBaseUrl = import.meta.env?.DEV
  ? "/api"
  : `${configuredBackendUrl}/api`;

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request(path, options = {}) {
  const { timeoutMs = 15000, ...fetchOptions } = options;
  const controller = new AbortController();
  const timeout = globalThis.setTimeout(() => controller.abort(), timeoutMs);

  let response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      ...fetchOptions,
      headers: {
        Accept: "application/json",
        ...(fetchOptions.body ? { "Content-Type": "application/json" } : {}),
        ...fetchOptions.headers,
      },
      signal: controller.signal,
    });
  } catch (error) {
    if (error.name === "AbortError") {
      throw new ApiError(
        "The request timed out. Check that the backend is responding, then retry.",
      );
    }
    throw new ApiError(
      `Could not connect to ConflictRadar at ${configuredBackendUrl}. Start the backend and try again.`,
    );
  } finally {
    globalThis.clearTimeout(timeout);
  }

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.toLowerCase().includes("application/json")) {
    const message = response.ok
      ? "The backend returned a non-JSON response. Check the API URL and retry."
      : `The backend returned HTTP ${response.status} without a JSON error message. Check the backend logs.`;
    throw new ApiError(message, response.status);
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new ApiError(
      "The backend returned invalid JSON. Check the backend response and retry.",
      response.status,
    );
  }

  if (!response.ok) {
    throw new ApiError(
      payload?.error?.message || `The backend returned HTTP ${response.status}.`,
      response.status,
    );
  }

  return payload;
}

export function getHealth() {
  return request("/health");
}

export function getModelPerformance() {
  return request("/model/performance");
}

export function getRepositories() {
  return request("/repositories");
}

export function getBranches(repositoryId) {
  return request(
    `/repositories/${encodeURIComponent(repositoryId)}/branches`,
  );
}

export function getAnalyses() {
  return request("/analysis");
}

export function getAnalysis(analysisId) {
  return request(`/analysis/${encodeURIComponent(analysisId)}`);
}

export function createAnalysis(analysisRequest) {
  return request("/analysis", {
    method: "POST",
    body: JSON.stringify(analysisRequest),
    timeoutMs: 75000,
  });
}
