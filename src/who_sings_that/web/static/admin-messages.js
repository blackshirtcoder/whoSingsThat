// Keep the host and its live-region role in place across updates.
export function showMessage(element, message = "", severity = "info", detail = "") {
  element.dataset.severity = severity;
  if (!message) {
    element.replaceChildren();
    return;
  }

  const prefix = document.createElement("strong");
  prefix.textContent = `${severity.toUpperCase()}:`;
  element.replaceChildren(prefix, ` ${message}`);
  if (detail) {
    const line = document.createElement("span");
    line.className = "admin-message-detail";
    line.textContent = detail;
    element.append(line);
  }
}
