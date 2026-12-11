"""Pure business logic and CSV indexing for P4 Pincode Serviceability API."""

from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

REASON_INVALID_REQUEST = "INVALID_REQUEST"
REASON_PINCODE_NOT_FOUND = "PINCODE_NOT_FOUND"
REASON_PINCODE_NOT_SERVICEABLE = "PINCODE_NOT_SERVICEABLE"
REASON_COD_NOT_APPLICABLE = "COD_NOT_APPLICABLE"
REASON_CONFLICTING_COD_RECORDS = "CONFLICTING_COD_RECORDS"
REASON_COD_DISABLED = "COD_DISABLED"
REASON_MISSING_OR_INVALID_COD_LIMIT = "MISSING_OR_INVALID_COD_LIMIT"
REASON_COD_EXCEEDS_MAX = "COD_EXCEEDS_MAX"
REASON_ELIGIBLE = "ELIGIBLE"

_COD_AMOUNT_RE = re.compile(r"[0-9]+(?:\.[0-9]{1,2})?", re.ASCII)
_ZERO = Decimal("0")


class ValidationError(ValueError):
    """Raised when request query parameters fail format or type validation."""


@dataclass(frozen=True)
class _RawCsvRow:
    pincode: str
    city: str
    serviceable: bool
    cod_allowed: bool
    max_cod_raw: str


@dataclass(frozen=True)
class PincodePolicy:
    """Order-independent aggregated serviceability policy for a single pincode."""

    pincode: str
    city: str | None
    serviceable: bool
    cod_allowed: bool
    max_cod: Decimal | None
    has_conflicting_cod: bool
    has_missing_or_invalid_cod_limit: bool
    record_count: int


def validate_pincode(raw_pincode: str | None) -> str:
    """Validate that pincode is a string of exactly six ASCII digits."""
    if not isinstance(raw_pincode, str) or len(raw_pincode) != 6:
        raise ValidationError("Parameter 'pincode' must be exactly 6 ASCII digits.")
    if not all("0" <= ch <= "9" for ch in raw_pincode):
        raise ValidationError("Parameter 'pincode' must contain only ASCII digits (0-9).")
    return raw_pincode


def validate_cod_amount(raw_amount: str | None) -> Decimal:
    """Validate and parse cod_amount as a non-negative finite Decimal with <= 2 decimals."""
    if not isinstance(raw_amount, str) or not _COD_AMOUNT_RE.fullmatch(raw_amount):
        raise ValidationError(
            "Parameter 'cod_amount' must be a non-negative decimal with at most 2 fractional digits."
        )
    try:
        amount = Decimal(raw_amount)
    except InvalidOperation as exc:
        raise ValidationError("Parameter 'cod_amount' is not a valid decimal number.") from exc

    if not amount.is_finite() or amount < _ZERO:
        raise ValidationError("Parameter 'cod_amount' must be finite and non-negative.")
    return amount


def _parse_flag(value: str) -> bool:
    """Parse 'Y'/'N' CSV flag strictly; anything other than 'Y' is treated as False."""
    return value.strip().upper() == "Y"


def _parse_positive_limit(raw_value: str) -> Decimal | None:
    """Parse a positive finite max_cod Decimal from CSV, or return None if missing/invalid."""
    cleaned = raw_value.strip()
    if not cleaned:
        return None
    try:
        limit = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not limit.is_finite() or limit <= _ZERO:
        return None
    return limit


def _aggregate_rows(pincode: str, rows: list[_RawCsvRow]) -> PincodePolicy:
    """Merge one or more CSV rows for a pincode deterministically and order-independently."""
    serviceable = all(row.serviceable for row in rows)
    cod_allowed = all(row.cod_allowed for row in rows)

    distinct_cities = {row.city for row in rows if row.city}
    city = next(iter(distinct_cities)) if len(distinct_cities) == 1 else None

    distinct_cod_flags = {row.cod_allowed for row in rows}
    has_conflicting_cod = len(distinct_cod_flags) > 1

    parsed_limits = [_parse_positive_limit(row.max_cod_raw) for row in rows]
    has_missing_or_invalid_cod_limit = False
    effective_max_cod: Decimal | None = None

    if cod_allowed and not has_conflicting_cod:
        if any(limit is None for limit in parsed_limits):
            has_missing_or_invalid_cod_limit = True
        else:
            distinct_limits = {limit for limit in parsed_limits if limit is not None}
            if len(distinct_limits) > 1:
                has_conflicting_cod = True
            elif len(distinct_limits) == 1:
                effective_max_cod = next(iter(distinct_limits))

    if not serviceable or not cod_allowed or has_conflicting_cod or has_missing_or_invalid_cod_limit:
        effective_max_cod = None

    return PincodePolicy(
        pincode=pincode,
        city=city,
        serviceable=serviceable,
        cod_allowed=cod_allowed,
        max_cod=effective_max_cod,
        has_conflicting_cod=has_conflicting_cod,
        has_missing_or_invalid_cod_limit=has_missing_or_invalid_cod_limit,
        record_count=len(rows),
    )


def load_pincode_index(csv_path: str | Path) -> dict[str, PincodePolicy]:
    """Load p4_pincodes.csv into an in-memory dict keyed by 6-digit pincode."""
    path = Path(csv_path)
    grouped: dict[str, list[_RawCsvRow]] = defaultdict(list)

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for record in reader:
            pincode = (record.get("pincode") or "").strip()
            if not pincode:
                continue
            grouped[pincode].append(
                _RawCsvRow(
                    pincode=pincode,
                    city=(record.get("city") or "").strip(),
                    serviceable=_parse_flag(record.get("serviceable") or ""),
                    cod_allowed=_parse_flag(record.get("cod_allowed") or ""),
                    max_cod_raw=record.get("max_cod") or "",
                )
            )

    return {
        pincode: _aggregate_rows(pincode, rows)
        for pincode, rows in grouped.items()
    }


def _decimal_to_json_number(value: Decimal | None) -> int | float | str | None:
    """Convert Decimal to int when integral, finite float otherwise, or str on float overflow."""
    if value is None:
        return None
    if value == value.to_integral_value():
        return int(value)
    as_float = float(value)
    if not math.isfinite(as_float):
        return str(value)
    return as_float


def evaluate_serviceability(
    pincode: str,
    cod_amount: Decimal,
    index: dict[str, PincodePolicy],
) -> dict[str, Any]:
    """Evaluate delivery serviceability and COD eligibility using strict rule precedence."""
    # Decimal strings preserve cents and avoid Python's integer-to-string limit
    # for very large valid amounts. Never round monetary input through float.
    amount_json = format(cod_amount, "f")
    policy = index.get(pincode)

    if policy is None:
        return {
            "pincode": pincode,
            "city": None,
            "serviceable": False,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_PINCODE_NOT_FOUND,
            "reason": f"Pincode {pincode} was not found in the serviceability dataset.",
        }

    if not policy.serviceable:
        return {
            "pincode": pincode,
            "city": policy.city,
            "serviceable": False,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_PINCODE_NOT_SERVICEABLE,
            "reason": f"Pincode {pincode} is not serviceable for delivery.",
        }

    if cod_amount == _ZERO:
        return {
            "pincode": pincode,
            "city": policy.city,
            "serviceable": True,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_COD_NOT_APPLICABLE,
            "reason": "COD is not applicable for a zero-amount prepaid shipment.",
        }

    if policy.has_conflicting_cod:
        return {
            "pincode": pincode,
            "city": policy.city,
            "serviceable": True,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_CONFLICTING_COD_RECORDS,
            "reason": f"Pincode {pincode} has conflicting COD records; COD is denied.",
        }

    if not policy.cod_allowed:
        return {
            "pincode": pincode,
            "city": policy.city,
            "serviceable": True,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_COD_DISABLED,
            "reason": f"Cash on delivery is disabled for pincode {pincode}.",
        }

    if policy.has_missing_or_invalid_cod_limit or policy.max_cod is None:
        return {
            "pincode": pincode,
            "city": policy.city,
            "serviceable": True,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_MISSING_OR_INVALID_COD_LIMIT,
            "reason": f"Pincode {pincode} has a missing or invalid maximum COD limit.",
        }

    if cod_amount > policy.max_cod:
        max_json = _decimal_to_json_number(policy.max_cod)
        return {
            "pincode": pincode,
            "city": policy.city,
            "serviceable": True,
            "cod_allowed": False,
            "cod_amount": amount_json,
            "max_cod": None,
            "reason_code": REASON_COD_EXCEEDS_MAX,
            "reason": f"COD amount {amount_json} exceeds maximum allowed limit of {max_json}.",
        }

    return {
        "pincode": pincode,
        "city": policy.city,
        "serviceable": True,
        "cod_allowed": True,
        "cod_amount": amount_json,
        "max_cod": _decimal_to_json_number(policy.max_cod),
        "reason_code": REASON_ELIGIBLE,
        "reason": "Pincode is serviceable and COD is eligible for the requested amount.",
    }
