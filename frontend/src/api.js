// Single place for talking to the API.
// - Base URL comes from REACT_APP_API_URL (set it to http://localhost:7071/api for local dev).
// - Adds the signed login token to every request.
// - GET requests retry automatically while the serverless database wakes up,
//   and emit a "waking" event so the UI can say so instead of showing an error.
// - A 401 on a logged-in request emits "unauthorized" so the app can log out.

const API_BASE = (
  process.env.REACT_APP_API_URL ||
  "https://climbing-backend-functions.azurewebsites.net/api"
).replace(/\/$/, "");

const SESSION_KEY = "userData";

export function getSession() {
  try {
    const session = JSON.parse(localStorage.getItem(SESSION_KEY));
    // Sessions saved before tokens existed have no token: treat as logged out.
    return session && session.token ? session : null;
  } catch {
    return null;
  }
}

export function saveSession(user, token) {
  localStorage.setItem(SESSION_KEY, JSON.stringify({ ...user, token }));
}

export function clearSession() {
  localStorage.removeItem(SESSION_KEY);
}

const listeners = new Set();
export function onApiEvent(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
function emit(event) {
  listeners.forEach((listener) => listener(event));
}

const GET_RETRY_DELAYS_MS = [3000, 6000, 10000, 15000, 20000];
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let wakingRequests = 0;

export async function api(path, { method = "GET", body, params } = {}) {
  const url = new URL(`${API_BASE}/${path.replace(/^\//, "")}`);
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
  });

  const session = getSession();
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (session) headers["Authorization"] = `Bearer ${session.token}`;

  // Only GETs are retried here. POSTs aren't, because the API already waits
  // for the database to wake before running anything.
  const retryDelays = method === "GET" ? GET_RETRY_DELAYS_MS : [];
  let markedWaking = false;
  const markWaking = () => {
    if (!markedWaking) {
      markedWaking = true;
      wakingRequests += 1;
      emit({ type: "waking", active: true });
    }
  };

  try {
    for (let attempt = 0; ; attempt += 1) {
      let response;
      try {
        response = await fetch(url, {
          method,
          headers,
          body: body !== undefined ? JSON.stringify(body) : undefined,
        });
      } catch {
        if (attempt < retryDelays.length) {
          markWaking();
          await sleep(retryDelays[attempt]);
          continue;
        }
        throw new Error("Can't reach the server. Check your connection and try again.");
      }

      if (response.status >= 500 && attempt < retryDelays.length) {
        markWaking();
        await sleep(retryDelays[attempt]);
        continue;
      }

      let data = null;
      try {
        data = await response.json();
      } catch {
        data = null;
      }

      if (response.status === 401 && session) emit({ type: "unauthorized" });
      if (!response.ok) {
        throw new Error((data && data.error) || `Request failed (${response.status})`);
      }
      return data;
    }
  } finally {
    if (markedWaking) {
      wakingRequests -= 1;
      if (wakingRequests === 0) emit({ type: "waking", active: false });
    }
  }
}

// Cheap public request fired on page load, so the database starts resuming
// while you're still typing your password or choosing a wall.
export function warmUp() {
  return api("misc_additions", { params: { entity: "mode" } }).catch(() => {});
}
