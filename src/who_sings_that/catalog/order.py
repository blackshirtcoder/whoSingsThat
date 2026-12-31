"""Shared catalog text comparison. Never use folded names as identities."""

import re
from unicodedata import category, decimal, normalize


def fold(value: str) -> str:
    return "".join(
        char
        for char in normalize("NFD", value.casefold())
        if not category(char).startswith("M")
    )


def natural(value: str) -> tuple:
    folded = fold(value)
    # Compare digit runs by magnitude without converting arbitrary input to integers.
    parts = re.split(r"(\d+)", folded)
    key = []
    for index, part in enumerate(parts):
        if index % 2:
            digits = "".join(str(decimal(char)) for char in part).lstrip("0")
            key.append((len(digits), digits))
        else:
            key.append((part,))
    return tuple(key)
