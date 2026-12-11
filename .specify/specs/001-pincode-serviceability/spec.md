# Spec: P4 Pincode Serviceability API

## Goal
Expose `GET /serviceability?pincode=<6-digit>&cod_amount=<decimal>` backed by `p4_pincodes.csv` to determine delivery serviceability, COD eligibility, and deterministic reason codes.

## Functional Requirements
- **FR-1**: Load `p4_pincodes.csv` once at startup from a repo-relative path into an indexed `dict[str, PincodePolicy]` for average $O(1)$ lookup.
- **FR-2**: Validate `pincode` (required, single value, exactly 6 ASCII digits) and `cod_amount` (required, single value, non-negative finite `Decimal` with at most 2 fractional digits). Return HTTP `400` (`INVALID_REQUEST`) on invalid inputs.
- **FR-3**: Resolve duplicate CSV rows (e.g. `411001`) deterministically using the most restrictive policy, independent of CSV row order.
- **FR-4**: Evaluate rules in strict precedence: `INVALID_REQUEST` (400) -> `PINCODE_NOT_FOUND` (200) -> `PINCODE_NOT_SERVICEABLE` (200) -> `COD_NOT_APPLICABLE` (200) -> `CONFLICTING_COD_RECORDS` (200) -> `COD_DISABLED` (200) -> `MISSING_OR_INVALID_COD_LIMIT` (200) -> `COD_EXCEEDS_MAX` (200) -> `ELIGIBLE` (200).
- **FR-5**: Return JSON with `pincode`, `city`, `serviceable`, `cod_allowed`, `cod_amount`, `max_cod`, `reason_code`, and `reason`. Never expose misleading `max_cod` when COD is rejected.

Reviewed details, acceptance examples, exact amount serialization, and review evidence: see repository-root `spec.md`. Business authority remains `ASSUMPTIONS.md` and the original problem statement.
