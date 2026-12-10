// Keep the host and its live-region role in place across updates.
export function showMessage(element, message = "", severity = "info") {
  element.dataset.severity = severity;
  if (!message) {
    element.replaceChildren();
    return;
  }

  const prefix = document.createElement("strong");
  prefix.textContent = `${severity.toUpperCase()}:`;
  element.replaceChildren(prefix, ` ${message}`);
}
