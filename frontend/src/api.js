const BASE = "/api";
let tokens = JSON.parse(localStorage.getItem("tokens") || "null");

export const setTokens = (t) => { tokens = t; t ? localStorage.setItem("tokens", JSON.stringify(t)) : localStorage.removeItem("tokens"); };
export const isLoggedIn = () => !!tokens;

// Turn any DRF error body into readable sentences.
const messages = (d) =>
  typeof d === "string" ? [d]
  : Array.isArray(d) ? d.flatMap(messages)
  : d && typeof d === "object" ? Object.entries(d).flatMap(([k, v]) => messages(v).map((m) => (["detail", "non_field_errors"].includes(k) ? m : `${k.replace(/_/g, " ")}: ${m}`)))
  : [];

function raw(path, opts = {}) {
  return fetch(BASE + path, {
    ...opts,
    headers: { "Content-Type": "application/json", ...(tokens ? { Authorization: `Bearer ${tokens.access}` } : {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
}

async function withRefresh(path, opts) {
  let res = await raw(path, opts);
  if (res.status === 401 && tokens?.refresh) {            // access token expired: refresh once
    const r = await fetch(BASE + "/auth/refresh/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh: tokens.refresh }) });
    if (r.ok) { setTokens({ ...tokens, access: (await r.json()).access }); res = await raw(path, opts); }
    else { setTokens(null); location.reload(); }
  }
  return res;
}

export async function api(path, opts) {
  const res = await withRefresh(path, opts);
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new Error(messages(data).join(" ") || `Request failed (${res.status})`);
  return data;
}

export async function download(path, filename) {
  const res = await withRefresh(path);
  if (!res.ok) throw new Error("Could not download the file.");
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  a.click();
  URL.revokeObjectURL(url);
}

export async function login(username, password) {
  const res = await fetch(BASE + "/auth/login/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password }) });
  if (!res.ok) throw new Error("Wrong username or password, or the account is inactive.");
  setTokens(await res.json());
}
