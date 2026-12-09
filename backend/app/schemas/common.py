"""Shared field types.

Hours and ratios are Decimal everywhere inside the app. Only when a response is written as JSON
are they turned into JSON numbers (the SPEC wants numbers, not strings): hours rounded to
2 decimals, ratios to 4. Pydantic would otherwise serialise Decimal as a string.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import Field, PlainSerializer, StringConstraints

NO_NUL = r"^[^\x00]*$"  # NUL bytes -> 422, never a 500 from the database

_TWO = Decimal("0.01")
_FOUR = Decimal("0.0001")


def _number(places: Decimal) -> PlainSerializer:
    return PlainSerializer(
        lambda v: float(v.quantize(places, rounding=ROUND_HALF_UP)),
        return_type=float,
        when_used="json",
    )


# --- Output -------------------------------------------------------------------------------------

HoursOut = Annotated[Decimal, _number(_TWO)]
RatioOut = Annotated[Decimal, _number(_FOUR)]

# --- Input --------------------------------------------------------------------------------------

HoursIn = Annotated[Decimal, Field(gt=0, le=24, decimal_places=2)]
CapIn = Annotated[Decimal, Field(gt=0, le=Decimal("9999.99"), decimal_places=2)]  # NUMERIC(6,2)

# Trimmed, non-empty, NUL-free names (project name, client).
NameIn = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=NO_NUL)
]
# Trimmed, NUL-free free text; an empty note is stored as NULL.
NoteIn = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000, pattern=NO_NUL)]
