export const naturalTextOrder = new Intl.Collator("en-US", { sensitivity: "base", numeric: true });

export function compareExact(left, right) {
  return left < right ? -1 : left > right ? 1 : 0;
}

export function compareOptionalText(left, right, direction = 1) {
  const leftMissing = left == null || left === "";
  const rightMissing = right == null || right === "";
  return Number(leftMissing) - Number(rightMissing)
    || (leftMissing ? 0 : direction * naturalTextOrder.compare(left, right));
}

export function compareNames(left, right, leftId, rightId) {
  return compareOptionalText(left, right) || compareExact(leftId, rightId);
}

export function comparePlaylistNames(a, b) {
  return compareNames(a.name, b.name, a.playlist_id, b.playlist_id);
}
