import { naturalSongOrder } from "./admin-song-query.js?v=45";

export function sortPlaylists(entries, field = "name", direction = 1) {
  return [...entries].sort((a, b) => {
    const names = naturalSongOrder.compare(a.playlist.name, b.playlist.name);
    if (field === "name" && names) return direction * names;
    if (field !== "name") {
      const description = field === "description";
      const left = description ? a.playlist.description || null : a[field];
      const right = description ? b.playlist.description || null : b[field];
      if (left == null && right != null) return 1;
      if (right == null && left != null) return -1;
      if (left != null && right != null) {
        const primary = description ? naturalSongOrder.compare(left, right) : left - right;
        if (primary) return direction * primary;
      }
      if (names) return names;
    }
    const leftId = a.playlist.playlist_id;
    const rightId = b.playlist.playlist_id;
    return leftId < rightId ? -1 : leftId > rightId ? 1 : 0;
  });
}
