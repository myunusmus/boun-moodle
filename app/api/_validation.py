"""Field validators shared by the Person 1 resources (owner: Person 1).

They turn bad client input into 400 errors *before* it reaches the database,
so that PostgreSQL never sees an over-long string or a non-finite number
(which would otherwise surface as a 500).

    text_field(data, field, max_len=None, required=True)  -> str | None
    positive_number(data, field)                          -> float
    finite_number(value, field)                           -> float
"""
from __future__ import annotations

import math
from typing import Any, Dict, Optional

from ..errors import APIError


def text_field(data: Dict[str, Any], field: str, max_len: Optional[int] = None,
               required: bool = True) -> Optional[str]:
    """Return `data[field]` stripped; 400 if not a string, empty (when required) or too long.

    Optional fields accept null and return None.
    """
    value = data.get(field)
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise APIError(400, f"'{field}' must be a string")
    value = value.strip()
    if required and not value:
        raise APIError(400, f"'{field}' must not be empty")
    if max_len is not None and len(value) > max_len:
        raise APIError(400, f"'{field}' must be at most {max_len} characters")
    return value


def finite_number(value: Any, field: str) -> float:
    """Return `value` as float; 400 unless it is a real, finite JSON number (not bool, NaN or Infinity)."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise APIError(400, f"'{field}' must be a number")
    return float(value)


def positive_number(data: Dict[str, Any], field: str) -> float:
    """Return `data[field]` as a finite float > 0, else 400."""
    value = finite_number(data.get(field), field)
    if value <= 0:
        raise APIError(400, f"'{field}' must be a positive number")
    return value
