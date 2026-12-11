import { CSRF, REFRESH } from "../graphql/operations";

const API = import.meta.env.VITE_API_URL || "http://localhost:9001";
export const WS_URL = (import.meta.env.VITE_WS_URL || "ws://localhost:9001") + "/ws/graphql";

let accessToken = null;
let csrfToken = null;
let refreshing = null;

export const setAccessToken = (t) => { accessToken = t; };
export const getAccessToken = () => accessToken;

// AuthProvider registers this; called when the session is dead (password changed elsewhere, refresh failed, ...)
let onAuthLost = () => {};
export const setAuthLostHandler = (fn) => { onAuthLost = fn; };

export class ApiError extends Error {
  constructor(message, code, fields) {
    super(message);
    this.code = code;
    this.fields = fields || {};
  }
}

async function send(body, headers = {}) {
  const res = await fetch(`${API}/graphql`, {
    method: "POST",
    credentials: "include", // refresh token + csrf cookies
    headers: {
      ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
      ...(csrfToken && { "X-CSRF-Token": csrfToken }),
      ...headers,
    },
    body,
  });
  const json = await res.json().catch(() => ({}));
  if (json.errors?.length) {
    const e = json.errors[0];
    throw new ApiError(e.message, e.extensions?.code, e.extensions?.fields);
  }
  return json.data;
}

const asJson = (query, variables) => [JSON.stringify({ query, variables }), { "Content-Type": "application/json" }];

// session is gone for good: drop the token once and tell the UI to log out
function expire(error) {
  accessToken = null;
  onAuthLost("Your session has ended (password changed or expired). Please log in again.");
  throw error;
}

// one request; on UNAUTHENTICATED try a silent refresh once, then retry; if that fails -> auto logout
async function withRetry(doSend, retry = true) {
  try {
    return await doSend();
  } catch (e) {
    if (e.code !== "UNAUTHENTICATED" || !accessToken) throw e;
    if (!retry) return expire(e);
    try { await refreshSession(); } catch (re) { return expire(re); }
    return withRetry(doSend, false);
  }
}

export const gql = (query, variables = {}) => withRetry(() => send(...asJson(query, variables)));

export async function ensureCsrf() {
  const data = await send(...asJson(CSRF));
  csrfToken = data.csrfToken.csrfToken;
  return csrfToken;
}

// restores / renews the session from the HttpOnly refresh cookie
export function refreshSession() {
  if (!refreshing) {
    refreshing = (async () => {
      await ensureCsrf();
      const data = await send(...asJson(REFRESH, { i: { platform: "web" } }));
      accessToken = data.refreshToken.access;
      return accessToken;
    })().finally(() => { refreshing = null; });
  }
  return refreshing;
}

// GraphQL multipart request spec: operations + map + files
export function gqlUpload(query, variables, files = []) {
  return withRetry(() => {
    if (!files.length) return send(...asJson(query, variables));
    const form = new FormData();
    form.append("operations", JSON.stringify({ query, variables: { ...variables, uploadedImages: files.map(() => null) } }));
    form.append("map", JSON.stringify(Object.fromEntries(files.map((_, i) => [String(i), [`variables.uploadedImages.${i}`]]))));
    files.forEach((f, i) => form.append(String(i), f));
    return send(form); // browser sets the multipart boundary itself
  });
}
