import { adminRequest } from "./admin-api.js?v=49";
import { showMessage } from "./admin-messages.js?v=49";
import { byId, requireResponse, showAdminModal } from "./admin-ui.js?v=49";

export function installPlaybackScoring() {
  const opener = byId("open-playback-scoring");
  const dialog = byId("playback-scoring-dialog");
  const form = byId("playback-scoring-form");
  const fields = byId("playback-scoring-fields");
  const save = byId("playback-scoring-save");
  const cancel = byId("playback-scoring-cancel");
  const discard = byId("discard-playback-scoring-dialog");
  const status = byId("playback-scoring-status");
  const feedback = byId("playback-scoring-feedback");
  const inputs = Array.from(fields.querySelectorAll("input"));
  let original;
  let loading;
  let saving = false;
  let feedbackTimer;

  const dirty = () => original && inputs.some((input) => input.value !== original.values[input.name]);

  function updateControls() {
    save.disabled = saving || !dirty();
    fields.disabled = !original || saving;
    cancel.disabled = saving;
  }

  function markField(input, error = "") {
    if (error) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
    byId(`${input.id}-error`).textContent = error;
  }

  opener.addEventListener("click", async () => {
    clearTimeout(feedbackTimer);
    showMessage(feedback);
    original = undefined;
    updateControls();
    for (const input of inputs) {
      input.value = "";
      markField(input);
    }
    const request = loading = new AbortController();
    showMessage(status, "Loading playback and scoring settings…");
    opener.focus({ preventScroll: true });
    showAdminModal(dialog);
    cancel.focus({ preventScroll: true });
    try {
      const state = await adminRequest("/playback-scoring", { signal: request.signal });
      if (loading !== request || !dialog.open) return;
      requireResponse(typeof state.fingerprint === "string"
        && state.field_errors && inputs.every(({ name }) => typeof state.values?.[name] === "string"));
      original = state;
      for (const input of inputs) {
        input.value = state.values[input.name];
        markField(input, state.field_errors[input.name]);
      }
      updateControls();
      if (document.activeElement === cancel) inputs[0].focus();
      if (Object.keys(state.field_errors).length) {
        showMessage(status, "Repair the highlighted settings and save.", "warning");
      } else {
        showMessage(status);
      }
    } catch (error) {
      if (loading !== request || !dialog.open) return;
      showMessage(status, `Could not load settings. Reopen Playback and Scoring to retry. ${error.message}`, "error");
    }
  });

  function requestClose() {
    if (saving) return;
    if (dirty()) {
      discard.returnValue = "";
      showAdminModal(discard);
    } else {
      dialog.close();
    }
  }

  cancel.addEventListener("click", requestClose);
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    requestClose();
  });
  dialog.addEventListener("close", () => {
    loading?.abort();
    loading = undefined;
  });
  discard.addEventListener("close", () => {
    if (discard.returnValue === "discard") dialog.close();
  });

  form.addEventListener("input", (event) => {
    markField(event.target);
    updateControls();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (saving || !dirty()) return;
    const values = Object.fromEntries(inputs.map(({ name, value }) => [name, value]));
    for (const input of inputs) markField(input);
    saving = true;
    updateControls();
    showMessage(status, "Saving playback and scoring settings…");
    let firstInvalid;
    try {
      const result = await adminRequest("/playback-scoring", {
        method: "PUT", json: { fingerprint: original.fingerprint, values },
      });
      requireResponse(result.saved === true);
      dialog.close();
      showMessage(feedback, "Playback and scoring settings saved.", "success");
      feedbackTimer = setTimeout(() => showMessage(feedback), 8000);
    } catch (error) {
      for (const input of inputs) {
        const message = error.detail?.field_errors?.[input.name];
        if (!message) continue;
        markField(input, message);
        firstInvalid ??= input;
      }
      showMessage(status, error.message, error.code === "playback_scoring_conflict" ? "warning" : "error");
    } finally {
      saving = false;
      updateControls();
      if (dialog.open) (firstInvalid ?? save).focus();
    }
  });
}
