from bisect import bisect_right
from decimal import Decimal
from fractions import Fraction
from math import inf, nextafter

import pytest

from who_sings_that.domain.scoring import (
    DEFAULT_SCORING_CONFIGURATION,
    ScoringChoice,
    ScoringConfiguration,
    calculate_points,
    scoring_curve,
    scoring_point_drops,
    speed_multiplier,
)


@pytest.mark.parametrize(
    ("duration", "fraction", "plateau", "timeout"),
    [
        (20, "0.3", 6, 1),
        (37, "0.125", 4.625, 1),
        (40, "0", 0, 1),
        (7, "1", 7, 3),
        (5, "0.99999999", 4.99999995, 1),
        (2**53 - 1, "0.999999999999999999", float(2**53 - 1), 1),
    ],
)
def test_scoring_preview_matches_every_authoritative_point_boundary(
    duration: int, fraction: str, plateau: float, timeout: float
) -> None:
    plateau_fraction = Decimal(fraction)
    curve = scoring_curve(duration, plateau_fraction)
    assert curve["plateau_end_seconds"] == plateau
    assert curve["maximum_multiplier"] == 3
    assert curve["minimum_multiplier"] == 1
    assert curve["timeout_multiplier"] == timeout

    preview = scoring_point_drops(duration, plateau_fraction)
    for choice in (ScoringChoice.ARTIST, ScoringChoice.TITLE, ScoringChoice.BOTH):
        initial = preview[choice.value]["initial_points"]
        drops = preview[choice.value]["drop_times"]
        assert len(drops) == initial - calculate_points(
            choice, duration, plateau_fraction, duration
        )
        samples = [0, plateau, (plateau + duration) / 2, duration]
        for drop in drops:
            samples.extend((nextafter(drop, -inf), drop))
        for elapsed in samples:
            assert initial - bisect_right(drops, elapsed) == calculate_points(
                choice, duration, plateau_fraction, elapsed
            )


@pytest.mark.parametrize(
    ("choice", "base_score"),
    [
        (ScoringChoice.ARTIST, 20),
        (ScoringChoice.TITLE, 20),
        (ScoringChoice.BOTH, 60),
        (ScoringChoice.NEITHER, 0),
    ],
)
def test_v1_base_scores(choice: ScoringChoice, base_score: int) -> None:
    assert DEFAULT_SCORING_CONFIGURATION.base_score(choice) == base_score


@pytest.mark.parametrize("maximum", [Decimal(1), Decimal(2), Decimal("2.25")])
@pytest.mark.parametrize("plateau", [Decimal(0), Decimal("0.2"), Decimal(1)])
def test_configured_curve_and_cutoffs(maximum: Decimal, plateau: Decimal) -> None:
    config = ScoringConfiguration(0, 13, 41, maximum)
    duration = 20
    end = maximum if plateau == 1 else Decimal(1)
    assert scoring_curve(duration, plateau, config) == {
        "duration_seconds": duration,
        "plateau_end_seconds": float(duration * plateau),
        "minimum_multiplier": 1,
        "maximum_multiplier": float(maximum),
        "timeout_multiplier": float(end),
        "base_points": {"artist": 0, "title": 13, "both": 41, "neither": 0},
    }
    midpoint = (duration * plateau + duration) / 2
    assert calculate_points(ScoringChoice.TITLE, duration, plateau, midpoint, config) == int(
        13 * (maximum + end) / 2
    )
    assert calculate_points(ScoringChoice.BOTH, duration, plateau, midpoint, config) == int(
        41 * (maximum + end) / 2
    )
    preview = scoring_point_drops(duration, plateau, config)
    for choice, base in [(ScoringChoice.ARTIST, 0), (ScoringChoice.TITLE, 13), (ScoringChoice.BOTH, 41)]:
        initial = preview[choice.value]["initial_points"]
        drops = preview[choice.value]["drop_times"]
        assert initial == int(base * maximum)
        assert len(drops) == initial - int(base * end)
        for index, drop in enumerate(drops):
            assert calculate_points(choice, duration, plateau, nextafter(drop, -inf), config) == initial - index
            assert calculate_points(choice, duration, plateau, drop, config) == initial - index - 1


def test_multiplier_stays_at_maximum_through_plateau_boundary() -> None:
    assert speed_multiplier(30, Decimal("0.1"), Decimal("2.999")) == 3.0
    assert speed_multiplier(30, Decimal("0.1"), 3) == 3.0


def test_multiplier_decays_linearly_after_plateau() -> None:
    assert speed_multiplier(30, Decimal("0.1"), Decimal("9.75")) == 2.5
    assert speed_multiplier(30, Decimal("0.1"), Decimal("16.5")) == 2.0
    assert speed_multiplier(30, Decimal("0.1"), Decimal("23.25")) == 1.5


def test_multiplier_reaches_minimum_at_duration() -> None:
    assert speed_multiplier(30, Decimal("0.1"), 30) == 1.0


def test_zero_percent_plateau_only_awards_maximum_at_zero() -> None:
    assert speed_multiplier(10, 0, 0) == 3.0
    assert speed_multiplier(10, 0, Decimal("0.001")) < 3.0
    assert speed_multiplier(10, 0, 10) == 1.0


@pytest.mark.parametrize("elapsed_time", [0, 50, 100])
def test_hundred_percent_plateau_is_always_maximum(elapsed_time: int) -> None:
    assert speed_multiplier(100, 1, elapsed_time) == 3.0


@pytest.mark.parametrize(
    ("choice", "expected_points"),
    [
        (ScoringChoice.ARTIST, 60),
        (ScoringChoice.TITLE, 60),
        (ScoringChoice.BOTH, 180),
        (ScoringChoice.NEITHER, 0),
    ],
)
def test_points_at_maximum_multiplier(
    choice: ScoringChoice, expected_points: int
) -> None:
    assert calculate_points(choice, 30, Decimal("0.1"), 3) == expected_points


@pytest.mark.parametrize(
    ("choice", "expected_points"),
    [
        (ScoringChoice.ARTIST, 20),
        (ScoringChoice.TITLE, 20),
        (ScoringChoice.BOTH, 60),
        (ScoringChoice.NEITHER, 0),
    ],
)
def test_points_at_minimum_multiplier(
    choice: ScoringChoice, expected_points: int
) -> None:
    assert calculate_points(choice, 30, Decimal("0.1"), 30) == expected_points


def test_final_points_are_truncated_not_rounded() -> None:
    # With no plateau, t=5.05 of 10 gives 1.99x: 20 * 1.99 = 39.8.
    assert calculate_points(ScoringChoice.ARTIST, 10, 0, Decimal("5.05")) == 39


def test_decimal_arithmetic_is_exact_at_integer_point_boundary() -> None:
    # 20 * 2.95 is exactly 59 and must not become 58 due to float drift.
    assert calculate_points(ScoringChoice.ARTIST, 40, 0, 1) == 59


@pytest.mark.parametrize("duration", [0, -1, Decimal("-0.01")])
def test_non_positive_duration_is_rejected(duration: int | Decimal) -> None:
    with pytest.raises(ValueError, match="duration must be greater than zero"):
        speed_multiplier(duration, 0.1, 0)


@pytest.mark.parametrize("plateau_fraction", [-1, Decimal("-0.01"), 1.01, 2])
def test_out_of_range_plateau_is_rejected(
    plateau_fraction: float | Decimal,
) -> None:
    with pytest.raises(ValueError, match="plateau_fraction must be between 0 and 1"):
        speed_multiplier(30, plateau_fraction, 0)


@pytest.mark.parametrize("elapsed_time", [-1, Decimal("-0.01"), 30.01, 31])
def test_out_of_range_elapsed_time_is_rejected(
    elapsed_time: float | Decimal,
) -> None:
    with pytest.raises(ValueError, match="elapsed_time must be between 0 and duration"):
        speed_multiplier(30, 0.1, elapsed_time)


@pytest.mark.parametrize(
    ("argument", "values"),
    [
        ("duration", (float("nan"), 0.1, 0)),
        ("duration", (float("inf"), 0.1, 0)),
        ("plateau_fraction", (30, float("nan"), 0)),
        ("plateau_fraction", (30, float("inf"), 0)),
        ("elapsed_time", (30, 0.1, float("nan"))),
        ("elapsed_time", (30, 0.1, float("inf"))),
    ],
)
def test_non_finite_arguments_are_rejected(
    argument: str, values: tuple[float | int, float, float | int]
) -> None:
    with pytest.raises(ValueError, match=rf"{argument} must be finite"):
        speed_multiplier(*values)


@pytest.mark.parametrize(
    ("argument", "values"),
    [
        ("duration", (True, 0.1, 0)),
        ("duration", ("30", 0.1, 0)),
        ("plateau_fraction", (30, None, 0)),
        ("elapsed_time", (30, 0.1, False)),
    ],
)
def test_non_numeric_arguments_are_rejected(
    argument: str, values: tuple[object, object, object]
) -> None:
    with pytest.raises(TypeError, match=rf"{argument} must be a number"):
        speed_multiplier(*values)  # type: ignore[arg-type]


def test_invalid_scoring_choice_is_rejected() -> None:
    with pytest.raises(TypeError, match="choice must be a ScoringChoice"):
        calculate_points("artist", 30, 0.1, 0)  # type: ignore[arg-type]


def test_fractional_configuration_keeps_exact_award_and_truncation():
    rules = ScoringConfiguration(0, 11, 19, Decimal("2.125000000000000001"))
    assert calculate_points(ScoringChoice.ARTIST, 30, Decimal(".1"), 8, rules) == 0
    assert calculate_points(ScoringChoice.TITLE, 30, Decimal(".1"), 8, rules) == 21
    assert calculate_points(ScoringChoice.BOTH, 30, Decimal(".1"), 8, rules) == 36
    assert calculate_points(ScoringChoice.BOTH, 30, Decimal(".1"), 30, rules) == 19


def test_multiplier_one_keeps_all_awards_constant():
    rules = ScoringConfiguration(11, 0, 47, Decimal("1.0"))
    for elapsed in (0, 3, 12, 30):
        assert calculate_points(ScoringChoice.ARTIST, 30, Decimal(".1"), elapsed, rules) == 11
        assert calculate_points(ScoringChoice.TITLE, 30, Decimal(".1"), elapsed, rules) == 0
        assert calculate_points(ScoringChoice.BOTH, 30, Decimal(".1"), elapsed, rules) == 47
    assert all(not choice["drop_times"] for choice in scoring_point_drops(30, Decimal(".1"), rules).values())


@pytest.mark.parametrize(
    ("duration", "plateau", "maximum", "base", "boundary", "award"),
    [
        (30, "0.1", "3", 60, 25.5, 80),
        (30, "0", "3", 60, 20.5, 98),
        (32, "0.25", "2.5", 40, 20.0, 70),
        (19, "0", "1.75", 76, 9.0, 106),
        (16, "0.5", "1.000001", 8_000_000, 9.0, 8_000_007),
    ],
)
def test_integer_award_and_adjacent_timestamps_against_exact_oracle(
    duration, plateau, maximum, base, boundary, award,
) -> None:
    configuration = (
        DEFAULT_SCORING_CONFIGURATION
        if (base, maximum) == (60, "3")
        else ScoringConfiguration(0, 0, base, Decimal(maximum))
    )
    choice = ScoringChoice.BOTH
    fraction = Decimal(plateau)
    curve = scoring_point_drops(duration, fraction, configuration)["both"]
    assert calculate_points(choice, duration, fraction, boundary, configuration) == award
    for elapsed in (nextafter(boundary, -inf), boundary, nextafter(boundary, inf)):
        # Independently interpolate the endpoint awards as a weighted average.
        plateau_end = Fraction(plateau) * duration
        progress = (Fraction(str(elapsed)) - plateau_end) / (duration - plateau_end)
        peak_award = base * Fraction(maximum)
        expected = int((1 - progress) * peak_award + progress * base)
        assert calculate_points(choice, duration, fraction, elapsed, configuration) == expected
        assert curve["initial_points"] - bisect_right(curve["drop_times"], elapsed) == expected
