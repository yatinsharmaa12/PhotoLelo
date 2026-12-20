export async function api(path, body, binary = false) {
  const raw = body instanceof Blob;
  const headers = { Authorization: "Bearer " + (localStorage.session || "") };
  if (!raw && body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch("/api/" + path, {
    headers,
    cache: "no-store",
    method: body === undefined ? "GET" : "POST",
    body: raw ? body : JSON.stringify(body),
  });
  if (!response.ok) {
    if (response.status === 401) localStorage.removeItem("session");
    const { detail } = await response.json().catch(() => ({}));
    throw Error(
      typeof detail === "string"
        ? detail
        : detail?.[0]?.msg || "Request failed (" + response.status + ")",
    );
  }
  return binary ? response.blob() : response.json();
}
export async function upload(base, file) {
  if (file.size > 25 * 1024 * 1024) throw Error(file.name + " exceeds 25 MB");
  const checksum = Array.from(
    new Uint8Array(
      await crypto.subtle.digest("SHA-256", await file.arrayBuffer()),
    ),
    (b) => b.toString(16).padStart(2, "0"),
  ).join("");
  const result = await api(base + "/prepare", { size: file.size, checksum });
  if (!result.duplicate) await api(result.upload, file);
  return !!result.duplicate;
}
export async function download(path, name, ids) {
  const blob = await api(path, ids, true);
  const anchor = document.createElement("a");
  anchor.href = URL.createObjectURL(blob);
  anchor.download =
    name + (ids ? ".zip" : blob.type === "image/png" ? ".png" : ".jpg");
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(anchor.href), 30000);
}
export function parseInvite(value) {
  const text = value.trim();
  const params = text.includes("?")
    ? new URL(text, "https://photolelo.invalid").searchParams
    : null;
  const join = params?.has("join") || false;
  const code = (
    params ? params.get(join ? "join" : "find") || "" : text
  ).trim().toUpperCase();
  if (!/^[A-F0-9]{8}$/.test(code))
    throw Error("Enter an eight-character event code.");
  return { code, join };
}
