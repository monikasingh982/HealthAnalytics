/** Only the GitHub Pages build resolves the API inside the visitor's browser. */
export const isPages = import.meta.env.VITE_PAGES === "true";
export const researchUrl = isPages && import.meta.env.VITE_RESEARCH_URL?.startsWith("https://")
  ? import.meta.env.VITE_RESEARCH_URL : null;
export function apiFetch(path, init) {
  if (isPages) return import("./pagesClient.js").then(({dispatch}) => dispatch(path,init));
  const headers = new Headers(init?.headers);
  if (init?.method && !["GET","HEAD"].includes(init.method.toUpperCase())) {
    headers.set("X-HealthAnalytics", "dashboard");
  }
  return fetch(path,{...init,headers}).then(response => {
    if (response.status === 401 && document.querySelector('meta[name="ha-private"]') &&
        !path.startsWith("/api/account/") && path !== "/api/workspace") {
      location.reload();
    }
    return response;
  });
}
