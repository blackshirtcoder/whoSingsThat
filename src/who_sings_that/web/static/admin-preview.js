import { showMessage } from "./admin-messages.js?v=22";
import { trackId } from "./admin-ui.js?v=22";

export const previewReady = "wst-preview-ready";
export const previewLoad = "wst-preview-load";

export function validPreviewTrackId(id) {
  return typeof id === "string" && /^[1-9][0-9]{0,18}$/.test(id)
    && BigInt(id) <= 9223372036854775807n;
}

export function validPreviewRequest(data) {
  return data?.type === previewLoad && Number.isSafeInteger(data.requestId) && data.requestId > 0
    && validPreviewTrackId(data.trackId) && typeof data.title === "string" && typeof data.artist === "string";
}

export function createPreviewSession(host) {
  const origin = host.location.origin;
  // getRandomValues works on a trusted-LAN HTTP connection, too. Each document
  // gets a distinct name, even when an administrative tab has been duplicated.
  const name = "wst-preview-" + Array.from(host.crypto.getRandomValues(new Uint32Array(4)),
    (part) => part.toString(16).padStart(8, "0")).join("");
  let player = null;
  let ready = false;
  let latest = null;
  let requestId = 0;

  function sendLatest() {
    if (ready && latest && player && !player.closed) player.postMessage(latest, origin);
  }

  host.addEventListener("message", (event) => {
    if (!player || player.closed || event.origin !== origin || event.source !== player
        || event.data?.type !== previewReady) return;
    ready = true;
    sendLatest();
  });
  host.addEventListener("pagehide", () => {
    player?.close();
    player = latest = null;
    ready = false;
  });

  return {
    request(track) {
      latest = {
        type: previewLoad, requestId: ++requestId, trackId: String(track.track_id),
        title: track.title || track.relative_path, artist: track.artist || "Unknown artist",
      };
      if (!player || player.closed) {
        ready = false;
        player = host.open("/admin/preview", name, "popup,width=440,height=220");
      }
      if (!player || player.closed) {
        latest = null;
        return false;
      }
      sendLatest();
      return true;
    },
  };
}

let session;

export function bindPreviewAction(button, notice) {
  let selected = null;
  button.addEventListener("click", () => {
    if (!selected) return;
    session ??= createPreviewSession(window);
    if (session.request(selected)) showMessage(notice);
    else showMessage(notice, "The song preview window could not open. Allow popups for this site and try Preview Song again.", "error");
  });
  return {
    update(track) {
      selected = trackId(track?.track_id) && validPreviewTrackId(String(track.track_id)) ? track : null;
      button.disabled = !selected;
    },
    clearNotice() { showMessage(notice); },
  };
}
