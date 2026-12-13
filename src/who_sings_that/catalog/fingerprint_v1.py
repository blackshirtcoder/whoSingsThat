"""Version 1 recording fingerprints. Preserve these semantics for revision 0010."""

import hashlib
import json
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from numbers import Integral


def normalize_recording_text(value: object) -> str | None:
    """Normalize a nonempty artist or title for recording matching."""
    if not isinstance(value, str):
        return None
    normalized = " ".join(unicodedata.normalize("NFKC", value).split()).casefold()
    try:
        normalized.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return normalized or None


def _duration_milliseconds(value: object) -> int:
    if value is None:
        raise ValueError("duration is missing")
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError("duration must be numeric")
    seconds = Decimal(str(value)) if isinstance(value, float) else Decimal(value)
    if not seconds.is_finite() or seconds <= 0:
        raise ValueError("duration must be finite and positive")
    if seconds < Decimal("0.0005"):
        raise ValueError("duration rounds to zero milliseconds")

    # Shifting the exponent directly avoids precision loss from the ambient
    # decimal context before applying the specified rounding policy.
    sign, digits, exponent = seconds.as_tuple()
    milliseconds = Decimal((sign, digits, exponent + 3))
    return int(milliseconds.to_integral_value(rounding=ROUND_HALF_UP))


def canonical_recording_bytes(
    artist: object, title: object, duration_seconds: object, file_size_bytes: object
) -> bytes:
    """Return the UTF-8 hash input or raise ValueError with all invalid components."""
    normalized_artist = normalize_recording_text(artist)
    normalized_title = normalize_recording_text(title)
    errors = []
    for label, original, normalized in (
        ("artist", artist, normalized_artist),
        ("title", title, normalized_title),
    ):
        if original is None:
            errors.append(f"{label} is missing")
        elif normalized is None:
            errors.append(f"{label} must be nonempty UTF-8 text")

    try:
        milliseconds = _duration_milliseconds(duration_seconds)
    except (TypeError, ValueError) as error:
        errors.append(str(error))

    if file_size_bytes is None:
        errors.append("file size is missing")
    elif (
        isinstance(file_size_bytes, bool)
        or not isinstance(file_size_bytes, Integral)
        or file_size_bytes <= 0
    ):
        errors.append("file size must be a positive integer byte count")

    if errors:
        raise ValueError("; ".join(errors))
    components = [
        normalized_artist,
        normalized_title,
        milliseconds,
        int(file_size_bytes),
    ]
    return json.dumps(components, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def recording_fingerprint(
    artist: object, title: object, duration_seconds: object, file_size_bytes: object
) -> str | None:
    """Return the first 64 bits of SHA-256 as lowercase hex, or None."""
    try:
        canonical_bytes = canonical_recording_bytes(
            artist, title, duration_seconds, file_size_bytes
        )
    except ValueError:
        return None
    return hashlib.sha256(canonical_bytes).hexdigest()[:16]


def format_recording_fingerprint(fingerprint: str) -> str:
    """Group a stored fingerprint into four groups for display."""
    return "-".join(fingerprint[start : start + 4] for start in range(0, 16, 4))
