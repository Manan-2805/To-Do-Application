export interface ErrorDetail {
  code: string;
  message: string;
  details?: unknown;
}

export interface APIResponse<T> {
  success: boolean;
  data: T | null;
  error: ErrorDetail | null;
  correlation_id: string;
}

export const BASE_URL = (import.meta.env.VITE_API_URL || "/api/v1").replace(/\/$/, "");

class APIClient {
  private refreshInFlight: Promise<"ok" | "expired" | "retry"> | undefined;
  private sessionGeneration = 0;

  public sessionChanged() {
    this.sessionGeneration += 1;
  }

  private async send(path: string, options: RequestInit): Promise<Response> {
    const headers = new Headers(options.headers);
    if (options.body && !(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    const requestOptions: RequestInit = { credentials: "include", ...options, headers };
    const generation = this.sessionGeneration;
    const send = () => fetch(`${BASE_URL}${path}`, requestOptions);
    const initial =
      path === "/auth/logout" && navigator.locks
        ? await navigator.locks.request("todosphere-session", send)
        : await send();
    if (initial.status !== 401 || path === "/auth/login" || path === "/auth/logout") {
      return initial;
    }
    const refresh = await this.refreshToken();
    if (generation !== this.sessionGeneration) {
      throw new Error("Session changed. Please retry.");
    }
    if (refresh === "retry") {
      const retry = await send();
      if (retry.status === 401) {
        throw new Error("Session refresh is temporarily unavailable. Please retry.");
      }
      return retry;
    }
    const response = refresh === "ok" ? await send() : initial;
    if (response.status === 401 && generation === this.sessionGeneration) {
      this.sessionChanged();
      window.dispatchEvent(new Event("todosphere:session-expired"));
    }
    return response;
  }

  public async download(path: string): Promise<Blob> {
    const response = await this.send(path, { method: "GET" });
    if (!response.ok) {
      const error = (await response.json().catch(() => null)) as APIResponse<never> | null;
      throw new Error(error?.error?.message ?? `Download failed (${response.status})`);
    }
    return response.blob();
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const response = await this.send(path, options);

    if (response.status === 204) {
      return {} as T;
    }

    let result: APIResponse<T>;
    try {
      result = await response.json();
    } catch (err) {
      throw new Error(`Failed to parse response: ${response.statusText}`, { cause: err });
    }

    if (!result.success) {
      const errorMsg = result.error?.message || "An unexpected error occurred.";
      interface APIError extends Error {
        code?: string;
        details?: unknown;
      }
      const error = new Error(errorMsg) as APIError;
      error.code = result.error?.code;
      error.details = result.error?.details;
      throw error;
    }

    return result.data as T;
  }

  private refreshToken(): Promise<"ok" | "expired" | "retry"> {
    if (!this.refreshInFlight) {
      const rotate = () =>
        fetch(`${BASE_URL}/auth/refresh`, {
          method: "POST",
          credentials: "include",
        });
      const response = navigator.locks
        ? navigator.locks.request("todosphere-session", rotate)
        : rotate();
      this.refreshInFlight = response
        .then((response) =>
          response.ok
            ? ("ok" as const)
            : response.status === 401
              ? ("expired" as const)
              : ("retry" as const)
        )
        .finally(() => {
          this.refreshInFlight = undefined;
        });
    }
    return this.refreshInFlight;
  }

  public get<T>(path: string, headers?: HeadersInit): Promise<T> {
    return this.request<T>(path, { method: "GET", headers });
  }

  public post<T>(path: string, body?: unknown, headers?: HeadersInit): Promise<T> {
    const isFormData = body instanceof FormData;
    return this.request<T>(path, {
      method: "POST",
      body: isFormData ? body : JSON.stringify(body),
      headers,
    });
  }

  public put<T>(path: string, body?: unknown, headers?: HeadersInit): Promise<T> {
    const isFormData = body instanceof FormData;
    return this.request<T>(path, {
      method: "PUT",
      body: isFormData ? body : JSON.stringify(body),
      headers,
    });
  }

  public delete<T>(path: string, headers?: HeadersInit): Promise<T> {
    return this.request<T>(path, { method: "DELETE", headers });
  }
}

export const client = new APIClient();
export default client;
