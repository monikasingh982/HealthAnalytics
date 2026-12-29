import { apiFetch } from "../http";
export async function request(path, body, method, file = false, signal) {
  const form = body instanceof FormData;
  const res = await apiFetch("/api/" + path, {
    method: method || (body === undefined ? "GET" : "POST"),
    signal,
    body: form ? body : JSON.stringify(body),
    headers: body && !form ? { "Content-Type": "application/json" } : {},
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.message || "Request failed (" + res.status + "). Check your connection and input.");
  }
  return file ? res.blob() : res.json();
}
export function download(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
export function jsonFile(data, name) {
  download(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }), name + ".json");
}
export const label = (k) =>
  String(k)
    .replaceAll("_", " ")
    .replace(/^./, (s) => s.toUpperCase());
export function format(v) {
  if (v == null || v === "") return "—";
  if (typeof v === "number") return v.toLocaleString("en-US", { maximumSignificantDigits: 6 });
  if (Array.isArray(v)) return v.map(format).join(" · ");
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}
export const reload = () => window.location.reload();
export function goto(id) {
  window.location.hash = "/" + id;
}
