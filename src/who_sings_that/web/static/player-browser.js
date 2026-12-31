// A dialog owns its requests. A dismissed dialog cannot replace the live queue.
export function setupBrowser(api, select) {
  const dialog = document.querySelector("#browse");
  const title = document.querySelector("#browse-title");
  const results = document.querySelector("#results");
  const message = document.querySelector("#browse-message");
  const input = document.querySelector("#query");
  const back = document.querySelector("#back");
  let generation = 0, debounce, search;
  function cancel() {
    generation++;
    clearTimeout(debounce);
    search?.abort();
  }
  function choice(label, action, subtitle) {
    const button = document.createElement("button");
    button.textContent = label;
    if (subtitle) {
      const by = document.createElement("small");
      by.textContent = subtitle;
      button.append(by);
    }
    button.onclick = action;
    return button;
  }
  function show(text) {
    results.replaceChildren();
    message.textContent = text;
  }
  async function choose(kind, value, label = value, first = null) {
    cancel();
    const token = generation;
    message.textContent = "Preparing queue…";
    try {
      const ok = await select({ kind, value, label }, first, () => token === generation && dialog.open);
      if (token !== generation) return;
      if (ok) dialog.close();
      else message.textContent = "No playable songs. Check availability or Skip disliked songs.";
    } catch {
      if (token === generation) message.textContent = "Source unavailable. Try again.";
    }
  }
  function artists(names) {
    for (const name of names) results.append(choice(name, () => choose("artist", name)));
  }
  function alphabet(groups) {
    title.textContent = "Artist";
    back.hidden = true;
    show("Choose an initial");
    const grid = document.createElement("div");
    grid.className = "alphabet";
    for (const [letter, names] of Object.entries(groups)) {
      const button = choice(letter, () => {
        title.textContent = "Artist · " + letter;
        back.hidden = false;
        back.onclick = () => {
          cancel();
          alphabet(groups);
          [...results.querySelectorAll("button")].find(b => b.textContent === letter)?.focus();
        };
        show("");
        artists(names);
        results.querySelector("button")?.focus();
      });
      button.disabled = !names.length;
      grid.append(button);
    }
    results.append(grid);
  }
  input.oninput = () => {
    cancel();
    const token = generation;
    const q = input.value.trim();
    show(q ? "Searching…" : "Enter an artist or song title");
    if (!q) return;
    debounce = setTimeout(async () => {
      search = new AbortController();
      try {
        const data = await api("/search?" + new URLSearchParams({ q }), { signal: search.signal });
        if (token !== generation) return;
        show("");
        for (const [heading, items] of [["Artists", data.artists], ["Songs", data.songs]]) {
          const h = document.createElement("h3");
          h.textContent = heading;
          results.append(h);
          if (!items.length) results.append("No matches");
          if (heading === "Artists") artists(items);
          else for (const t of items) results.append(choice(t.title,
            () => choose("artist", t.artist, t.artist, t.track_id), t.artist));
        }
      } catch {
        if (token === generation) show("Search unavailable. Try again.");
      }
    }, 250);
  };
  dialog.onclose = cancel;
  for (const button of document.querySelectorAll("[data-source]")) button.onclick = async () => {
    cancel();
    const token = generation;
    const kind = button.dataset.source;
    title.textContent = button.textContent.trim();
    input.hidden = kind !== "search";
    back.hidden = true;
    input.value = "";
    show("Loading…");
    dialog.showModal();
    if (!input.hidden) {
      input.oninput();
      input.focus();
      return;
    }
    try {
      const data = await api("/library");
      if (token !== generation) return;
      show("");
      if (kind === "artist") return alphabet(data.artists);
      if (kind === "collection") {
        for (const name of data.collections) results.append(choice(name, () => choose(kind, name)));
      } else {
        for (const p of data.playlists) results.append(choice(p.name, () => choose(kind, p.id, p.name)));
      }
      if (!results.childElementCount) show("No sources available.");
    } catch {
      if (token === generation) show("Library unavailable. Close and try again.");
    }
  };
}
