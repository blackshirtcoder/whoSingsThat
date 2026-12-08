"""Pure scoring arithmetic for Who Sings That? V1."""

from bisect import bisect_right
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from functools import cache, lru_cache
from struct import pack, unpack


class ScoringChoice(Enum):
    """The Songmaster's possible adjudications for a buzzed answer."""

    ARTIST = "artist"
    TITLE = "title"
    BOTH = "both"
    NEITHER = "neither"


_MIN_MULTIPLIER = Decimal("1.0")


@dataclass(frozen=True, slots=True)
class ScoringConfiguration:
    """Installation scoring rules, shared as an immutable game snapshot."""

    artist_base_score: int = 20
    title_base_score: int = 20
    both_base_score: int = 60
    maximum_score_multiplier: Decimal = Decimal("3.0")

    def __post_init__(self) -> None:
        # Bound the work and payload size of the per-point playback preview.
        for name in ("artist_base_score", "title_base_score", "both_base_score"):
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= 250:
                raise ValueError(f"{name} must be an integer from 0 to 250")
        maximum = self.maximum_score_multiplier
        if (
            not isinstance(maximum, Decimal)
            or not maximum.is_finite()
            or not 1 <= maximum <= 5
            or maximum.as_tuple().exponent < -2
        ):
            raise ValueError(
                "maximum_score_multiplier must be a decimal from 1 to 5 "
                "with at most two fractional digits"
            )

    def base_score(self, choice: ScoringChoice) -> int:
        match choice:
            case ScoringChoice.ARTIST:
                return self.artist_base_score
            case ScoringChoice.TITLE:
                return self.title_base_score
            case ScoringChoice.BOTH:
                return self.both_base_score
            case ScoringChoice.NEITHER:
                return 0
        raise TypeError("choice must be a ScoringChoice")


DEFAULT_SCORING_CONFIGURATION = ScoringConfiguration()


def _as_decimal(value: float | Decimal, *, name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"{name} must be a number")

    try:
        converted = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError(f"{name} must be finite") from error

    if not converted.is_finite():
        raise ValueError(f"{name} must be finite")
    return converted


def _validated_inputs(
    duration: float | Decimal,
    plateau_fraction: float | Decimal,
    elapsed_time: float | Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    duration_decimal = _as_decimal(duration, name="duration")
    plateau_decimal = _as_decimal(plateau_fraction, name="plateau_fraction")
    elapsed_decimal = _as_decimal(elapsed_time, name="elapsed_time")

    if duration_decimal <= 0:
        raise ValueError("duration must be greater than zero")
    if not Decimal(0) <= plateau_decimal <= Decimal(1):
        raise ValueError("plateau_fraction must be between 0 and 1 inclusive")
    if not Decimal(0) <= elapsed_decimal <= duration_decimal:
        raise ValueError("elapsed_time must be between 0 and duration inclusive")

    return duration_decimal, plateau_decimal, elapsed_decimal


def exact_speed_multiplier(
    duration: float | Decimal,
    plateau_fraction: float | Decimal,
    elapsed_time: float | Decimal,
    configuration: ScoringConfiguration = DEFAULT_SCORING_CONFIGURATION,
) -> Decimal:
    """Return the exact Decimal multiplier used by authoritative scoring."""

    duration_decimal, plateau_decimal, elapsed_decimal = _validated_inputs(
        duration, plateau_fraction, elapsed_time
    )
    plateau_end = plateau_decimal * duration_decimal
    maximum = configuration.maximum_score_multiplier

    if elapsed_decimal <= plateau_end or plateau_decimal == 1:
        multiplier = maximum
    else:
        multiplier = maximum - (maximum - _MIN_MULTIPLIER) * (
            elapsed_decimal - plateau_end
        ) / (duration_decimal - plateau_end)

    return min(maximum, max(_MIN_MULTIPLIER, multiplier))


def speed_multiplier(
    duration: float | Decimal,
    plateau_fraction: float | Decimal,
    elapsed_time: float | Decimal,
    configuration: ScoringConfiguration = DEFAULT_SCORING_CONFIGURATION,
) -> float:
    """Return the V1 speed multiplier for an authoritative buzz time."""

    return float(exact_speed_multiplier(duration, plateau_fraction, elapsed_time, configuration))


def calculate_points(
    choice: ScoringChoice,
    duration: float | Decimal,
    plateau_fraction: float | Decimal,
    elapsed_time: float | Decimal,
    configuration: ScoringConfiguration = DEFAULT_SCORING_CONFIGURATION,
) -> int:
    """Return awarded points, truncated after applying the speed multiplier."""

    base = configuration.base_score(choice)
    multiplier = exact_speed_multiplier(duration, plateau_fraction, elapsed_time, configuration)
    return int(Decimal(base) * multiplier)


def scoring_curve(
    duration: int,
    plateau_fraction: Decimal,
    configuration: ScoringConfiguration = DEFAULT_SCORING_CONFIGURATION,
) -> dict:
    """Describe the vertices of the current piecewise-linear scoring rule."""

    plateau_end = plateau_fraction * duration
    return {
        "duration_seconds": duration,
        "plateau_end_seconds": float(plateau_end),
        "minimum_multiplier": float(_MIN_MULTIPLIER),
        "maximum_multiplier": speed_multiplier(duration, plateau_fraction, 0, configuration),
        "timeout_multiplier": speed_multiplier(duration, plateau_fraction, duration, configuration),
        "base_points": {choice.value: configuration.base_score(choice) for choice in ScoringChoice},
    }


def _point_drop_times(
    choice: ScoringChoice,
    duration: int,
    plateau_fraction: Decimal,
    configuration: ScoringConfiguration,
) -> tuple[float, ...]:
    start = calculate_points(choice, duration, plateau_fraction, 0, configuration)
    end = calculate_points(choice, duration, plateau_fraction, duration, configuration)
    if start == end:
        return ()

    # Positive double bit patterns sort in elapsed-time order. Find the first
    # representable elapsed time below each award using the actual Decimal rule.
    # This preserves inclusive integer-point boundaries without a JS epsilon.
    last_elapsed = unpack(">Q", pack(">d", duration))[0]

    def elapsed_for(bits: int) -> float:
        return unpack(">d", pack(">Q", bits))[0]

    @cache
    def negative_points(bits: int) -> int:
        return -calculate_points(
            choice, duration, plateau_fraction, elapsed_for(bits), configuration
        )

    elapsed_bits = range(last_elapsed + 1)
    return tuple(
        elapsed_for(bisect_right(elapsed_bits, -points, key=negative_points))
        for points in range(start, end, -1)
    )


@lru_cache(maxsize=128)
def scoring_point_drops(
    duration: int,
    plateau_fraction: Decimal,
    configuration: ScoringConfiguration = DEFAULT_SCORING_CONFIGURATION,
) -> dict:
    """Describe every point change for a browser preview at a given elapsed time."""

    drops_by_base: dict[int, tuple[float, ...]] = {}
    preview = {}
    for choice in (ScoringChoice.ARTIST, ScoringChoice.TITLE, ScoringChoice.BOTH):
        base = configuration.base_score(choice)
        if base not in drops_by_base:
            drops_by_base[base] = _point_drop_times(
                choice, duration, plateau_fraction, configuration
            )
        preview[choice.value] = {
            "initial_points": calculate_points(choice, duration, plateau_fraction, 0, configuration),
            "drop_times": drops_by_base[base],
        }
    return preview
