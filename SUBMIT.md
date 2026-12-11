# P4 Submission — Pincode Serviceability API

## How to run

Run this single command from the repository root (Windows PowerShell):

```powershell
python -m pip install -r requirements.txt; python app.py
```

Then open this exact URL in a browser:

```
http://127.0.0.1:5000/serviceability?pincode=560020&cod_amount=1200
```

## My first prompt

Tool used: **OpenAI Codex**

```text
Read P4_Pincode_serviceability_API.md and inspect every row of p4_pincodes.csv.

Identify ambiguous business rules, conflicting records, missing values, boundary conditions and relevant pincodes.

Do not make assumptions or choose business policies on my behalf. The assessment explicitly requires those decisions to be mine.

Do not generate code, initialize Spec Kit files or make any commits yet.

Present the open decisions for my selection. Once I provide my decisions, create ASSUMPTIONS.md reflecting them accurately and make the first Git commit containing only that file.

After the declaration commit, use the streamlined Spec Kit workflow to implement a minimal, maintainable Flask API with independent tests, meaningful Git commits and all mandatory submission documentation.
```

## Assumptions I made

All business assumptions were declared upfront in `ASSUMPTIONS.md` (commit `51d44fe`) before any code was written:

1. **Duplicate conflict (`411001`, lines 27–28):** Apply the most restrictive policy independent of CSV row order — `serviceable=true`, `cod_allowed=false` (`CONFLICTING_COD_RECORDS`).
2. **Missing `max_cod` (`411045`, line 29):** Allow delivery (`serviceable=true`) but deny COD (`MISSING_OR_INVALID_COD_LIMIT`) rather than inventing a limit.
3. **Contradictory flags (`560023` line 10, `560999` line 30):** `serviceable=N` overrides `cod_allowed=Y`; both `serviceable` and `cod_allowed` return `false` (`PINCODE_NOT_SERVICEABLE`).
4. **Disabled COD with positive `max_cod` (`560014` line 2 and 11 other serviceable rows):** `cod_allowed=N` overrides `max_cod` (`COD_DISABLED`).
5. **Inclusive `max_cod` boundary (`560020` line 8, `560067` line 12):** `cod_amount <= max_cod` is eligible; `cod_amount > max_cod` returns `COD_EXCEEDS_MAX`.
6. **Prepaid (`cod_amount=0`):** Evaluate delivery normally and return `cod_allowed=false` (`COD_NOT_APPLICABLE`) when serviceable.
7. **Input & HTTP status:** Require single `pincode` (6 ASCII digits) and `cod_amount` (non-negative finite `Decimal`, <= 2 decimal places). Return HTTP `400` (`INVALID_REQUEST`) for invalid inputs and HTTP `200` for all valid business outcomes (including unknown `560034` -> `PINCODE_NOT_FOUND`).

## One thing the AI got wrong and how I caught it

In the initial implementation of `evaluate_serviceability` in `serviceability.py`, the prepaid (`cod_amount=0`) branch returned `max_cod: policy.max_cod` (e.g., `5000` for `560020`) even though `cod_allowed` was `false` (`COD_NOT_APPLICABLE`). Independent review against `ASSUMPTIONS.md` Decision 13 caught that `max_cod` must be `null` whenever COD is not permitted/applicable, and `test_zero_amount_prepaid_and_precedence` was updated to assert `max_cod is None` alongside the fix in `serviceability.py`.

## One bug I hit and how I fixed it

`_decimal_to_json_number` in `serviceability.py` converted non-integral `Decimal` values using `float(value)`. For a syntactically valid `cod_amount` with more than 308 integer digits and a fractional part (e.g., `9` repeated 400 times followed by `.1`), `float(value)` overflowed to `float('inf')`, causing Flask to emit invalid RFC 8259 JSON (`"cod_amount":Infinity`) with HTTP `200`. I fixed `_decimal_to_json_number` to check `math.isfinite(as_float)` and fall back to `str(value)` on float overflow, and added `test_huge_decimal_does_not_emit_non_finite_json` to verify no `Infinity` is emitted.

## What I would do with more time

- Add a `/health` endpoint and structured request logging for production observability.
- Support hot-reloading or atomic reload of `p4_pincodes.csv` when dataset updates are deployed without restarting the server.
- Add rate limiting, OpenAPI/Swagger documentation, and CI (GitHub Actions) to run `unittest` on every push.
