"""Environment-backed configuration for the FastAPI process."""

from dataclasses import dataclass
from ipaddress import IPv6Address, ip_address
from math import isfinite
from os import environ
from pathlib import Path
from re import fullmatch
from urllib.parse import urlsplit

from who_sings_that.application import DEFAULT_MEDIA_CAPABILITY_LIFETIME_SECONDS


@dataclass(frozen=True, slots=True)
class ServerSettings:
    """Small set of process settings needed by the Phase A server."""

    database_path: Path = Path("wst.sqlite3")
    music_root: Path = Path(".")
    bind_host: str = "127.0.0.1"
    bind_port: int = 8000
    log_level: str = "info"
    max_websocket_message_bytes: int = 65_536
    media_capability_lifetime_seconds: float = DEFAULT_MEDIA_CAPABILITY_LIFETIME_SECONDS
    public_url: str | None = None
    music_volume_uuid: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "public_url", _normalize_public_url(self.public_url))
        if self.music_volume_uuid is not None and (
            not fullmatch(r"[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}", self.music_volume_uuid)
            or not self.music_root.is_absolute()
        ):
            raise ValueError(
                "WST_MUSIC_VOLUME_UUID requires an exFAT UUID and an absolute WST_MUSIC_ROOT"
            )
        if not 1 <= self.bind_port <= 65_535:
            raise ValueError("bind_port must be between 1 and 65535")
        if self.max_websocket_message_bytes <= 0:
            raise ValueError("max_websocket_message_bytes must be positive")
        if (
            not isfinite(self.media_capability_lifetime_seconds)
            or self.media_capability_lifetime_seconds <= 0
        ):
            raise ValueError("media_capability_lifetime_seconds must be positive")

    @classmethod
    def from_environment(cls) -> ServerSettings:
        """Read settings without initializing any application resources."""

        return cls(
            database_path=Path(environ.get("WST_DATABASE_PATH", "wst.sqlite3")),
            music_root=Path(environ.get("WST_MUSIC_ROOT", ".")),
            bind_host=environ.get("WST_HOST", "127.0.0.1"),
            bind_port=_environment_integer("WST_PORT", 8000),
            log_level=environ.get("WST_LOG_LEVEL", "info"),
            public_url=environ.get("WST_PUBLIC_URL"),
            music_volume_uuid=environ.get("WST_MUSIC_VOLUME_UUID"),
            max_websocket_message_bytes=_environment_integer(
                "WST_MAX_WEBSOCKET_MESSAGE_BYTES",
                65_536,
            ),
            media_capability_lifetime_seconds=_environment_float(
                "WST_MEDIA_CAPABILITY_LIFETIME_SECONDS",
                DEFAULT_MEDIA_CAPABILITY_LIFETIME_SECONDS,
            ),
        )


def _normalize_public_url(value: str | None) -> str | None:
    if value is None or not (value := value.strip()):
        return None

    try:
        if any(char.isspace() or ord(char) < 32 for char in value):
            raise ValueError
        url = urlsplit(value)
        host = url.hostname
        port = url.port
        if (
            url.scheme not in {"http", "https"}
            or not host
            or url.path not in {"", "/"}
            or any(char in value for char in "?#\\")
            or url.username is not None
            or port == 0
            or not fullmatch(r"(?:\[[^\]]+\]|[^:\[\]]+)(?::[0-9]+)?", url.netloc)
            or "%" in host
        ):
            raise ValueError

        try:
            address = ip_address(host)
        except ValueError:
            domain = host.removesuffix(".")
            labels = domain.split(".")
            if (
                url.netloc.startswith("[")
                or len(domain) > 253
                or domain == "localhost"
                or domain.endswith(".localhost")
                or fullmatch(r"(?:[0-9]+|0x[0-9a-f]*)", labels[-1])
                or not all(
                    fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels
                )
            ):
                raise ValueError from None
        else:
            effective_address = (
                address.ipv4_mapped or address
                if isinstance(address, IPv6Address)
                else address
            )
            if (
                effective_address.is_loopback
                or effective_address.is_unspecified
                or effective_address.is_multicast
                or (
                    isinstance(effective_address, IPv6Address) and address.is_link_local
                )
            ):
                raise ValueError
            host = f"[{address}]" if isinstance(address, IPv6Address) else str(address)
        authority = f"{host}:{port}" if port is not None else host
        return f"{url.scheme}://{authority}/"
    except ValueError as error:
        raise ValueError(
            "WST_PUBLIC_URL must be an HTTP(S) root URL with a reachable host"
        ) from error


def _environment_integer(name: str, default: int) -> int:
    value = environ.get(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error


def _environment_float(name: str, default: float) -> float:
    value = environ.get(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError as error:
        raise ValueError(f"{name} must be a number") from error


__all__ = ["ServerSettings"]
