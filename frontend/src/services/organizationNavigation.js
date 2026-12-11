export const workspaceChangeKey = "maritime:workspace-changed";

export function resetWorkspace() {
  try { localStorage.setItem(workspaceChangeKey, crypto.randomUUID()); }
  catch { /* The server still rejects requests from an old workspace context. */ }
  window.location.replace("/app");
}

export function workspaceDetailScope(pathname, search, organization) {
  if (!organization || !/^\/app\/(transactions|exceptions|runs|imports)\/(?!new$)[^/]+$/.test(pathname)) return null;
  const query = new URLSearchParams(search);
  if (query.has("workspace")) return query.get("workspace") === organization ? null : { conflict: true };
  query.set("workspace", organization);
  return { search: "?" + query };
}
