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

export async function adminRequest(path, { method = "GET", json, form, download = false, exactTrackIds = false, signal } = {}) {
  const options = { method, cache: "no-store", headers: { Accept: "application/json" } };
  if (signal) options.signal = signal;
  if (form) options.body = form;
  if (json !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(json, (_key, value) =>
      typeof value === "bigint" ? JSON.rawJSON(value.toString()) : value);
  }

  let response;
  try {
    response = await fetch(`/api/admin${path}`, options);
  } catch (cause) {
    throw new AdminApiError("Network error while contacting the server.", { kind: "network", cause });
  }

  if (download && response.ok) return response;

  let body;
  try {
    // SQLite track IDs are signed 64-bit integers. Keep larger identities exact
    // while leaving ordinary administrative numbers and strings untouched.
    body = exactTrackIds
      ? JSON.parse(await response.text(), preserveTrackId)
      : await response.json();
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


function preserveTrackId(key, value, context) {
  if ((key === "track_id" || /^\d+$/.test(key)) && Number.isInteger(value)
      && !Number.isSafeInteger(value)) {
    return BigInt(context.source);
  }
  return value;
}
