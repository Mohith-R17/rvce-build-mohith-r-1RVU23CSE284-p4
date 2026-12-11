"""Flask HTTP API for P4 Pincode Serviceability."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request

from serviceability import (
    REASON_INVALID_REQUEST,
    PincodePolicy,
    ValidationError,
    evaluate_serviceability,
    load_pincode_index,
    validate_cod_amount,
    validate_pincode,
)

DEFAULT_CSV_PATH = Path(__file__).resolve().parent / "p4_pincodes.csv"


def _extract_single_param(name: str) -> str:
    """Require exactly one non-repeated query parameter value."""
    values = request.args.getlist(name)
    if len(values) == 0:
        raise ValidationError(f"Missing required query parameter '{name}'.")
    if len(values) > 1:
        raise ValidationError(f"Query parameter '{name}' must not be repeated.")
    return values[0]


def create_app(csv_path: str | Path | None = None) -> Flask:
    """Create and configure the Flask application, loading the CSV index once."""
    app = Flask(__name__)
    resolved_path = Path(csv_path) if csv_path is not None else DEFAULT_CSV_PATH
    pincode_index: dict[str, PincodePolicy] = load_pincode_index(resolved_path)
    app.config["PINCODE_INDEX"] = pincode_index

    @app.get("/serviceability")
    def get_serviceability() -> tuple[Any, int]:
        try:
            raw_pincode = _extract_single_param("pincode")
            raw_cod_amount = _extract_single_param("cod_amount")
            pincode = validate_pincode(raw_pincode)
            cod_amount = validate_cod_amount(raw_cod_amount)
        except ValidationError as exc:
            return (
                jsonify(
                    {
                        "pincode": request.args.get("pincode"),
                        "city": None,
                        "serviceable": False,
                        "cod_allowed": False,
                        "cod_amount": None,
                        "max_cod": None,
                        "reason_code": REASON_INVALID_REQUEST,
                        "reason": str(exc),
                    }
                ),
                400,
            )

        result = evaluate_serviceability(pincode, cod_amount, pincode_index)
        return jsonify(result), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
