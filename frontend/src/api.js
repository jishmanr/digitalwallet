// Same-origin by default (Vercel rewrites /api to FastAPI). Override with VITE_API_URL for a separate backend.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const TOKEN_KEY = "wallet_token";
const USER_KEY = "wallet_user";

export const session = {
  get token() {
    return localStorage.getItem(TOKEN_KEY);
  },
  get user() {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY));
    } catch {
      return null;
    }
  },
  save(token, user) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

export async function api(path, { method = "GET", body, headers = {}, params } = {}) {
  let url = `${BASE}/api${path}`;
  if (params) {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
    if ([...qs].length) url += `?${qs}`;
  }
  const h = { ...headers };
  if (body !== undefined) h["Content-Type"] = "application/json";
  if (session.token) h.Authorization = `Bearer ${session.token}`;
  let res;
  try {
    res = await fetch(url, {
      method,
      headers: h,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection.");
  }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "/auth/login") {
    session.clear();
    window.dispatchEvent(new Event("session-expired"));
  }
  if (!res.ok)
    throw new ApiError(res.status, typeof data.detail === "string" ? data.detail : "Request failed");
  return data;
}

export const formatMoney = (v, cur = "LRD") =>
  `${Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${cur}`;
export const formatDate = (v) =>
  v ? new Date(v).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";
