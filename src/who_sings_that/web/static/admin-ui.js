import { adminRequest, AdminApiError } from "./admin-api.js?v=10";

export const byId = (id) => document.getElementById(id);
export const count = (value) => Number.isInteger(value) && value >= 0;
export const validPlaylist = (playlist) => typeof playlist?.playlist_id === "string"
  && playlist.playlist_id.length > 0 && typeof playlist.name === "string";

export function requireResponse(valid) {
  if (!valid) {
    throw new AdminApiError("Unexpected data in the server response.", { kind: "response" });
  }
}

export function cell(row, value, { heading = false, numeric = false } = {}) {
  const element = document.createElement(heading ? "th" : "td");
  if (heading) element.scope = "row";
  if (numeric) element.className = "number";
  element.textContent = value;
  row.append(element);
  return element;
}

export const playlistPath = (id) => `/playlists/${encodeURIComponent(id)}`;

export async function readPlaylists() {
  const result = await adminRequest("/playlists");
  requireResponse(Array.isArray(result.playlists) && result.playlists.every((entry) =>
    validPlaylist(entry?.playlist)
    && (entry.playlist.description === null || typeof entry.playlist.description === "string")
    && count(entry.direct_track_count) && count(entry.direct_child_playlist_count)
    && (entry.integrity_status === "ok" && count(entry.resolved_track_count)
      || entry.integrity_status === "playlist_integrity_error" && entry.resolved_track_count === null)
  ));
  return new Map(result.playlists.map((entry) => [entry.playlist.playlist_id, entry]));
}

export function bindRowSelection(body, select) {
  body.addEventListener("click", (event) => {
    const row = event.target.closest("tr");
    if (row?.parentElement === body) select(row);
  });
  body.addEventListener("keydown", (event) => {
    const row = event.target;
    let next;
    switch (event.key) {
      case "ArrowUp": next = row.previousElementSibling; break;
      case "ArrowDown": next = row.nextElementSibling; break;
      case "Home": next = body.firstElementChild; break;
      case "End": next = body.lastElementChild; break;
      case "Enter":
      case " ": next = row; break;
      default: return;
    }
    event.preventDefault();
    if (next) select(next);
  });
}
