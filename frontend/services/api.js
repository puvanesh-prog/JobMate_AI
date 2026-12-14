/**
 * Shared frontend API helper for JobMate AI.
 */

export const TokenStore = {
  get() {
    return localStorage.getItem("jobmate_token") || "";
  },
  set(token) {
    localStorage.setItem("jobmate_token", token);
  },
  clear() {
    localStorage.removeItem("jobmate_token");
    localStorage.removeItem("jobmate_user");
  },
  setUser(user) {
    localStorage.setItem("jobmate_user", JSON.stringify(user));
  },
  getUser() {
    try {
      return JSON.parse(localStorage.getItem("jobmate_user") || "null");
    } catch {
      return null;
    }
  },
};

export async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = TokenStore.get();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let body = options.body;
  if (body && !(body instanceof FormData) && typeof body !== "string") {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }

  const resp = await fetch(path, {
    method: options.method || "GET",
    headers,
    body,
  });

  const text = await resp.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }

  if (!resp.ok) {
    const msg =
      (data && (data.detail || data.message)) ||
      `Request failed (${resp.status})`;
    const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    err.status = resp.status;
    throw err;
  }
  return data;
}

export function aiModeBadgeHtml(aiMode) {
  if (aiMode === "live_llm") {
    return '<span class="pill pill-live">Live AI Output</span>';
  }
  return '<span class="pill pill-sample">Sample / Fallback Output</span>';
}

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
