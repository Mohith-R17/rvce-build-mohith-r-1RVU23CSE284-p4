# Plan: P4 Pincode Serviceability API

## Architecture
- `serviceability.py`: Pure domain types (`PincodePolicy`), CSV loader with order-independent duplicate aggregation, strict `Decimal` / pincode validators, and `evaluate_serviceability(...)`.
- `app.py`: Flask app factory `create_app(csv_path=None)` loading the index once at startup and exposing `GET /serviceability`.
- `tests/test_serviceability.py`: `unittest` suite covering all CSV records, invariants, boundaries, and HTTP validation.
- `requirements.txt`, `.gitignore`, `README.md`, `SUBMIT.md`.

Independent review added `tests/test_independent_review.py`. The expanded reviewed specification and review evidence are in repository-root `spec.md`; the original Spec Kit artifacts are preserved.
