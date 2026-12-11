# P4 Submission — Pincode Serviceability API

## How to run

Submission: **Mohith R**, student ID **1RVU23CSE284**, problem **P4**.

Public repository: https://github.com/Mohith-R17/rvce-build-mohith-r-1RVU23CSE284-p4

Run this single command from the repository root (Windows PowerShell):

```powershell
python -m pip install -r requirements.txt; python app.py
```

Then open this exact URL in a browser:

```
http://127.0.0.1:5000/serviceability?pincode=560020&cod_amount=1200
```

## My first prompt

Initial implementation tool: **Gemini through Antigravity**. Independent review and subsequent fixes: **OpenAI Codex**.

The existing prompt below is preserved provisionally. I still need to verify its exact words against my original Gemini conversation; it must not be presented as authenticated until then.

```text
Read P4_Pincode_serviceability_API.md and inspect every row of p4_pincodes.csv.

Identify ambiguous business rules, conflicting records, missing values, boundary conditions and relevant pincodes.

Do not make assumptions or choose business policies on my behalf. The assessment explicitly requires those decisions to be mine.

Do not generate code, initialize Spec Kit files or make any commits yet.

Present the open decisions for my selection. Once I provide my decisions, create ASSUMPTIONS.md reflecting them accurately and make the first Git commit containing only that file.

After the declaration commit, use the streamlined Spec Kit workflow to implement a minimal, maintainable Flask API with independent tests, meaningful Git commits and all mandatory submission documentation.
```

## Assumptions I made

All business assumptions were declared upfront in `ASSUMPTIONS.md` (commit `51d44fe`) before implementation was committed (commit order does not prove when code was written):

1. **Duplicate conflict (`411001`, lines 27–28):** Apply the most restrictive policy independent of CSV row order — `serviceable=true`, `cod_allowed=false` (`CONFLICTING_COD_RECORDS`).
2. **Missing `max_cod` (`411045`, line 29):** Allow delivery (`serviceable=true`) but deny COD (`MISSING_OR_INVALID_COD_LIMIT`) rather than inventing a limit.
3. **Contradictory flags (`560023` line 10, `560999` line 30):** `serviceable=N` overrides `cod_allowed=Y`; both `serviceable` and `cod_allowed` return `false` (`PINCODE_NOT_SERVICEABLE`).
4. **Disabled COD with positive `max_cod` (`560014` line 2 and 11 other serviceable rows):** `cod_allowed=N` overrides `max_cod` (`COD_DISABLED`).
5. **Inclusive `max_cod` boundary (`560020` line 8, `560067` line 12):** `cod_amount <= max_cod` is eligible; `cod_amount > max_cod` returns `COD_EXCEEDS_MAX`.
6. **Prepaid (`cod_amount=0`):** Evaluate delivery normally and return `cod_allowed=false` (`COD_NOT_APPLICABLE`) when serviceable.
7. **Input & HTTP status:** Require single `pincode` (6 ASCII digits) and `cod_amount` (non-negative finite `Decimal`, <= 2 decimal places). Return HTTP `400` (`INVALID_REQUEST`) for invalid inputs and HTTP `200` for all valid business outcomes (including unknown `560034` -> `PINCODE_NOT_FOUND`).

## One thing the AI got wrong and how I caught it

The existing tests expected `max_cod=5000` for `560020` with `cod_amount=5000.01`, despite assumption 13 requiring `max_cod=null` whenever COD is rejected. OpenAI Codex independently reproduced the response and checked it against my declared assumption, then corrected the response and both boundary tests. This illustrates why passing AI-generated tests alone was insufficient. The earlier Gemini implementation and its tests were not authored by Codex.

## One bug I hit and how I fixed it

During independent Codex review, `cod_amount=9007199254740992.01` came back as `9007199254740992.0`: float serialization lost cents even though the eligibility comparison used `Decimal`. A valid amount consisting of 5,000 nines also returned HTTP 500 when conversion to an integer hit Python's integer-to-string limit. The fix serializes requested amounts consistently as exact decimal strings, which assumption 13 permits. Regression tests cover both cases, ordinary amounts, and the existing huge fractional amount case.

History also records Gemini's earlier fixes in `ca4a238`: hiding the limit on prepaid requests and avoiding `Infinity` for huge fractional amounts. Those earlier fixes did not resolve the finite precision loss or large integer failure found in this review.

## What I would do with more time

- Add a `/health` endpoint and structured request logging for production observability.
- Support hot-reloading or atomic reload of `p4_pincodes.csv` when dataset updates are deployed without restarting the server.
- Add rate limiting, OpenAPI/Swagger documentation, and CI (GitHub Actions) to run `unittest` on every push.


Verification: all 21 tests pass; a real `python app.py` process was checked over HTTP for eligible, over-limit, conflicting, missing-limit, unserviceable, unknown, and invalid-input requests, including startup outside the repository working directory. See `spec.md` for the specification and review evidence.

Submission checks still requiring my action: verify the exact first prompt above and enter the public repository URL in the shared submission sheet. The build-window deadline and shared-sheet submission cannot be verified from this checkout; review and publication commits do not establish deadline compliance.
