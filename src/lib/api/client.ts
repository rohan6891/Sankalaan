/**
 * client.ts — Typed HTTP client for the backend REST API.
 * Domain errors arrive as {"detail", "error"}; they surface as ApiError.
 */

import { appConfig } from "@/config/app.config";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function apiUrl(path: string): string {
  return `${appConfig.api.restBaseUrl}${path}`;
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const body = await response.json();
    const detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    return new ApiError(detail || response.statusText, response.status, body.error ?? null);
  } catch {
    return new ApiError(response.statusText || "Request failed", response.status);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), init);
  } catch {
    throw new ApiError("Cannot reach the Sankalan backend. Is it running?", 0, "unreachable");
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const http = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, json("POST", body ?? {})),
  patch: <T>(path: string, body: unknown) => request<T>(path, json("PATCH", body)),
  delete: (path: string) => request<void>(path, { method: "DELETE" }),
  postForm: <T>(path: string, form: FormData) => request<T>(path, { method: "POST", body: form }),
};
