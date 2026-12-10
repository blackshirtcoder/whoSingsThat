const HISTORY_LIMIT = 50;

function sameMembers(first, second) {
  if (first.size !== second.size) return false;
  for (const id of first) {
    if (!second.has(id)) return false;
  }
  return true;
}

function changeSet(current, additions, removals) {
  const updated = new Set(current);
  for (const id of removals) updated.delete(id);
  for (const id of additions) updated.add(id);
  return updated;
}

export class PlaylistDraft {
  #originalMembership;
  #membership;
  #undo = [];
  #redo = [];

  constructor(saved) {
    this.id = saved?.playlist.playlist_id ?? null;
    this.expectedFingerprint = saved?.fingerprint ?? null;
    this.original = Object.freeze({
      name: saved?.playlist.name ?? "",
      description: saved?.playlist.description ?? null,
    });
    this.name = this.original.name;
    this.description = this.original.description;
    this.#membership = this.#originalMembership = {
      tracks: new Set(saved?.direct_track_ids),
      children: new Set(saved?.direct_child_playlist_ids),
    };
  }

  get dirty() {
    return this.name !== this.original.name || this.description !== this.original.description
      || !sameMembers(this.#membership.tracks, this.#originalMembership.tracks)
      || !sameMembers(this.#membership.children, this.#originalMembership.children);
  }

  get trackCount() { return this.#membership.tracks.size; }
  get childCount() { return this.#membership.children.size; }
  get undoCount() { return this.#undo.length; }
  get redoCount() { return this.#redo.length; }

  hasTrack(id) {
    return this.#membership.tracks.has(id);
  }

  // Each call applies one logical operation, including mixed membership edits.
  // Snapshots hold only IDs and are never mutated after being recorded.
  changeMembership({ addTracks = [], removeTracks = [], addChildren = [], removeChildren = [] }) {
    const tracks = changeSet(this.#membership.tracks, addTracks, removeTracks);
    const children = changeSet(this.#membership.children, addChildren, removeChildren);
    if (sameMembers(tracks, this.#membership.tracks)
        && sameMembers(children, this.#membership.children)) return false;
    this.#undo.push(this.#membership);
    if (this.#undo.length > HISTORY_LIMIT) this.#undo.shift();
    this.#membership = { tracks, children };
    this.#redo.length = 0;
    return true;
  }

  undoMembership() {
    if (!this.undoCount) return false;
    this.#redo.push(this.#membership);
    this.#membership = this.#undo.pop();
    return true;
  }

  redoMembership() {
    if (!this.redoCount) return false;
    this.#undo.push(this.#membership);
    this.#membership = this.#redo.pop();
    return true;
  }

  members() {
    return {
      direct_track_ids: [...this.#membership.tracks],
      direct_child_playlist_ids: [...this.#membership.children],
    };
  }

  composition(name = this.name) {
    return { name, description: this.description, ...this.members() };
  }
}

// Each read has its own ticket. A later working composition or a closed
// editor invalidates earlier reads, even if the visible membership reverts.
export class DraftResolution {
  #ticket = 0;
  status = "pending";
  result = null;
  error = null;

  invalidate() {
    this.#ticket += 1;
  }

  async read(request, update) {
    const ticket = ++this.#ticket;
    this.status = "pending";
    this.result = this.error = null;
    update();
    try {
      const result = await request();
      if (ticket !== this.#ticket) return;
      this.result = result;
      this.status = "ready";
    } catch (error) {
      if (ticket !== this.#ticket) return;
      this.error = error;
      this.status = "unavailable";
    }
    update();
  }
}
