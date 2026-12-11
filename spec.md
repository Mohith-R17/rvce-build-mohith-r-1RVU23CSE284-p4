# P4 Pincode Serviceability API: reviewed specification

## Authority and scope

Implement the supplied `P4_Pincode_serviceability_API.md` using the original
`p4_pincodes.csv` and the user's decisions in `ASSUMPTIONS.md`. This document
explains those decisions; it does not amend them. Existing Spec Kit artifacts
remain in `.specify/specs/001-pincode-serviceability/`; no workflow was reinitialized.

The endpoint checks delivery and COD eligibility for a shipment. It does not
book a shipment, collect payment, or change the CSV.

## Request and response contract

`GET /serviceability?pincode=560020&cod_amount=5000.00`

Both query parameters must occur exactly once. Pincode is exactly six ASCII
digits and remains a string, including leading zeros. Amount matches
`[0-9]+(?:\.[0-9]{1,2})?`: no signs, spaces, exponent notation, separators,
non-finite values, or more than two fractional digits. Zero means prepaid.
Validation uses a full match, followed by `Decimal` parsing and comparison.

Every endpoint response includes `pincode`, `city`, `serviceable`, `cod_allowed`,
`cod_amount`, `max_cod`, `reason_code`, and `reason`. Flags are JSON booleans.
Valid requested amounts are exact decimal strings, consistently including large
amounts. Eligible limits in the supplied CSV are JSON numbers. `max_cod` is null
whenever COD is rejected. Unknown city is null. Validation errors return a null
amount and a human-readable reason.

## Ordered decisions

The first matching rule wins. Business rejections use HTTP 200 because the check
completed successfully; malformed requests use HTTP 400.

| Order | Condition | Reason | HTTP |
| --- | --- | --- | --- |
| 1 | Invalid or missing/repeated required parameter | `INVALID_REQUEST` | 400 |
| 2 | Pincode absent from CSV | `PINCODE_NOT_FOUND` | 200 |
| 3 | Delivery disabled | `PINCODE_NOT_SERVICEABLE` | 200 |
| 4 | Amount zero on a serviceable pincode | `COD_NOT_APPLICABLE` | 200 |
| 5 | Conflicting duplicate COD records | `CONFLICTING_COD_RECORDS` | 200 |
| 6 | COD flag disabled | `COD_DISABLED` | 200 |
| 7 | COD limit missing or invalid | `MISSING_OR_INVALID_COD_LIMIT` | 200 |
| 8 | Amount strictly exceeds limit | `COD_EXCEEDS_MAX` | 200 |
| 9 | All checks pass | `ELIGIBLE` | 200 |

For example, an invalid amount wins over unknown pincode; an unserviceable
pincode wins over prepaid; prepaid wins over a duplicate COD conflict.
Unsupported methods receive Flask's 405; unknown routes receive 404.

## Original dataset and acceptance examples

The dataset has 29 records and 28 distinct pincodes. With positive amounts:
8 pincodes are unserviceable, 12 permit delivery but disable COD, 6 allow COD
subject to limits, 1 has conflicting COD flags, and 1 has no limit.

| Pincode | Amount | Delivery | COD | Reason |
| --- | --- | --- | --- | --- |
| `411001` (rows 27–28) | `1200` | true | false | `CONFLICTING_COD_RECORDS` |
| `411045` (row 29) | `500` | true | false | `MISSING_OR_INVALID_COD_LIMIT` |
| `560023`, `560999` (rows 10, 30) | `1` | false | false | `PINCODE_NOT_SERVICEABLE` |
| `560014` (row 2) | `1` | true | false | `COD_DISABLED` |
| `560020`, `560097` | `5000` | true | true | `ELIGIBLE` |
| `560020`, `560097` | `5000.01` | true | false | `COD_EXCEEDS_MAX` |
| `560067`, `560076`, `560036`, `560058` | `10000` | true | true | `ELIGIBLE` |
| `560067`, `560076`, `560036`, `560058` | `10000.01` | true | false | `COD_EXCEEDS_MAX` |
| `411001`, `411045`, `560014`, `560020` | `0` | true | false | `COD_NOT_APPLICABLE` |
| `560034` (prompt example, absent from CSV) | `1200` | false | false | `PINCODE_NOT_FOUND` |

Row numbers include the header as row 1. Duplicate results must be independent
of file order. `411001` retains delivery because both rows allow it, but COD
is denied because one row prohibits it. A positive limit never overrides a
disabled flag. Missing limits are not replaced by guessed defaults.

## Implementation explanation for the interview

`app.py` resolves the CSV beside its own file, builds the index once at startup,
validates query multiplicity, and translates validation errors into HTTP 400.
`serviceability.py` groups CSV records into immutable `PincodePolicy` objects,
then evaluates the ordered rules. No external database or network is needed.
Loading is O(n); each request has average O(1) pincode lookup plus input parsing.
Memory is O(n), including the temporary groups during loading.

Suggested explanation: “I declared how to handle ambiguous rows first. I load
and aggregate the CSV once so row order cannot select a policy accidentally.
I validate before looking up a pincode, compare money using Decimal, and return
the first reason from a fixed precedence list. Delivery and COD are separate:
an over-limit order can still be delivered prepaid.”

For a live change, identify whether it affects validation (`validate_*`), CSV
aggregation (`_aggregate_rows`), evaluation (`evaluate_serviceability`), or HTTP
handling (`get_serviceability`). State the requested policy change, add a failing
example and boundary case, make the smallest edit, then run
`python -m unittest discover -s tests -v` and check the browser URL.

Practice changes: change an inclusive limit to exclusive and update equality
expectations; add a response field without changing reason precedence; add a
new CSV pincode and explain that startup loading requires a restart. For a new
duplicate-limit policy, ask what the desired business rule is before coding it.
The original CSV does not contain duplicate rows with two different positive
COD-enabled limits; the current loader rejects such a conflict conservatively.

Tradeoffs: no hot reload, persistence, authentication, or production deployment
setup is needed for this small read-only exercise. Multiple server workers each
load their own index. Decimal strings avoid floating-point loss for clients.

## Independent review evidence

- First/root commit `51d44fe` contains only `ASSUMPTIONS.md`; existing history is preserved.
- Original and repository CSV SHA-256 both equal
  `55d2a564c890c73bf30b5dd923ed5a17c69a9b865f7fb7fda168ff3965e8b08d`.
- Baseline: 13 passing tests. Two boundary tests incorrectly expected exposed
  limits on rejected COD. Their expectations were corrected against assumption 13.
- Reproduced before fixing: `5000.01` exposed a rejected limit; the response for
  `9007199254740992.01` lost cents; 5,000 nines caused HTTP 500. Regression tests
  now verify null rejected limits, exact amounts, and successful large requests.
  The three new regression methods also fail against an isolated copy of baseline
  `863feab`, confirming that they detect the original defects.
- After review: 21 passing tests. New tests use literal reason codes and manual
  expectations for all original records, covering 210 pincode/amount combinations,
  shuffled order, invalid-input precedence, routing, and unrelated working directories.
- A real `python app.py` process started outside the repository served seven
  checked HTTP cases, including HTTP 400 validation; the review process stopped it.
- Tracked files contain source, data, tests, and documentation; caches are ignored.
  No Git remote is configured. Public repository naming/visibility, shared-sheet
  submission, and build-window deadline compliance remain unverified.
- Gemini through Antigravity implemented the original project; OpenAI Codex
  performed this independent review and subsequent fixes. The first prompt in
  `SUBMIT.md` is preserved provisionally for the user to authenticate manually.
