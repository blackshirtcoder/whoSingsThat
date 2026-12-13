from decimal import Decimal, localcontext

import pytest

from who_sings_that.catalog.fingerprint import (
    canonical_recording_bytes,
    format_recording_fingerprint,
    normalize_recording_text,
    recording_fingerprint,
)


@pytest.mark.parametrize(
    ("values", "canonical", "sha256"),
    [
        (
            ("  EAGLES ", "Hotel\tCalifornia", 390.127, 15600000),
            b'["eagles","hotel california",390127,15600000]',
            "1bad2517c1520ceeac8979d2fd4787af077a70964a3757b669bdf950cc9f645e",
        ),
        (
            ('Ｂｅｙｏｎｃｅ\u0301|"Live"', "CAFE\u0301\\Mix", 1.0005, 42),
            r'["beyoncé|\"live\"","café\\mix",1001,42]'.encode(),
            "34a8992cfbd5e3eec2c532fd88d64a1e3d7c16d0ae193d9137b2c0f63f2735a9",
        ),
    ],
)
def test_known_canonical_bytes_and_sha256_vectors(values, canonical, sha256):
    # Full digests obtained from sha256sum over the literal canonical bytes.
    assert canonical_recording_bytes(*values) == canonical
    fingerprint = recording_fingerprint(*values)
    assert fingerprint == recording_fingerprint(*values) == sha256[:16]
    assert len(fingerprint) == 16
    assert set(fingerprint) <= set("0123456789abcdef")


def test_text_normalization_preserves_meaningful_characters():
    assert normalize_recording_text("\t The\u2003Ｓｔｒａße \n —\tCafé!  ") == (
        "the strasse — café!"
    )
    assert recording_fingerprint("Straße", "Ｄance\u00a0  Mix", 1, 20) == (
        recording_fingerprint("STRASSE", "dance mix", 1, 20)
    )


def test_json_distinguishes_embedded_delimiter_boundaries():
    assert recording_fingerprint("a|b", "c", 1, 20) != (
        recording_fingerprint("a", "b|c", 1, 20)
    )


@pytest.mark.parametrize(
    ("seconds", "milliseconds"),
    [
        (1, 1000),
        (0.0005, 1),
        (1.2344999999999997, 1234),
        (1.2345, 1235),
        (1.2345000000000002, 1235),
        (Decimal("1.234499999999999999999999999999999"), 1234),
    ],
)
def test_duration_rounds_half_up_independently_of_decimal_context(
    seconds, milliseconds
):
    with localcontext(prec=2):
        assert canonical_recording_bytes("a", "b", seconds, 20) == (
            f'["a","b",{milliseconds},20]'.encode()
        )


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("value", [None, "", "\u2003  \r\t", 42, "\ud800"])
def test_invalid_artist_or_title(index, value):
    values = ["artist", "title", 1, 20]
    values[index] = value
    assert recording_fingerprint(*values) is None


@pytest.mark.parametrize(
    "duration",
    [
        None,
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("sNaN"),
        True,
        "1.2",
        1j,
        0.0004999999999999999,
    ],
)
def test_invalid_duration(duration):
    assert recording_fingerprint("a", "b", duration, 20) is None


@pytest.mark.parametrize("size", [None, 0, -1, True, False, 1.5, 20.0, "20"])
def test_invalid_file_size(size):
    assert recording_fingerprint("a", "b", 1, size) is None


def test_canonicalization_reports_every_invalid_component():
    with pytest.raises(ValueError) as error:
        canonical_recording_bytes(None, " ", 0.0001, 1.5)
    assert str(error.value).split("; ") == [
        "artist is missing",
        "title must be nonempty UTF-8 text",
        "duration rounds to zero milliseconds",
        "file size must be a positive integer byte count",
    ]


@pytest.mark.parametrize(
    "changed",
    [
        ("the a", "café!", 1, 20),
        ("a", "cafe!", 1, 20),
        ("a", "café", 1, 20),
        ("a", "café!", 1.001, 20),
        ("a", "café!", 1, 21),
    ],
)
def test_each_component_affects_the_fingerprint(changed):
    assert recording_fingerprint(*changed) != recording_fingerprint("a", "café!", 1, 20)


def test_display_format_preserves_leading_zeroes():
    assert format_recording_fingerprint("007816bf8f01cfea") == "0078-16bf-8f01-cfea"
