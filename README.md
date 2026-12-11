# P4. Pincode Serviceability API

Minimal, deterministic Flask API for checking delivery serviceability and Cash on Delivery (COD) eligibility against `p4_pincodes.csv`.

## Quick Start

```powershell
python -m pip install -r requirements.txt; python app.py
```

Open in browser:
```
http://127.0.0.1:5000/serviceability?pincode=560020&cod_amount=1200
```

## Run Tests

```powershell
python -m unittest discover -s tests -v
```

## Project Structure

- `app.py` — Flask HTTP endpoint (`GET /serviceability`) and query parameter validation
- `serviceability.py` — Pure business logic, CSV loader, `Decimal` validation, and rule precedence
- `p4_pincodes.csv` — Original, unmodified pincode dataset
- `tests/test_serviceability.py` — Original verification suite (13 tests; reviewed and corrected)
- `ASSUMPTIONS.md` — Business policy decisions declared prior to implementation
- `SUBMIT.md` — Assessment submission documentation

- `tests/test_independent_review.py` - 8 independent review tests, including manually derived expectations for every original CSV record
- `spec.md` - reviewed specification and concise interview notes
- `P4_Pincode_serviceability_API.md` - original problem statement, copied unchanged from the supplied parent-folder file

Requested `cod_amount` values are returned as exact decimal strings; eligible `max_cod` values from the original dataset are JSON numbers. Rejected COD always returns `max_cod: null`.
