# Tasks: P4 Pincode Serviceability API

1. **[P1]** Implement `serviceability.py` (CSV loading, order-independent duplicate resolution, `Decimal` validation, precedence evaluation).
2. **[P1]** Implement `app.py` (Flask app factory, `GET /serviceability`, query param validation, JSON responses) + `requirements.txt` + `.gitignore`.
3. **[P2]** Commit core implementation (`feat: implement CSV-backed serviceability API`).
4. **[P1]** Implement `tests/test_serviceability.py` covering all required cases and CSV invariants; run tests and fix any defects.
5. **[P2]** Commit tests (`test: verify eligibility rules and edge cases`).
6. **[P1]** Verify live HTTP server at `http://127.0.0.1:5000/serviceability?pincode=560020&cod_amount=1200`, write `README.md` and `SUBMIT.md`, and commit (`docs: finalize submission and execution instructions`).
