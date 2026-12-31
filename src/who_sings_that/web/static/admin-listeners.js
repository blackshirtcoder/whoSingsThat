import { adminRequest } from "./admin-api.js?v=57";

const dialog = document.querySelector("#listeners");
const list = dialog.querySelector("ul");
const status = dialog.querySelector("[role=status]");
const form = dialog.querySelector("#add-listener");

function button(text, action) {
  const element = document.createElement("button");
  element.type = "button";
  element.textContent = text;
  element.onclick = action;
  return element;
}

function entry(listener) {
  const item = document.createElement("li");
  const label = document.createElement("strong");
  const role = listener.administrator ? "Administrator" : "Listener";
  const state = !listener.enabled ? "Disabled" : listener.enrolled ? "Enabled" : "Awaiting sign-in";
  label.textContent = [listener.email, role, state].join(" · ");
  const controls = document.createElement("div");
  controls.className = "actions";
  const name = document.createElement("input");
  name.value = listener.name;
  name.maxLength = 80;
  name.setAttribute("aria-label", "Display name for " + listener.email);
  const path = "/listeners/" + listener.id;
  const toggle = listener.enabled ? "Disable" : "Enable";
  controls.append(name, button("Save name", () => {
    if (!name.value.trim()) {
      status.textContent = "Enter a display name.";
      return;
    }
    update(path, "PATCH", { name: name.value }, "Display name saved.");
  }), button(toggle, () => {
    const warning = listener.enabled ? " This signs them out on every device." : "";
    if (confirm(toggle + " " + listener.email + "?" + warning)) {
      update(path, "PATCH", { enabled: !listener.enabled }, "Access updated.");
    }
  }), button("Revoke sessions", () => {
    if (confirm("Sign out " + listener.email + " on every device?")) {
      update(path + "/revoke", "POST", undefined, "Sessions revoked.");
    }
  }));
  item.append(label, controls);
  return item;
}

async function update(path, method, json, message = "") {
  dialog.querySelector("fieldset").disabled = true;
  status.textContent = "Working…";
  try {
    if (path) await adminRequest(path, { method, json });
    if (path === "/listeners") form.reset();
    const result = await adminRequest("/listeners");
    list.replaceChildren(...result.listeners.map(entry));
    status.textContent = message;
  } catch (error) {
    if (error.status === 401) location.assign("/");
    status.textContent = error.message;
  } finally {
    dialog.querySelector("fieldset").disabled = false;
  }
}

document.querySelector("#open-listeners").onclick = () => {
  list.replaceChildren();
  dialog.showModal();
  update();
};
form.onsubmit = (event) => {
  event.preventDefault();
  const email = form.elements.email.value.trim();
  if (confirm("Allow " + email + " to use the music player?")) {
    update("/listeners", "POST", { email, name: form.elements.display.value }, "Listener added.");
  }
};
