"""Pure scoring arithmetic for Who Sings That? V1."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from math import inf, nextafter


class ScoringChoice(Enum):
    """The Songmaster's possible adjudications for a buzzed answer."""

    ARTIST = "artist"
    TITLE = "title"
    BOTH = "both"
    NEITHER = "neither"


_MIN_MULTIPLIER = Decimal("1.0")
MAX_ROUND_POINTS = 2**31 - 1
MAX_MULTIPLIER_DECIMAL_PLACES = 18
MAX_PREVIEW_DROPS = 4096


class InvalidScoringValue(ValueError):
    def __init__(self, field: str, message: str) -> None:
        self.field = field
        self.reason = message
        super().__init__(f"{field} {message}")


@dataclass(frozen=True, slots=True)
class ScoringConfiguration:
    """Installation scoring rules, shared as an immutable game snapshot."""

    artist_base_score: int = 20
    title_base_score: int = 20
    both_base_score: int = 60
    maximum_score_multiplier: Decimal = Decimal("3.0")
    neither_base_score: int = 0

    def __post_init__(self) -> None:
        if type(self.neither_base_score) is not int or not -MAX_ROUND_POINTS <= self.neither_base_score <= 0:
            raise InvalidScoringValue(
                "neither_base_score", f"must be an integer from -{MAX_ROUND_POINTS:,} to 0"
            )
        bases = []
        for name in ("artist_base_score", "title_base_score", "both_base_score"):
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= MAX_ROUND_POINTS:
                raise InvalidScoringValue(name, f"must be a whole number from 0 to {MAX_ROUND_POINTS:,}")
            bases.append(value)
        maximum = self.maximum_score_multiplier
        if (
            not isinstance(maximum, Decimal)
            or not maximum.is_finite()
            or not 1 <= maximum <= MAX_ROUND_POINTS
            or maximum.as_tuple().exponent < -MAX_MULTIPLIER_DECIMAL_PLACES
        ):
            raise InvalidScoringValue(
                "maximum_score_multiplier",
                f"must be a number from 1 to {MAX_ROUND_POINTS:,} "
                f"with at most {MAX_MULTIPLIER_DECIMAL_PLACES} digits after the decimal point",
            )
        peak = {base: int(base * Fraction(maximum)) for base in bases}
        if max(peak.values()) > MAX_ROUND_POINTS:
            raise InvalidScoringValue(
                "maximum_score_multiplier", f"must keep each answer at or below {MAX_ROUND_POINTS:,} points"
            )
        # The browser receives an exact elapsed-time cutoff for each point drop.
        if sum(peak[base] - base for base in bases) > MAX_PREVIEW_DROPS:
            raise InvalidScoringValue(
                "maximum_score_multiplier",
                "is too high for the live score preview with these base points. "
                "Lower the multiplier or base points.",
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
                return self.neither_base_score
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
    """Return the Decimal multiplier for display and archival."""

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
    """Return fixed Neither points or truncate the speed-adjusted award."""

    base = configuration.base_score(choice)
    duration_decimal, plateau_decimal, elapsed_decimal = _validated_inputs(
        duration, plateau_fraction, elapsed_time
    )
    if choice is ScoringChoice.NEITHER:
        return base
    maximum = Fraction(configuration.maximum_score_multiplier)
    duration_exact = Fraction(duration_decimal)
    plateau_end = Fraction(plateau_decimal) * duration_exact
    elapsed_exact = Fraction(elapsed_decimal)

    if elapsed_exact <= plateau_end:
        return int(base * maximum)

    # Keep the ramp and the multiplication exact until the final truncation.
    ramp_remaining = (duration_exact - elapsed_exact) / (duration_exact - plateau_end)
    return base + int(base * (maximum - 1) * ramp_remaining)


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

    # Solve for the inclusive time of each integer award. Converting the exact
    # boundary to a double gives either the first value below the award or its
    # predecessor. As in calculate_points, compare the double's decimal spelling.
    extra_points = configuration.base_score(choice) * (
        Fraction(configuration.maximum_score_multiplier) - 1
    )
    seconds_per_point = duration * (1 - Fraction(plateau_fraction)) / extra_points

    def first_below(points: int) -> float:
        boundary = duration - (points - end) * seconds_per_point
        rounded = float(boundary)
        return rounded if Fraction(str(rounded)) > boundary else nextafter(rounded, inf)

    return tuple(first_below(points) for points in range(start, end, -1))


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
