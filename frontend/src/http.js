/** Only the GitHub Pages build resolves the API inside the visitor's browser. */
export const isPages = import.meta.env.VITE_PAGES === "true";
export function apiFetch(path, init) {
  if (isPages) return import("./pagesClient.js").then(({dispatch}) => dispatch(path,init));
  return fetch(path,init);
}
