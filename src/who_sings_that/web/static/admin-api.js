// HTTP contracts shared by the administrative views.
export class AdminApiError extends Error {
  constructor(message, { status = null, detail = null, body = null, kind = "http", cause } = {}) {
    super(message, { cause });
    this.name = "AdminApiError";
    this.status = status;
    this.detail = detail;
    this.body = body;
    this.code = detail?.code;
    this.kind = kind;
  }
}

export async function adminRequest(path, { method = "GET", json } = {}) {
  const options = { method, cache: "no-store", headers: { Accept: "application/json" } };
  if (json !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(json);
  }

  let response;
  try {
    response = await fetch(`/api/admin${path}`, options);
  } catch (cause) {
    throw new AdminApiError("Network error while contacting the server.", { kind: "network", cause });
  }

  let body;
  try {
    body = await response.json();
  } catch (cause) {
    throw new AdminApiError(`Unexpected server response (HTTP ${response.status}).`, {
      status: response.status, kind: "response", cause,
    });
  }

  if (!response.ok) {
    const detail = body?.detail ?? null;
    const message = typeof detail?.message === "string" && detail.message
      ? detail.message
      : `Request failed (HTTP ${response.status}).`;
    throw new AdminApiError(message, { status: response.status, detail, body });
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new AdminApiError(`Unexpected server response (HTTP ${response.status}).`, {
      status: response.status, body, kind: "response",
    });
  }
  return body;
}
